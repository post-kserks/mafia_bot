import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')

# Безопасное преобразование ADMIN_ID в int
ADMIN_ID_STR = os.getenv('ADMIN_ID', '0')
try:
    ADMIN_ID = int(ADMIN_ID_STR)
except ValueError:
    print(f"⚠️  Внимание: ADMIN_ID '{ADMIN_ID_STR}' не является числом. Используется значение по умолчанию 0.")
    ADMIN_ID = 0

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден в .env файле")

# Настройки игры по умолчанию
DEFAULT_GAME_SETTINGS = {
    'doctor': True,
    'whore': True,
    'don': True,
    'sheriff': True,
    'discussion_time': 120,  # секунды
    'voting_time': 60,       # секунды
    'night_time': 60,        # секунды
}

# Состояния игры
GAME_STATES = {
    'LOBBY': 'lobby',
    'NIGHT': 'night',
    'DAY': 'day',
    'VOTING': 'voting',
    'FINISHED': 'finished'
}

# Роли игроков
ROLES = {
    'CIVILIAN': 'civilian',
    'MAFIA': 'mafia',
    'DON': 'don',
    'SHERIFF': 'sheriff',
    'DOCTOR': 'doctor',
    'WHORE': 'whore'
}
