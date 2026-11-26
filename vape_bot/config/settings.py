"""Конфігурація бота. Завантаження .env, константи."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Завантаження .env з кореня проєкту
env_path = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(env_path)

# === Telegram ===
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
NOTIFICATION_CHANNEL_ID = os.getenv("NOTIFICATION_CHANNEL_ID", "")

# === Poster CRM ===
POSTER_ACCOUNT = os.getenv("POSTER_ACCOUNT", "")
POSTER_TOKEN = os.getenv("POSTER_TOKEN", "")
POSTER_API_URL = f"https://{POSTER_ACCOUNT}.joinposter.com/api"

# === Supabase ===
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")

# === Bot settings ===
MANAGER_USERNAME = os.getenv("MANAGER_USERNAME", "")
CACHE_TTL_MINUTES = int(os.getenv("CACHE_TTL_MINUTES", "10"))
PRODUCTS_PER_PAGE = 10
STORAGE_ID = int(os.getenv("STORAGE_ID", "1"))
SPOT_ID = int(os.getenv("SPOT_ID", "1"))

# === Admin / Testing ===
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))
TEST_PHONE = os.getenv("TEST_PHONE", "")
