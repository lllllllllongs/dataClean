"""Flask Web UI: URL -> Novel (.txt)"""
import json
import threading
import asyncio
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_from_directory, send_file

from config import OUTPUT_DIR
from db import TaskDB
from utils import url_to_id, detect_platform
from media import download_video, extract_scene_grid, analyze_grid, extract_audio, transcribe
from media.content_extractor import extract_page
from generators import generate_novel

app = Flask(__name__)
db = TaskDB()
_running = {}


def _run_pipeline(vid: str, url: str, _unused1=False, _unused2=0, _unused3=0):
    _running[vid] = {"status": "running", "progress": 0, "message": "Starting..."}

    task_dir = OUTPUT_DIR / vid
    task_dir.mkdir(parents=True, exist_ok=True)

    def progress(pct, msg):
        _running[vid] = {"status": "running", "progress": pct, "message": msg}

    try:
        scene_analysis = ""
        transcript = ""
        source_text = ""
        title = ""
        description = ""

        # 鈹€鈹€ Try video first 鈹€鈹€
        progress(10, "Trying video download...")
        meta = download_video(url, str(task_dir))

        if meta:
            progress(25, "Video found. Scene detection + thumbnail grid...")
            db.add_artifact(vid, "video", meta["video_path"])
            db.update_status(vid, "running", title=meta["title"], description=meta["description"])

            grid_path = extract_scene_grid(meta["video_path"], str(task_dir))
            if grid_path:
                db.add_artifact(vid, "grid", grid_path)
                progress(40, "Analyzing scene grid with VLM (1 call)...")
                scene_analysis = analyze_grid(grid_path) or ""

            progress(55, "Extracting audio...")
            audio_path = extract_audio(meta["video_path"], str(task_dir))
            if audio_path:
                db.add_artifact(vid, "audio", audio_path)
                progress(60, "Transcribing with Whisper...")
                transcript = transcribe(audio_path) or ""

            title = meta["title"]
            description = meta["description"] or ""

        else:
            # 鈹€鈹€ Fallback: text extraction 鈹€鈹€
            progress(20, "Not a video. Extracting page text...")
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            page = loop.run_until_complete(extract_page(url))
            loop.close()

            if not page or not page.get("text"):
                _running[vid] = {"status": "failed", "progress": 0,
                                 "message": "Cannot extract content. Try a different URL."}
                db.update_status(vid, "failed", error_msg="Cannot extract content")
                return

            source_text = page["text"]
            title = page["title"]
            description = page.get("description", "")
            progress(40, f"Text extracted ({len(source_text)} chars). Generating novel...")
            db.update_status(vid, "running", title=title, description=description)

        # 鈹€鈹€ Generate novel 鈹€鈹€
        progress(70, "LLM writing novel...")
        novel = generate_novel(
            title=title, description=description,
            scene_analysis=scene_analysis,
            transcript=transcript,
            source_text=source_text,
        )

        # 鈹€鈹€ Save 鈹€鈹€
        progress(90, "Saving...")
        out_path = task_dir / "novel.txt"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(novel)

        db.add_artifact(vid, "novel", str(out_path))
        db.add_script(vid, str(out_path), "")
        db.update_status(vid, "done", title=title, description=description)

        _running[vid] = {"status": "done", "progress": 100, "message": "Novel generated!"}

    except Exception as e:
        _running[vid] = {"status": "failed", "progress": 0, "message": str(e)}
        db.update_status(vid, "failed", error_msg=str(e))


# 鈹€鈹€ Routes 鈹€鈹€
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/convert", methods=["POST"])
def api_convert():
    data = request.get_json()
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL required"}), 400

    vid = url_to_id(url)
    existing = db.get_task(vid)
    if existing and existing["status"] == "done" and (OUTPUT_DIR / vid / "novel.txt").exists():
        return jsonify({"task_id": vid, "status": "done", "cached": True})

    db.create_task(vid, url, detect_platform(url))
    threading.Thread(target=_run_pipeline, args=(vid, url)).start()
    return jsonify({"task_id": vid, "status": "running"})


@app.route("/api/status/<vid>")
def api_status(vid):
    if vid in _running:
        return jsonify(_running[vid])
    t = db.get_task(vid)
    if t:
        pct = 100 if t["status"] == "done" else 0
        return jsonify({"status": t["status"], "progress": pct, "message": t.get("error_msg", "")})
    return jsonify({"status": "unknown"})


@app.route("/api/result/<vid>")
def api_result(vid):
    task = db.get_task(vid)
    if not task or task["status"] != "done":
        return jsonify({"error": "not ready"}), 404

    novel_path = OUTPUT_DIR / vid / "novel.txt"
    novel = novel_path.read_text(encoding="utf-8") if novel_path.exists() else ""

    return jsonify({"task_id": vid, "title": task["title"], "novel": novel})


@app.route("/api/download/<vid>")
def api_download(vid):
    novel_path = OUTPUT_DIR / vid / "novel.txt"
    if not novel_path.exists():
        return jsonify({"error": "not found"}), 404
    task = db.get_task(vid)
    filename = f"{task['title'][:30]}.txt" if task else f"{vid}.txt"
    return send_file(str(novel_path), as_attachment=True, download_name=filename)


@app.route("/api/history")
def api_history():
    return jsonify(db.list_tasks(50))
if __name__ == "__main__":
    print("Starting server at http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
