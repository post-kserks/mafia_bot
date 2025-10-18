"""
Модуль основной игровой логики
"""

import asyncio
import random
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database.db import (
    get_players_in_game, update_game_state, get_night_actions,
    update_player_field, save_night_action
)
from config import GAME_STATES, DEFAULT_GAME_SETTINGS
from game.roles import Role

async def start_night_phase(game_id: int, game_data: dict, context: ContextTypes.DEFAULT_TYPE):
    """Начало ночной фазы"""
    try:
        # Обновляем состояние игры
        game_data['state'] = GAME_STATES['NIGHT']
        await update_game_state(game_id, GAME_STATES['NIGHT'])

        # Получаем настройки времени
        night_time = game_data['settings'].get('night_time', DEFAULT_GAME_SETTINGS.get('night_time', 60))

        # Отправляем сообщение в групповой чат
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text=f"🌙 *Ночь опускается на город...*\n\nВсе жители засыпают. Просыпаются особые роли...\n\n_У вас {night_time} секунд для действий_",
            parse_mode='Markdown'
        )

        # Получаем игроков с ролями
        players = await get_players_in_game(game_id)
        alive_players = [p for p in players if p['is_alive']]

        # Отправляем действия специальным ролям
        await send_night_actions(game_id, alive_players, context)

        # Ждем выполнения действий (время из настроек)
        await asyncio.sleep(night_time)

        # Обрабатываем ночные действия
        await process_night_actions(game_id, game_data, context)

    except Exception as e:
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="❌ Произошла ошибка в ночной фазе."
        )

async def send_night_actions(game_id: int, players: list, context: ContextTypes.DEFAULT_TYPE):
    """Отправка запросов на ночные действия"""
    for player in players:
        try:
            if player['role'] == Role.WHORE.value:
                await send_whore_action(game_id, player, players, context)
            elif player['role'] == Role.DON.value:
                await send_don_action(game_id, player, players, context)
            elif player['role'] == Role.MAFIA.value:
                await send_mafia_action(game_id, player, players, context)
            elif player['role'] == Role.SHERIFF.value:
                await send_sheriff_action(game_id, player, players, context)
            elif player['role'] == Role.DOCTOR.value:
                await send_doctor_action(game_id, player, players, context)

        except Exception as e:
            # Логируем ошибку, но не прерываем игру
            print(f"Error sending action to {player['username']}: {e}")

async def send_whore_action(game_id: int, player: dict, players: list, context: ContextTypes.DEFAULT_TYPE):
    """Отправка действия путаны"""
    # Фильтруем игроков, которых можно блокировать (все живые, кроме себя, и не заблокированного в прошлую ночь)
    available_players = [
        p for p in players
        if p['player_id'] != player['player_id'] and
        p['player_id'] != player.get('last_blocked')
    ]

    if not available_players:
        return

    keyboard = []
    for target in available_players:
        keyboard.append([InlineKeyboardButton(
            f"👤 {target['username']}",
            callback_data=f"night_whore_{game_id}_{player['player_id']}_{target['player_id']}"
        )])

    keyboard.append([InlineKeyboardButton(
        "❌ Пропустить действие",
        callback_data=f"night_skip_{game_id}_{player['player_id']}_whore"
    )])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await context.bot.send_message(
        chat_id=player['user_id'],
        text="💃 *Твоя очередь действовать!*\n\nВыбери игрока, которого хочешь заблокировать этой ночью:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def send_don_action(game_id: int, player: dict, players: list, context: ContextTypes.DEFAULT_TYPE):
    """Отправка действия дона мафии"""
    # Дон может проверять любого живого игрока
    available_players = [p for p in players if p['player_id'] != player['player_id']]

    if not available_players:
        return

    keyboard = []
    for target in available_players:
        keyboard.append([InlineKeyboardButton(
            f"👤 {target['username']}",
            callback_data=f"night_don_{game_id}_{player['player_id']}_{target['player_id']}"
        )])

    keyboard.append([InlineKeyboardButton(
        "❌ Пропустить действие",
        callback_data=f"night_skip_{game_id}_{player['player_id']}_don"
    )])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await context.bot.send_message(
        chat_id=player['user_id'],
        text="🕵️ *Твоя очередь действовать!*\n\nВыбери игрока, которого хочешь проверить на шерифа:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def send_mafia_action(game_id: int, player: dict, players: list, context: ContextTypes.DEFAULT_TYPE):
    """Отправка действия мафии"""
    # Мафия может голосовать за любого живого игрока (не мафию)
    available_players = [
        p for p in players
        if p['role'] not in [Role.MAFIA.value, Role.DON.value]
    ]

    if not available_players:
        return

    keyboard = []
    for target in available_players:
        keyboard.append([InlineKeyboardButton(
            f"👤 {target['username']}",
            callback_data=f"night_mafia_{game_id}_{player['player_id']}_{target['player_id']}"
        )])

    keyboard.append([InlineKeyboardButton(
        "❌ Пропустить действие",
        callback_data=f"night_skip_{game_id}_{player['player_id']}_mafia"
    )])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await context.bot.send_message(
        chat_id=player['user_id'],
        text="🔫 *Твоя очередь действовать!*\n\nГолосуй за игрока, которого хочешь убить этой ночью:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def send_sheriff_action(game_id: int, player: dict, players: list, context: ContextTypes.DEFAULT_TYPE):
    """Отправка действия шерифа"""
    # Шериф может проверять любого живого игрока кроме себя
    available_players = [p for p in players if p['player_id'] != player['player_id']]

    if not available_players:
        return

    keyboard = []
    for target in available_players:
        keyboard.append([InlineKeyboardButton(
            f"👤 {target['username']}",
            callback_data=f"night_sheriff_{game_id}_{player['player_id']}_{target['player_id']}"
        )])

    keyboard.append([InlineKeyboardButton(
        "❌ Пропустить действие",
        callback_data=f"night_skip_{game_id}_{player['player_id']}_sheriff"
    )])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await context.bot.send_message(
        chat_id=player['user_id'],
        text="👮 *Твоя очередь действовать!*\n\nВыбери игрока, которого хочешь проверить на причастность к мафии:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def send_doctor_action(game_id: int, player: dict, players: list, context: ContextTypes.DEFAULT_TYPE):
    """Отправка действия доктора"""
    # Доктор может лечить любого живого игрока, кроме того, кого лечил прошлой ночью
    available_players = [
        p for p in players
        if p['player_id'] != player.get('last_healed')
    ]

    if not available_players:
        return

    keyboard = []
    for target in available_players:
        keyboard.append([InlineKeyboardButton(
            f"👤 {target['username']}",
            callback_data=f"night_doctor_{game_id}_{player['player_id']}_{target['player_id']}"
        )])

    keyboard.append([InlineKeyboardButton(
        "❌ Пропустить действие",
        callback_data=f"night_skip_{game_id}_{player['player_id']}_doctor"
    )])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await context.bot.send_message(
        chat_id=player['user_id'],
        text="👨‍⚕️ *Твоя очередь действовать!*\n\nВыбери игрока, которого хочешь вылечить этой ночью:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def process_night_actions(game_id: int, game_data: dict, context: ContextTypes.DEFAULT_TYPE):
    """Обработка всех ночных действий в правильном порядке"""
    try:
        # Получаем все ночные действия для этой игры
        night_actions = await get_night_actions(game_id)

        # Получаем всех игроков
        players = await get_players_in_game(game_id)
        alive_players = {p['player_id']: p for p in players if p['is_alive']}

        # Словарь для хранения заблокированных игроков
        blocked_players = set()

        # 1. Обработка путаны
        whore_actions = [a for a in night_actions if a['action_type'] == 'block']
        for action in whore_actions:
            actor = alive_players.get(action['actor_id'])
            target = alive_players.get(action['target_id'])

            if actor and target and actor['player_id'] not in blocked_players:
                blocked_players.add(action['target_id'])
                # Сохраняем, кого блокировали
                await update_player_field(action['actor_id'], 'last_blocked', action['target_id'])

        # 2. Обработка дона мафии
        don_actions = [a for a in night_actions if a['action_type'] == 'check_sheriff']
        for action in don_actions:
            actor = alive_players.get(action['actor_id'])
            target = alive_players.get(action['target_id'])

            if actor and target and actor['player_id'] not in blocked_players:
                is_sheriff = (target['role'] == Role.SHERIFF.value)
                # Отправляем результат дону
                await context.bot.send_message(
                    chat_id=actor['user_id'],
                    text=f"🕵️ Результат проверки: игрок @{target['username']} {'является' if is_sheriff else 'не является'} шерифом."
                )

        # 3. Обработка мафии (совместное голосование)
        mafia_actions = [a for a in night_actions if a['action_type'] == 'kill']

        # Голосуют только те мафии, которые не заблокированы
        valid_mafia_actions = [
            a for a in mafia_actions
            if alive_players.get(a['actor_id']) and a['actor_id'] not in blocked_players
        ]

        # Подсчитываем голоса мафии
        votes = {}
        for action in valid_mafia_actions:
            if action['target_id'] in alive_players:
                votes[action['target_id']] = votes.get(action['target_id'], 0) + 1

        # Определяем жертву мафии
        mafia_victim_id = None
        if votes:
            max_votes = max(votes.values())
            candidates = [target_id for target_id, count in votes.items() if count == max_votes]
            if candidates:
                mafia_victim_id = random.choice(candidates)

        # 4. Обработка шерифа
        sheriff_actions = [a for a in night_actions if a['action_type'] == 'check_mafia']
        for action in sheriff_actions:
            actor = alive_players.get(action['actor_id'])
            target = alive_players.get(action['target_id'])

            if actor and target and actor['player_id'] not in blocked_players:
                # Проверка: является ли цель мафией? (но проверка дона дает "мирный")
                is_mafia = (target['role'] in [Role.MAFIA.value, Role.DON.value])
                # Отправляем результат шерифу
                result_text = "мафия" if is_mafia else "мирный житель"
                await context.bot.send_message(
                    chat_id=actor['user_id'],
                    text=f"👮 Результат проверки: игрок @{target['username']} - {result_text}."
                )

        # 5. Обработка доктора
        doctor_actions = [a for a in night_actions if a['action_type'] == 'heal']
        healed_players = set()
        for action in doctor_actions:
            actor = alive_players.get(action['actor_id'])
            target = alive_players.get(action['target_id'])

            if actor and target and actor['player_id'] not in blocked_players:
                # Проверяем, что доктор не лечил этого игрока прошлой ночью
                if action['target_id'] != actor.get('last_healed'):
                    healed_players.add(action['target_id'])
                    await update_player_field(action['actor_id'], 'last_healed', action['target_id'])

        # Применяем результат убийства мафии
        killed_player = None
        if mafia_victim_id and mafia_victim_id not in healed_players:
            await update_player_field(mafia_victim_id, 'is_alive', False)
            killed_player = alive_players.get(mafia_victim_id)

        # Переходим к дневной фазе
        await start_day_phase(game_id, game_data, context, killed_player)

    except Exception as e:
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="❌ Произошла ошибка при обработке ночных действий."
        )

async def start_day_phase(game_id: int, game_data: dict, context: ContextTypes.DEFAULT_TYPE, killed_player: dict = None):
    """Начало дневной фазы"""
    try:
        # Обновляем состояние игры
        game_data['state'] = GAME_STATES['DAY']
        await update_game_state(game_id, GAME_STATES['DAY'])

        # Формируем сообщение о результатах ночи
        if killed_player:
            message_text = f"☀️ *Наступает утро...*\n\n☠️ Ночью был убит игрок @{killed_player['username']}.\n\n"
        else:
            message_text = f"☀️ *Наступает утро...*\n\n🌅 Ночь прошла спокойно. Никто не погиб.\n\n"

        message_text += "Город просыпается. Начинается дневное обсуждение!"

        # Отправляем сообщение в групповой чат
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text=message_text,
            parse_mode='Markdown'
        )

        # Проверяем условия победы
        players = await get_players_in_game(game_id)
        winner = check_win_condition(players)
        if winner:
            await end_game(game_id, game_data, context, winner)
        else:
            # Запускаем дневное обсуждение
            await start_discussion(game_id, game_data, context)

    except Exception as e:
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="❌ Произошла ошибка в дневной фазе."
        )

async def start_discussion(game_id: int, game_data: dict, context: ContextTypes.DEFAULT_TYPE):
    """Начало дневного обсуждения"""
    try:
        # Получаем живых игроков
        players = await get_players_in_game(game_id)
        alive_players = [p for p in players if p['is_alive']]

        # Получаем настройки времени
        discussion_time = game_data['settings'].get('discussion_time', DEFAULT_GAME_SETTINGS['discussion_time'])

        # Объявляем начало обсуждения
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text=f"🗣️ *Начинается дневное обсуждение!*\n\nУ вас {discussion_time // 60} минут для обсуждения. После этого начнется голосование.",
            parse_mode='Markdown'
        )

        # Ждем время обсуждения
        await asyncio.sleep(discussion_time)

        # Начинаем голосование
        await start_voting(game_id, game_data, context, alive_players)

    except Exception as e:
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="❌ Произошла ошибка при обсуждении."
        )

async def start_voting(game_id: int, game_data: dict, context: ContextTypes.DEFAULT_TYPE, alive_players: list):
    """Начало голосования"""
    try:
        # Обновляем состояние игры
        game_data['state'] = GAME_STATES['VOTING']

        # Получаем настройки времени
        voting_time = game_data['settings'].get('voting_time', DEFAULT_GAME_SETTINGS['voting_time'])

        # Отправляем сообщение о начале голосования
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text=f"🗳️ *Начинается голосование!*\n\nУ вас {voting_time} секунд, чтобы проголосовать за подозреваемого.",
            parse_mode='Markdown'
        )

        # Отправляем клавиатуры для голосования всем живым игрокам
        for player in alive_players:
            await send_voting_keyboard(game_id, player, alive_players, context, game_data)

        # Ждем время голосования
        await asyncio.sleep(voting_time)

        # Обрабатываем результаты голосования
        await process_voting_results(game_id, game_data, context)

    except Exception as e:
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="❌ Произошла ошибка при голосовании."
        )

async def send_voting_keyboard(game_id: int, voter: dict, candidates: list, context: ContextTypes.DEFAULT_TYPE, game_data: dict):
    """Отправка клавиатуры для голосования"""
    try:
        # Создаем клавиатуру с кандидатами (исключая самого голосующего)
        keyboard = []
        for candidate in candidates:
            if candidate['player_id'] != voter['player_id']:
                keyboard.append([InlineKeyboardButton(
                    f"👤 {candidate['username']}",
                    callback_data=f"vote_{game_id}_{voter['player_id']}_{candidate['player_id']}"
                )])

        # Добавляем кнопку для воздержания
        keyboard.append([InlineKeyboardButton(
            "🤚 Воздержаться",
            callback_data=f"vote_abstain_{game_id}_{voter['player_id']}"
        )])

        reply_markup = InlineKeyboardMarkup(keyboard)

        await context.bot.send_message(
            chat_id=voter['user_id'],
            text="🗳️ *Голосование началось!*\n\nВыбери игрока, за которого хочешь проголосовать:",
            parse_mode='Markdown',
            reply_markup=reply_markup
        )

    except Exception as e:
        # Если не удалось отправить ЛС, уведомляем в групповой чат
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text=f"❌ Не удалось отправить клавиатуру голосования игроку @{voter['username']}."
        )

async def process_voting_results(game_id: int, game_data: dict, context: ContextTypes.DEFAULT_TYPE):
    """Обработка результатов голосования"""
    try:
        # Получаем всех игроков и их голоса
        players = await get_players_in_game(game_id)
        alive_players = [p for p in players if p['is_alive']]

        # Подсчитываем голоса
        votes = {}
        abstentions = 0

        for player in alive_players:
            if player['vote']:
                votes[player['vote']] = votes.get(player['vote'], 0) + 1
            else:
                abstentions += 1

        # Определяем результат
        if not votes:
            # Никто не проголосовал
            await context.bot.send_message(
                chat_id=game_data['chat_id'],
                text="🗳️ *Результаты голосования:*\n\nНикто не проголосовал. Ничья!",
                parse_mode='Markdown'
            )
        else:
            # Находим игрока с максимальным количеством голосов
            max_votes = max(votes.values())
            candidates = [player_id for player_id, count in votes.items() if count == max_votes]

            if len(candidates) > 1:
                # Ничья
                await context.bot.send_message(
                    chat_id=game_data['chat_id'],
                    text="🗳️ *Результаты голосования:*\n\nНичья! Никто не будет линчеван.",
                    parse_mode='Markdown'
                )
            else:
                # Один победитель
                executed_player_id = candidates[0]
                executed_player = next((p for p in players if p['player_id'] == executed_player_id), None)

                if executed_player:
                    # Линчуем игрока
                    await update_player_field(executed_player_id, 'is_alive', False)

                    await context.bot.send_message(
                        chat_id=game_data['chat_id'],
                        text=f"🗳️ *Результаты голосования:*\n\n☠️ Игрок @{executed_player['username']} был линчеван толпой!",
                        parse_mode='Markdown'
                    )

        # Сбрасываем голоса для следующего раунда
        for player in alive_players:
            await update_player_field(player['player_id'], 'vote', None)

        # Проверяем условия победы
        players = await get_players_in_game(game_id)
        winner = check_win_condition(players)
        if winner:
            await end_game(game_id, game_data, context, winner)
        else:
            # Увеличиваем счетчик ночи и начинаем следующую ночь
            from handlers.game_handlers import active_games
            if game_id in active_games:
                active_games[game_id]['current_night'] = active_games[game_id].get('current_night', 1) + 1

            # Начинаем следующую ночь
            await start_night_phase(game_id, game_data, context)

    except Exception as e:
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="❌ Произошла ошибка при обработке результатов голосования."
        )

async def end_game(game_id: int, game_data: dict, context: ContextTypes.DEFAULT_TYPE, winner: str):
    """Завершение игры"""
    try:
        # Обновляем состояние игры
        game_data['state'] = GAME_STATES['FINISHED']
        await update_game_state(game_id, GAME_STATES['FINISHED'])

        # Получаем игроков
        players = await get_players_in_game(game_id)

        # Формируем сообщение о победе
        if winner == 'mafia':
            winner_text = "🔫 Мафия"
            winner_description = "Мафия взяла верх над городом!"
        else:
            winner_text = "👨‍🌾 Мирные жители"
            winner_description = "Город очищен от мафии!"

        # Формируем список игроков и их ролей
        roles_text = "\n".join([f"👤 @{p['username']} - {get_role_display_name(p['role'])}" for p in players])

        # Сообщаем о победе
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text=f"🎉 *Игра окончена! Победа за {winner_text}!*\n\n{winner_description}\n\n*Состав игроков:*\n{roles_text}\n\nСпасибо за игру! 🎮",
            parse_mode='Markdown'
        )

        # Удаляем игру из активных
        from handlers.game_handlers import active_games
        if game_id in active_games:
            del active_games[game_id]

    except Exception as e:
        await context.bot.send_message(
            chat_id=game_data['chat_id'],
            text="❌ Произошла ошибка при завершении игры."
        )

def get_role_display_name(role_value: str) -> str:
    """Получение отображаемого названия роли"""
    role_map = {
        'civilian': '👨‍🌾 Мирный житель',
        'mafia': '🔫 Мафия',
        'don': '🕵️ Дон мафии',
        'sheriff': '👮 Шериф',
        'doctor': '👨‍⚕️ Доктор',
        'whore': '💃 Путана'
    }
    return role_map.get(role_value, role_value)

def check_win_condition(players: list) -> str:
    """
    Проверка условий победы

    Returns:
        'mafia' - победа мафии
        'civilians' - победа мирных
        None - игра продолжается
    """
    alive_players = [p for p in players if p['is_alive']]
    mafia_count = sum(1 for p in alive_players if p['role'] in [Role.MAFIA.value, Role.DON.value])
    civilian_count = len(alive_players) - mafia_count

    if mafia_count >= civilian_count:
        return 'mafia'
    elif mafia_count == 0:
        return 'civilians'
    else:
        return None
