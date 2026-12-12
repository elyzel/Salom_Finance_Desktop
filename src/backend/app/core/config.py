import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[4]
load_dotenv(PROJECT_ROOT / ".env")
DATA_DIR = Path(os.getenv("SALOM_DATA_DIR", PROJECT_ROOT / "data")).resolve()
DATABASE_URL = os.getenv("SALOM_DATABASE_URL", f"sqlite:///{(DATA_DIR / 'salom.db').as_posix()}")
SECRET_KEY = os.getenv("SALOM_SECRET_KEY", "")
SESSION_HOURS = int(os.getenv("SALOM_SESSION_HOURS", "12"))
ALLOWED_ORIGIN = os.getenv("SALOM_ALLOWED_ORIGIN", "http://127.0.0.1:5173")
COOKIE_SECURE = os.getenv("SALOM_COOKIE_SECURE", "0").lower() in {"1", "true", "yes"}
COOKIE_NAME = "salom_session"
CSRF_COOKIE_NAME = "salom_csrf"
