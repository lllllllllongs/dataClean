"""VLM: analyze scene grid image in a single call"""
import base64
import os
from openai import OpenAI
from config import OPENAI_API_KEY, OPENAI_BASE_URL, MODEL_VLM


GRID_PROMPT = """This is a grid of key scene frames extracted from a video, ordered left-to-right, top-to-bottom. Each frame is labeled #1, #2, etc.

Describe the video content in Chinese as a flowing narrative, covering:

1. OVERALL: What is this video about? Time period, setting, atmosphere.
2. SCENES (per frame): What happens visually? Characters (appearance, clothing, expression, action), locations, key objects, lighting, camera perspective.
3. PROGRESSION: How does the story/narrative evolve across these scenes?

Output as a continuous descriptive passage in Chinese, no bullet points. Be specific about visual details - this will be used to write a novel adaptation."""


def analyze_grid(grid_path: str) -> str:
    """Analyze a scene grid image in a single VLM call"""

    print("  VLM analyzing scene grid (1 call)...")

    ext = os.path.splitext(grid_path)[1].lower()
    mime = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png"

    with open(grid_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    try:
        client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)
        resp = client.chat.completions.create(
            model=MODEL_VLM,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}", "detail": "low"}},
                    {"type": "text", "text": GRID_PROMPT},
                ]
            }],
            max_tokens=2500, temperature=0.5,
        )
        result = resp.choices[0].message.content or ""
        print(f"  VLM response: {len(result)} chars")
        return result

    except Exception as e:
        print(f"  VLM failed (provider may not support vision): {e}")
        return "[Scene grid analysis unavailable - provider does not support vision]"