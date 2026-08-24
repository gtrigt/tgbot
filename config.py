"""
Configuration for USCHOOL Telegram and MAX bots.
"""

import os
from dotenv import load_dotenv

load_dotenv('.env')
load_dotenv('bot.env')

# --- Telegram ---
BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = os.getenv('ADMIN_ID')
CHANNEL_ENGLISH = os.getenv('CHANNEL_ENGLISH', '@uschool_english')
MANAGER_CONTACT = os.getenv('MANAGER_CONTACT', '@uschool_manager')

if ADMIN_ID:
    try:
        ADMIN_ID = int(ADMIN_ID)
    except ValueError:
        raise ValueError("ADMIN_ID must be a valid integer")

# --- MAX (optional until max bot is started) ---
MAX_BOT_TOKEN = os.getenv('MAX_BOT_TOKEN')
MAX_ADMIN_ID = os.getenv('MAX_ADMIN_ID')
MAX_CHANNEL_ID = os.getenv('MAX_CHANNEL_ID')
MAX_CHANNEL_LINK = os.getenv('MAX_CHANNEL_LINK', '')
MAX_MANAGER_CONTACT = os.getenv('MAX_MANAGER_CONTACT', MANAGER_CONTACT)

WEBHOOK_HOST = os.getenv('WEBHOOK_HOST', '0.0.0.0')
WEBHOOK_PORT = int(os.getenv('WEBHOOK_PORT', '8080'))
WEBHOOK_PATH = os.getenv('WEBHOOK_PATH', '/webhook')
WEBHOOK_URL = os.getenv('WEBHOOK_URL')
WEBHOOK_SECRET = os.getenv('WEBHOOK_SECRET')
# true = like Telegram: bot asks MAX for new messages. No domain needed.
MAX_USE_POLLING = os.getenv('MAX_USE_POLLING', 'true').lower() in ('1', 'true', 'yes')

if MAX_ADMIN_ID:
    try:
        MAX_ADMIN_ID = int(MAX_ADMIN_ID)
    except ValueError:
        raise ValueError("MAX_ADMIN_ID must be a valid integer")
else:
    MAX_ADMIN_ID = ADMIN_ID

if MAX_CHANNEL_ID:
    try:
        MAX_CHANNEL_ID = int(MAX_CHANNEL_ID)
    except ValueError:
        raise ValueError("MAX_CHANNEL_ID must be a valid integer")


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
