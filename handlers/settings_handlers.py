import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CallbackQueryHandler
from database.db import update_game_settings, get_game
from handlers.game_handlers import active_games
from config import DEFAULT_GAME_SETTINGS

async def settings_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик настроек игры"""
    query = update.callback_query
    await query.answer()

    data = query.data
    user_id = query.from_user.id

    if data.startswith('role_settings_'):
        game_id = int(data.split('_')[2])
        await show_role_settings(query, game_id, user_id)
    elif data.startswith('time_settings_'):
        game_id = int(data.split('_')[2])
        await show_time_settings(query, game_id, user_id)
    elif data.startswith('toggle_role_'):
        parts = data.split('_')
        game_id = int(parts[2])
        role = parts[3]
        await toggle_role_setting(query, game_id, role, user_id)
    elif data.startswith('change_time_'):
        parts = data.split('_')
        game_id = int(parts[2])
        time_type = parts[3]
        await change_time_setting(query, game_id, time_type, user_id)
    elif data.startswith('set_time_'):
        parts = data.split('_')
        game_id = int(parts[2])
        time_type = parts[3]
        time_value = int(parts[4])
        await set_time_value(query, game_id, time_type, time_value, user_id)
    elif data.startswith('back_'):
        game_id = int(data.split('_')[1])
        await back_to_main_settings(query, game_id, user_id)

async def show_role_settings(query, game_id: int, user_id: int):
    """Показать настройки ролей"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может изменять настройки!", show_alert=True)
        return

    settings = game_data['settings']

    # Создаем клавиатуру для настроек ролей
    keyboard = [
        [
            InlineKeyboardButton(
                f"{'✅' if settings['doctor'] else '❌'} Доктор",
                callback_data=f"toggle_role_{game_id}_doctor"
            )
        ],
        [
            InlineKeyboardButton(
                f"{'✅' if settings['whore'] else '❌'} Путана",
                callback_data=f"toggle_role_{game_id}_whore"
            )
        ],
        [
            InlineKeyboardButton(
                f"{'✅' if settings['don'] else '❌'} Дон мафии",
                callback_data=f"toggle_role_{game_id}_don"
            )
        ],
        [
            InlineKeyboardButton(
                f"{'✅' if settings['sheriff'] else '❌'} Шериф",
                callback_data=f"toggle_role_{game_id}_sheriff"
            )
        ],
        [
            InlineKeyboardButton("🔙 Назад", callback_data=f"back_{game_id}")
        ]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "🎭 *Настройки ролей:*\n\nВыбери, какие роли будут доступны в игре:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def show_time_settings(query, game_id: int, user_id: int):
    """Показать настройки времени"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может изменять настройки!", show_alert=True)
        return

    settings = game_data['settings']

    # Создаем клавиатуру для настроек времени
    keyboard = [
        [
            InlineKeyboardButton(
                f"⏰ Время обсуждения: {settings['discussion_time']}с",
                callback_data=f"change_time_{game_id}_discussion"
            )
        ],
        [
            InlineKeyboardButton(
                f"🗳️ Время голосования: {settings['voting_time']}с",
                callback_data=f"change_time_{game_id}_voting"
            )
        ],
        [
            InlineKeyboardButton(
                f"🌙 Время ночи: {settings.get('night_time', 60)}с",
                callback_data=f"change_time_{game_id}_night"
            )
        ],
        [
            InlineKeyboardButton("🔙 Назад", callback_data=f"back_{game_id}")
        ]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "⏰ *Настройки времени:*\n\nВыбери, сколько времени будет длиться каждая фаза игры:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def toggle_role_setting(query, game_id: int, role: str, user_id: int):
    """Переключение настройки роли"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может изменять настройки!", show_alert=True)
        return

    # Переключаем настройку роли
    game_data['settings'][role] = not game_data['settings'][role]

    # Сохраняем в БД
    await update_game_settings(game_id, game_data['settings'])

    # Возвращаемся к настройкам ролей
    await show_role_settings(query, game_id, user_id)

async def change_time_setting(query, game_id: int, time_type: str, user_id: int):
    """Изменение настройки времени"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может изменять настройки!", show_alert=True)
        return

    # Создаем клавиатуру с вариантами времени
    time_options = {
        'discussion': [60, 120, 180],  # 1, 2, 3 минуты
        'voting': [30, 60, 90],        # 30, 60, 90 секунд
        'night': [30, 60, 90]          # 30, 60, 90 секунд
    }

    keyboard = []
    for time_value in time_options[time_type]:
        keyboard.append([
            InlineKeyboardButton(
                f"{time_value} секунд",
                callback_data=f"set_time_{game_id}_{time_type}_{time_value}"
            )
        ])

    keyboard.append([
        InlineKeyboardButton("🔙 Назад", callback_data=f"time_settings_{game_id}")
    ])

    reply_markup = InlineKeyboardMarkup(keyboard)

    time_names = {
        'discussion': 'обсуждения',
        'voting': 'голосования',
        'night': 'ночи'
    }

    await query.edit_message_text(
        f"⏰ *Настройка времени {time_names[time_type]}:*\n\nВыбери продолжительность:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def set_time_value(query, game_id: int, time_type: str, time_value: int, user_id: int):
    """Установка значения времени"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может изменять настройки!", show_alert=True)
        return

    # Обновляем настройку времени
    game_data['settings'][f"{time_type}_time"] = time_value

    # Сохраняем в БД
    await update_game_settings(game_id, game_data['settings'])

    # Возвращаемся к настройкам времени
    await show_time_settings(query, game_id, user_id)

async def back_to_main_settings(query, game_id: int, user_id: int):
    """Возврат к главному меню настроек"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может изменять настройки!", show_alert=True)
        return

    from handlers.game_handlers import show_game_settings
    await show_game_settings(query, game_id, user_id)

def setup_settings_handlers(application):
    """Регистрация обработчиков настроек"""
    application.add_handler(CallbackQueryHandler(settings_handler, pattern="^(role_settings_|time_settings_|toggle_role_|change_time_|set_time_|back_)"))
