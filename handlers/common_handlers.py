import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from database.db import get_players_in_game
from game.roles import ROLE_DESCRIPTIONS, Role
from handlers.game_handlers import active_games

# Настройка логирования
logger = logging.getLogger(__name__)

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_text = """
🎮 Добро пожаловать в бот для игры в Мафию!

Основные команды:
/new_game - Создать новую игру
/join <id> - Присоединиться к игре
/rules - Правила игры
/help - Помощь

Начните с создания новой игры или присоединения к существующей!
    """
    await update.message.reply_text(welcome_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = """
📖 Список команд бота:

*Основные команды:*
/start - Начало работы
/help - Эта справка
/rules - Правила игры

*Управление игрой:*
/new_game - Создать новую игру
/join <game_id> - Присоединиться к игре
/leave - Покинуть игру (до начала)
/players - Список игроков
/start_game - Начать игру (только создатель)
/cancel_game - Отменить игру (только создатель)

*Во время игры:*
/role - Узнать свою роль
    """
    await update.message.reply_text(help_text)

async def rules_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /rules"""
    rules_text = """
🎯 Правила игры "Мафия" (Классический вариант)

*Цель игры:*
- Мирные жители должны выявить и линчевать всех мафиози
- Мафия должна уничтожить мирных жителей

*Роли:*
👨‍🌾 Мирные жители - не имеют особых способностей
🔫 Мафия - каждую ночь убивают одного игрока
🕵️ Дон - лидер мафии, может проверять игроков на шерифа
👮 Шериф - может проверять игроков на принадлежность к мафии
👨‍⚕️ Доктор - может лечить одного игрока каждую ночь
💃 Путана - может блокировать способности одного игрока

*Игровой процесс:*
1. Ночь - специальные роли выполняют свои действия
2. День - обсуждение и голосование за подозреваемого

Для начала игры нужно минимум 5 игроков!
    """
    await update.message.reply_text(rules_text)

async def role_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /role - напоминание роли"""
    user_id = update.effective_user.id

    try:
        # Ищем активную игру с пользователем
        user_game_id = None
        user_role = None
        game_state = None

        for game_id, game_data in active_games.items():
            player = next((p for p in game_data['players'] if p['user_id'] == user_id), None)
            if player and 'role' in player:
                user_game_id = game_id
                user_role = player['role']
                game_state = game_data['state']
                break

        if not user_game_id or not user_role:
            await update.message.reply_text("❌ Вы не участвуете в активной игре или игра еще не началась.")
            return

        # Получаем описание роли
        role_enum = Role(user_role)
        role_info = ROLE_DESCRIPTIONS[role_enum]

        # Формируем сообщение
        message_text = f"🎭 *Твоя роль:* {role_info['name']}*\n\n"
        message_text += f"*Описание:* {role_info['description']}\n"

        if game_state == 'night':
            message_text += f"*Ночное действие:* {role_info['night_action']}\n\n"

        message_text += f"*Текущая фаза игры:* {'🌙 Ночь' if game_state == 'night' else '☀️ День'}\n\n"
        message_text += "_Следуй инструкциям бота для выполнения действий._"

        await update.message.reply_text(message_text, parse_mode='Markdown')

    except Exception as e:
        logger.error(f"Error in role command: {e}")
        await update.message.reply_text("❌ Произошла ошибка при получении информации о роли.")

def setup_common_handlers(application):
    """Регистрация обработчиков общих команд"""
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("rules", rules_command))
    application.add_handler(CommandHandler("role", role_command))
