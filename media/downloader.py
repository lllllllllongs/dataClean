"""yt-dlp video downloader + metadata extraction"""
import subprocess
import json
import os
from pathlib import Path


def download_video(url: str, output_dir: str) -> dict | None:
    os.makedirs(output_dir, exist_ok=True)
    output_template = os.path.join(output_dir, "%(title).80s_%(id)s.%(ext)s")

    meta = _extract_meta(url)
    if not meta:
        return None

    title = meta.get("title", url)[:60]
    print(f"  downloading: {title}...")

    cmd = [
        "yt-dlp", "--no-playlist",
        "--format", "best[height<=1080]/best",
        "--merge-output-format", "mp4",
        "--output", output_template,
        "--quiet", "--no-warnings",
        url
    ]
    try:
        subprocess.run(cmd, check=True, timeout=600)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        print(f"  download failed: {e}")
        return None

    video_files = sorted(Path(output_dir).glob("*.mp4"), key=os.path.getmtime, reverse=True)
    if not video_files:
        print("  no video file found")
        return None

    video_path = str(video_files[0])
    print(f"  saved: {os.path.basename(video_path)}")
    return {
        "video_path": video_path,
        "title": meta.get("title", ""),
        "description": meta.get("description", ""),
        "duration": meta.get("duration", 0),
    }


def _extract_meta(url: str) -> dict | None:
    cmd = ["yt-dlp", "--dump-json", "--no-playlist", "--quiet", url]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout)
            return {
                "title": data.get("title", ""),
                "description": data.get("description", ""),
                "duration": data.get("duration", 0),
                "uploader": data.get("uploader", ""),
                "webpage_url": data.get("webpage_url", url),
            }
    except Exception as e:
        print(f"  metadata extraction failed: {e}")
    return None