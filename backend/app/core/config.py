import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

# Groq configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
FAST_MODEL = os.getenv("GROQ_FAST_MODEL", "openai/gpt-oss-20b")
GROQ_REASONING_EFFORT = os.getenv("GROQ_REASONING_EFFORT", "medium")

# Hindsight configuration
HINDSIGHT_API_KEY = os.getenv("HINDSIGHT_API_KEY", "")
HINDSIGHT_BASE_URL = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai")
HINDSIGHT_BANK_ID = os.getenv("HINDSIGHT_BANK_ID", "sentinelguard-demo")

# Operational SQLite database (resolve relative SQLite paths to backend/)
_raw_db_url = os.getenv("DATABASE_URL", "sqlite:///./sentinelguard.db")
if _raw_db_url.startswith("sqlite:///./"):
    _rel_db = _raw_db_url.removeprefix("sqlite:///./")
    DATABASE_URL = f"sqlite:///{(BASE_DIR / _rel_db).as_posix()}"
else:
    DATABASE_URL = _raw_db_url
