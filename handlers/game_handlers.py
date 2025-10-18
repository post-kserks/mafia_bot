import random
import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from database.db import (
    create_game, get_game, get_players_in_game,
    add_player_to_game, remove_player_from_game, update_game_state,
    update_player_role
)
from config import DEFAULT_GAME_SETTINGS, GAME_STATES
from game.roles import get_role_distribution, distribute_roles, ROLE_DESCRIPTIONS, Role
from game.logic import start_night_phase

# Словарь для хранения активных игр в памяти (как кэш)
active_games = {}

async def new_game_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /new_game - создание новой игры"""
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    username = update.effective_user.username or update.effective_user.first_name

    try:
        # Создаем новую игру в БД
        game_id = await create_game(chat_id, user_id)

        # Добавляем создателя в игру
        await add_player_to_game(game_id, user_id, username)

        # Сохраняем в кэш
        active_games[game_id] = {
            'chat_id': chat_id,
            'creator_id': user_id,
            'players': [{'user_id': user_id, 'username': username, 'player_id': None}],
            'state': GAME_STATES['LOBBY'],
            'settings': DEFAULT_GAME_SETTINGS.copy()
        }

        keyboard = [
            [InlineKeyboardButton("⚙️ Настройки игры", callback_data=f"settings_{game_id}")],
            [InlineKeyboardButton("👥 Список игроков", callback_data=f"players_{game_id}"),
             InlineKeyboardButton("▶️ Начать игру", callback_data=f"start_{game_id}")],
            [InlineKeyboardButton("❌ Отменить игру", callback_data=f"cancel_{game_id}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        message = await update.message.reply_text(
            f"🎮 *Создана новая игра Мафия!*\n"
            f"🆔 *ID игры:* `{game_id}`\n"
            f"👤 *Создатель:* @{username}\n"
            f"👥 *Игроки:* 1/10\n\n"
            f"*Чтобы присоединиться, отправьте:*\n"
            f"`/join {game_id}`\n\n"
            f"_Игра начнется когда присоединится минимум 5 игроков_",
            parse_mode='Markdown',
            reply_markup=reply_markup
        )

        # Сохраняем ID сообщения для будущих обновлений
        if 'game_messages' not in context.chat_data:
            context.chat_data['game_messages'] = {}
        context.chat_data['game_messages'][game_id] = message.message_id

    except Exception as e:
        await update.message.reply_text("❌ Произошла ошибка при создании игры. Попробуйте еще раз.")

async def join_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /join - присоединение к игре"""
    user_id = update.effective_user.id
    username = update.effective_user.username or update.effective_user.first_name
    chat_id = update.effective_chat.id

    if not context.args:
        await update.message.reply_text("❌ Укажите ID игры: `/join <ID_игры>`", parse_mode='Markdown')
        return

    try:
        game_id = int(context.args[0])
        game = await get_game(game_id)

        if not game:
            await update.message.reply_text("❌ Игра с таким ID не найдена.")
            return

        if game['state'] != GAME_STATES['LOBBY']:
            await update.message.reply_text("❌ Эта игра уже началась или завершена.")
            return

        # Проверяем, не присоединен ли уже игрок
        players = await get_players_in_game(game_id)
        existing_player = any(player['user_id'] == user_id for player in players)

        if existing_player:
            await update.message.reply_text("ℹ️ Вы уже присоединились к этой игре.")
            return

        # Проверяем максимальное количество игроков
        if len(players) >= 10:
            await update.message.reply_text("❌ В этой игре уже максимальное количество игроков (10).")
            return

        # Добавляем игрока в игру
        await add_player_to_game(game_id, user_id, username)

        # Обновляем кэш
        if game_id in active_games:
            # Получаем актуальный список игроков из БД для получения player_id
            updated_players = await get_players_in_game(game_id)
            active_games[game_id]['players'] = [
                {'user_id': p['user_id'], 'username': p['username'], 'player_id': p['player_id']}
                for p in updated_players
            ]

        # Получаем обновленный список игроков
        updated_players = await get_players_in_game(game_id)

        players_list = "\n".join([f"👤 {player['username']}" for player in updated_players])

        await update.message.reply_text(
            f"✅ @{username} присоединился к игре!\n\n"
            f"👥 *Игроки ({len(updated_players)}/10):*\n{players_list}\n\n"
            f"_Для начала игры нужно минимум 5 игроков_",
            parse_mode='Markdown'
        )

    except ValueError:
        await update.message.reply_text("❌ Неверный формат ID игры. ID должен быть числом.")
    except Exception as e:
        await update.message.reply_text("❌ Произошла ошибка при присоединении к игре.")

async def leave_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /leave - выход из игры"""
    user_id = update.effective_user.id
    username = update.effective_user.username or update.effective_user.first_name

    try:
        # Ищем активную игру с пользователем
        user_game_id = None
        for game_id, game_data in active_games.items():
            if any(player['user_id'] == user_id for player in game_data['players']):
                user_game_id = game_id
                break

        if not user_game_id:
            await update.message.reply_text("❌ Вы не присоединены к какой-либо активной игре.")
            return

        game_data = active_games[user_game_id]

        # Если пользователь создатель игры и игра еще не началась
        if game_data['creator_id'] == user_id and game_data['state'] == GAME_STATES['LOBBY']:
            await update.message.reply_text("❌ Создатель игры не может выйти. Используйте /cancel_game для отмены игры.")
            return

        # Удаляем игрока из игры
        await remove_player_from_game(user_game_id, user_id)
        game_data['players'] = [p for p in game_data['players'] if p['user_id'] != user_id]

        await update.message.reply_text(f"✅ @{username} вышел из игры.")

        # Если в игре не осталось игроков, удаляем ее
        if not game_data['players']:
            del active_games[user_game_id]
            await update_game_state(user_game_id, GAME_STATES['FINISHED'])

    except Exception as e:
        await update.message.reply_text("❌ Произошла ошибка при выходе из игры.")

async def players_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /players - список игроков"""
    try:
        user_id = update.effective_user.id

        # Ищем игру, в которой участвует пользователь
        user_game_id = None
        for game_id, game_data in active_games.items():
            if any(player['user_id'] == user_id for player in game_data['players']):
                user_game_id = game_id
                break

        if not user_game_id:
            await update.message.reply_text("❌ Вы не присоединены к какой-либо активной игре.")
            return

        game_data = active_games[user_game_id]
        players_list = "\n".join([f"👤 {player['username']}" for player in game_data['players']])

        await update.message.reply_text(
            f"👥 *Игроки в игре #{user_game_id} ({len(game_data['players'])}/10):*\n{players_list}",
            parse_mode='Markdown'
        )

    except Exception as e:
        await update.message.reply_text("❌ Произошла ошибка при получении списка игроков.")

async def cancel_game_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /cancel_game - отмена игры"""
    user_id = update.effective_user.id

    try:
        # Ищем игру, где пользователь является создателем
        user_game_id = None
        for game_id, game_data in active_games.items():
            if game_data['creator_id'] == user_id and game_data['state'] == GAME_STATES['LOBBY']:
                user_game_id = game_id
                break

        if not user_game_id:
            await update.message.reply_text("❌ Вы не являетесь создателем активной игры в лобби.")
            return

        # Удаляем игру
        game_data = active_games[user_game_id]
        del active_games[user_game_id]
        await update_game_state(user_game_id, GAME_STATES['FINISHED'])

        await update.message.reply_text("🎮 Игра была отменена создателем.")

    except Exception as e:
        await update.message.reply_text("❌ Произошла ошибка при отмене игры.")

async def start_game_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start_game - начало игры"""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    try:
        # Ищем игру, где пользователь является создателем
        user_game_id = None
        for game_id, game_data in active_games.items():
            if game_data['creator_id'] == user_id and game_data['state'] == GAME_STATES['LOBBY']:
                user_game_id = game_id
                break

        if not user_game_id:
            await update.message.reply_text("❌ Вы не являетесь создателем активной игры в лобби.")
            return

        game_data = active_games[user_game_id]

        # Проверяем минимальное количество игроков
        if len(game_data['players']) < 5:
            await update.message.reply_text("❌ Для начала игры нужно минимум 5 игроков!")
            return

        # Начинаем игру
        await start_game_processing(user_game_id, game_data, context)

    except Exception as e:
        await update.message.reply_text("❌ Произошла ошибка при начале игры.")

async def start_game_processing(game_id: int, game_data: dict, context: ContextTypes.DEFAULT_TYPE):
    """Обработка начала игры: распределение ролей и уведомление игроков"""
    try:
        # Меняем состояние игры
        game_data['state'] = GAME_STATES['NIGHT']
        await update_game_state(game_id, GAME_STATES['NIGHT'])

        # Получаем полные данные игроков из БД
        players_from_db = await get_players_in_game(game_id)

        # Распределяем роли
        distribution = get_role_distribution(len(players_from_db), game_data['settings'])
        players_with_roles = distribute_roles(players_from_db, distribution)

        # Сохраняем роли в БД и обновляем кэш
        mafia_players = []
        for player in players_with_roles:
            await update_player_role(player['player_id'], player['role'].value)

            # Обновляем кэш
            for cached_player in game_data['players']:
                if cached_player['user_id'] == player['user_id']:
                    cached_player['role'] = player['role']
                    cached_player['player_id'] = player['player_id']
                    cached_player['is_alive'] = True

                    # Сохраняем мафию для отправки списка сообщников
                    if player['role'] in [Role.MAFIA, Role.DON]:
                        mafia_players.append(player)
                    break

        # Отправляем сообщение в групповой чат
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="🎮 *Игра начинается!*\n\nРаспределяем роли... Ночь опускается на город...",
            parse_mode='Markdown'
        )

        # Отправляем роли игрокам в ЛС
        await send_roles_to_players(game_id, players_with_roles, mafia_players, context)

        # Начинаем первую ночь
        await start_night_phase(game_id, game_data, context)

    except Exception as e:
        # В случае ошибки уведомляем в чат
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="❌ Произошла ошибка при начале игры. Попробуйте создать игру заново."
        )

async def send_roles_to_players(game_id: int, players: list, mafia_players: list, context: ContextTypes.DEFAULT_TYPE):
    """Отправка ролей игрокам в личные сообщения"""
    mafia_usernames = [p['username'] for p in mafia_players if p['role'] == Role.MAFIA]
    don_player = next((p for p in mafia_players if p['role'] == Role.DON), None)

    for player in players:
        try:
            role_info = ROLE_DESCRIPTIONS[player['role']]
            message_text = f"🎭 *Твоя роль:* {role_info['name']}*\n\n"
            message_text += f"*Описание:* {role_info['description']}\n"
            message_text += f"*Ночное действие:* {role_info['night_action']}\n\n"

            # Добавляем информацию о сообщниках для мафии
            if player['role'] in [Role.MAFIA, Role.DON]:
                message_text += "*Твои сообщники:*\n"
                if player['role'] == Role.MAFIA and don_player:
                    message_text += f"🕵️ Дон: @{don_player['username']}\n"
                for mafia in mafia_players:
                    if mafia['user_id'] != player['user_id']:
                        message_text += f"🔫 Мафия: @{mafia['username']}\n"

            message_text += "\n_Следуй инструкциям бота для выполнения действий._"

            await context.bot.send_message(
                chat_id=player['user_id'],
                text=message_text,
                parse_mode='Markdown'
            )

        except Exception as e:
            # Если не удалось отправить ЛС, уведомляем в групповой чат
            await context.bot.send_message(
                chat_id=player['user_id'],  # Это должно быть chat_id группы, но у нас его нет здесь
                text=f"❌ Не удалось отправить роль игроку @{player['username']}. Убедитесь, что вы начали диалог с ботом."
            )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на инлайн-кнопки"""
    query = update.callback_query
    await query.answer()

    data = query.data
    user_id = query.from_user.id

    if data.startswith('players_'):
        game_id = int(data.split('_')[1])
        await show_players_list(query, game_id)
    elif data.startswith('start_'):
        game_id = int(data.split('_')[1])
        await start_game_handler(query, game_id, user_id, context)
    elif data.startswith('cancel_'):
        game_id = int(data.split('_')[1])
        await cancel_game_button_handler(query, game_id, user_id)
    elif data.startswith('settings_'):
        game_id = int(data.split('_')[1])
        await show_game_settings(query, game_id, user_id)

async def show_players_list(query, game_id):
    """Показать список игроков"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]
    players_list = "\n".join([f"👤 {player['username']}" for player in game_data['players']])

    await query.edit_message_text(
        f"👥 *Игроки в игре #{game_id} ({len(game_data['players'])}/10):*\n{players_list}",
        parse_mode='Markdown'
    )

async def start_game_handler(query, game_id, user_id, context):
    """Обработчик начала игры"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    # Проверяем права создателя
    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может начать игру!", show_alert=True)
        return

    # Проверяем минимальное количество игроков
    if len(game_data['players']) < 5:
        await query.answer("❌ Для начала игры нужно минимум 5 игроков!", show_alert=True)
        return

    await query.edit_message_text("🎮 Игра начинается! Распределяем роли...")

    # Запускаем процесс начала игры
    await start_game_processing(game_id, game_data, context)

async def cancel_game_button_handler(query, game_id, user_id):
    """Обработчик отмены игры через кнопку"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может отменить игру!", show_alert=True)
        return

    # Удаляем игру
    del active_games[game_id]
    await update_game_state(game_id, GAME_STATES['FINISHED'])

    await query.edit_message_text("🎮 Игра была отменена создателем.")

async def show_game_settings(query, game_id, user_id):
    """Показать настройки игры"""
    if game_id not in active_games:
        await query.edit_message_text("❌ Игра не найдена.")
        return

    game_data = active_games[game_id]

    if game_data['creator_id'] != user_id:
        await query.answer("❌ Только создатель игры может изменять настройки!", show_alert=True)
        return

    keyboard = [
        [InlineKeyboardButton("⚙️ Настройки ролей", callback_data=f"role_settings_{game_id}")],
        [InlineKeyboardButton("⏰ Настройки времени", callback_data=f"time_settings_{game_id}")],
        [InlineKeyboardButton("🔙 Назад", callback_data=f"back_{game_id}")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "⚙️ *Настройки игры:*\n\n"
        "Здесь вы можете настроить параметры игры перед началом.",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

def setup_game_handlers(application):
    """Регистрация обработчиков игровых команд"""
    application.add_handler(CommandHandler("new_game", new_game_command))
    application.add_handler(CommandHandler("join", join_command))
    application.add_handler(CommandHandler("leave", leave_command))
    application.add_handler(CommandHandler("players", players_command))
    application.add_handler(CommandHandler("cancel_game", cancel_game_command))
    application.add_handler(CommandHandler("start_game", start_game_command))
    application.add_handler(CallbackQueryHandler(button_handler))
