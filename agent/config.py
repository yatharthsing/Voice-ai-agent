"""Settings, read once from the environment (.env)."""
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

POSTGRES_URL = os.getenv("POSTGRES_URL", "postgresql://shramii:shramii@localhost:5433/shramii")
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27018")
MONGO_DB = os.getenv("MONGO_DB", "shramii")
LLM_MODEL = os.getenv("LLM_MODEL", "groq:openai/gpt-oss-120b")
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

WINDOWS = ["10:00-12:00", "12:00-14:00", "14:00-16:00", "16:00-18:00"]

MAX_KEY_TRIES = 3        # wrong keys allowed before a human takes over
MAX_DIAL_ATTEMPTS = 2    # times we ring before giving up
MAX_UNCLEAR = 2          # unclear replies allowed before a human takes over
MAX_TURNS = 14           # hard stop, so a call can never loop forever


def tomorrow() -> date:
    """Tomorrow in India, wherever this code happens to run."""
    return datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
