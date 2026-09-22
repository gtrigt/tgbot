"""
Configuration for USCHOOL Telegram and MAX bots.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / "bot.env"

# The file next to the code wins, including when systemd left a variable empty.
load_dotenv(ROOT / ".env", override=True)
load_dotenv(ENV_FILE, override=True)


def _setting(name: str) -> str | None:
    raw = os.getenv(name)
    if raw is None:
        return None
    raw = raw.strip().strip('"').strip("'")
    return raw or None


def _setting_int(name: str) -> int | None:
    raw = _setting(name)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{name} must be a number, got {raw!r}. Check {ENV_FILE}.") from None


# --- Telegram ---
BOT_TOKEN = _setting("BOT_TOKEN")
ADMIN_ID = _setting_int("ADMIN_ID")
CHANNEL_ENGLISH = _setting("CHANNEL_ENGLISH") or "@uschool_english"
MANAGER_CONTACT = _setting("MANAGER_CONTACT") or "@uschool_manager"

# --- MAX (optional until max bot is started) ---
MAX_BOT_TOKEN = _setting("MAX_BOT_TOKEN")
MAX_ADMIN_ID = _setting_int("MAX_ADMIN_ID")
MAX_CHANNEL_ID = _setting_int("MAX_CHANNEL_ID")
MAX_CHANNEL_LINK = _setting("MAX_CHANNEL_LINK") or ""
MAX_MANAGER_CONTACT = _setting("MAX_MANAGER_CONTACT") or MANAGER_CONTACT

WEBHOOK_HOST = _setting("WEBHOOK_HOST") or "0.0.0.0"
WEBHOOK_PORT = int(_setting("WEBHOOK_PORT") or "8080")
WEBHOOK_PATH = _setting("WEBHOOK_PATH") or "/webhook"
WEBHOOK_URL = _setting("WEBHOOK_URL")
WEBHOOK_SECRET = _setting("WEBHOOK_SECRET")
# true = like Telegram: bot asks MAX for new messages. No domain needed.
MAX_USE_POLLING = (_setting("MAX_USE_POLLING") or "true").lower() in ("1", "true", "yes")

if MAX_ADMIN_ID is None:
    MAX_ADMIN_ID = ADMIN_ID


def require_telegram_config() -> None:
    if not BOT_TOKEN:
        raise ValueError(
            "BOT_TOKEN not found. Create .env or bot.env with your Telegram bot token."
        )


def require_max_config() -> None:
    if not MAX_BOT_TOKEN:
        raise ValueError(
            "MAX_BOT_TOKEN not found. Add it to .env or bot.env for the MAX bot."
        )
    if not MAX_CHANNEL_ID:
        raise ValueError(
            "MAX_CHANNEL_ID not found. Add the numeric channel ID from MAX."
        )
