"""Settings, all from environment variables (Render: Environment tab; locally: a
.env file is NOT needed). With no keys at all SubsidySaathi works fully: the
scheme data ships with the app and the AI starts with a free no-key service.

The shared Ibtidaa Tech "sdg" Firebase project switches on when
FIREBASE_SERVICE_ACCOUNT is set (scripts/firebase_setup.py writes it):
feedback and signed-in accounts then live in Firestore under apps/subsidysaathi/,
and "Sign in with Google" appears."""

from __future__ import annotations

import base64
import json
import os

from . import ROOT


def get_secret(name: str, default: str = "") -> str:
    return os.environ.get(name, "").strip() or default


def _int(name: str, default: int) -> int:
    try:
        return int(get_secret(name, str(default)))
    except ValueError:
        return default


def ai_offline() -> bool:
    """SUBSIDYSAATHI_AI_OFFLINE=1 skips every AI service (the built-in answer is used). The tests set it."""
    return get_secret("SUBSIDYSAATHI_AI_OFFLINE", "").lower() in ("1", "true", "yes")


# ------------------------------------------------------------------ keys (all optional)
def pollinations_key() -> str:
    return get_secret("POLLINATIONS_API_KEY")


def cloudflare() -> tuple[str, str]:
    return get_secret("CLOUDFLARE_ACCOUNT_ID"), get_secret("CLOUDFLARE_API_TOKEN")


def groq_key() -> str:
    return get_secret("GROQ_API_KEY")


def gemini_key() -> str:
    return get_secret("GEMINI_API_KEY")


# ---------------------------------------------------------------- models
GEMINI_MODEL = lambda: get_secret("GEMINI_MODEL", "gemini-3.6-flash")  # noqa: E731
GROQ_MODEL = lambda: get_secret("GROQ_MODEL", "openai/gpt-oss-20b")  # noqa: E731
CF_TEXT_MODEL = lambda: get_secret("CLOUDFLARE_TEXT_MODEL", "@cf/meta/llama-3.1-8b-instruct-fp8")  # noqa: E731
POLLINATIONS_MODEL = lambda: get_secret("POLLINATIONS_TEXT_MODEL", "openai")  # noqa: E731

# Seconds between keyless Pollinations calls from this server (their anonymous
# limit is about one request every 15 seconds per IP address).
POLLINATIONS_GAP_KEYLESS = 15.5
POLLINATIONS_GAP_KEY = 1.0
POLLINATIONS_MAX_WAIT = _int("SUBSIDYSAATHI_POLLINATIONS_MAX_WAIT", 40)

# ---------------------------------------------------------------- limits
AI_PER_HOUR = _int("SUBSIDYSAATHI_AI_PER_HOUR", 20)  # AI answers per visitor per hour
PDF_PER_HOUR = _int("SUBSIDYSAATHI_PDF_PER_HOUR", 30)  # checklist PDFs per visitor per hour
FEEDBACK_PER_HOUR = _int("SUBSIDYSAATHI_FEEDBACK_PER_HOUR", 20)
LOGIN_PER_HOUR = _int("SUBSIDYSAATHI_LOGIN_PER_HOUR", 20)  # Google sign-ins per visitor per hour
SYNC_PER_HOUR = _int("SUBSIDYSAATHI_SYNC_PER_HOUR", 300)  # saved-schemes syncs per account per hour
CLOUD_TEXT_PER_DAY = _int("SUBSIDYSAATHI_CLOUD_TEXT_PER_DAY", 500)  # keyed AI calls per day, whole app
MAX_COMPARE = 3
MAX_LIST = 40

MAX_SAVED = 60  # saved schemes per person
MAX_DOC_TICKS = 120

# ---------------------------------------------------------------- storage
# Without Firebase: SQLite. On Render's free plan that disk is reset on every
# deploy or restart, so feedback is short-lived and Google sign-in stays off.
DB_PATH = get_secret("SUBSIDYSAATHI_DB", str(ROOT / "instance" / "subsidysaathi.db"))
FIRESTORE_APP = get_secret("SUBSIDYSAATHI_FIRESTORE_APP", "subsidysaathi")  # folder name inside apps/


def _json_or_b64(name: str) -> dict | None:
    raw = get_secret(name)
    if not raw:
        return None
    try:
        if not raw.lstrip().startswith("{"):
            raw = base64.b64decode(raw).decode("utf-8")
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except (ValueError, UnicodeDecodeError):
        return None


def firebase_service_account() -> dict | None:
    """FIREBASE_SERVICE_ACCOUNT: the service-account JSON (plain JSON or base64). Private."""
    data = _json_or_b64("FIREBASE_SERVICE_ACCOUNT")
    return data if data and data.get("type") == "service_account" else None


def firebase_web_config() -> dict | None:
    """FIREBASE_WEB_CONFIG: the web app config (apiKey, authDomain, projectId...). Public by design."""
    data = _json_or_b64("FIREBASE_WEB_CONFIG")
    return data if data and data.get("apiKey") and data.get("projectId") else None


def admin_emails() -> set[str]:
    """Google accounts (verified by Firebase) that may open /admin. Default: the Firebase project owner."""
    raw = get_secret("SUBSIDYSAATHI_ADMIN_EMAILS", "khurramrashid0786@gmail.com")
    return {e.strip().lower() for e in raw.split(",") if e.strip()}


def secret_key_env() -> str:
    return get_secret("SECRET_KEY")
