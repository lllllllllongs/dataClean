"""Global configuration"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# -- LLM (DeepSeek / OpenAI / compatible) --
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
MODEL_LLM = os.getenv("MODEL_LLM", "gpt-4o")
MODEL_VLM = os.getenv("MODEL_VLM", "gpt-4o")

# -- Whisper (OpenAI only, DeepSeek does not offer this) --
OPENAI_WHISPER_KEY = os.getenv("OPENAI_WHISPER_KEY", OPENAI_API_KEY)
OPENAI_WHISPER_URL = os.getenv("OPENAI_WHISPER_URL", "https://api.openai.com/v1")
MODEL_WHISPER = os.getenv("MODEL_WHISPER", "whisper-1")

# -- Paths --
ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
DB_PATH = DATA_DIR / "pipeline.db"

# -- Video processing --
FRAME_INTERVAL = int(os.getenv("FRAME_INTERVAL", "5"))
MAX_FRAMES = int(os.getenv("MAX_FRAMES", "20"))
MAX_VIDEO_DURATION = int(os.getenv("MAX_VIDEO_DURATION", "600"))

for d in [DATA_DIR, OUTPUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)