"""
Configuration module for the Telegram bot
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file or bot.env
load_dotenv('.env')
load_dotenv('bot.env')  # Also try bot.env if .env doesn't exist

# Bot token from environment variables
BOT_TOKEN = os.getenv('BOT_TOKEN')

if not BOT_TOKEN:
    raise ValueError(
        "BOT_TOKEN not found in environment variables. "
        "Please create a .env file with your bot token."
    )

# Admin ID for notifications (get your ID from @userinfobot on Telegram)
ADMIN_ID = os.getenv('ADMIN_ID')

if ADMIN_ID:
    try:
        ADMIN_ID = int(ADMIN_ID)
    except ValueError:
        raise ValueError("ADMIN_ID must be a valid integer")

