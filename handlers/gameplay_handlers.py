import logging
from telegram import Update
from telegram.ext import ContextTypes, CallbackQueryHandler
from database.db import get_game, get_player_by_id, save_night_action, update_player_field
from config import GAME_STATES

# Настройка логирования
logger = logging.getLogger(__name__)

async def night_action_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ночных действий"""
    query = update.callback_query
    await query.answer()

    data = query.data
    user_id = query.from_user.id

    # Разбираем callback_data
    # Формат: night_{role}_{game_id}_{actor_id}_{target_id} или night_skip_{game_id}_{actor_id}_{role}
    parts = data.split('_')
    action_type = parts[1]  # role или skip

    if action_type == 'skip':
        # Обработка пропуска действия
        game_id = int(parts[2])
        actor_id = int(parts[3])
        role = parts[4]

        # Проверяем, что игрок действительно имеет эту роль и действует в своей фазе
        game = await get_game(game_id)
        if not game or game['state'] != GAME_STATES['NIGHT']:
            await query.edit_message_text("❌ Действие не может быть выполнено: игра не в ночной фазе.")
            return

        player = await get_player_by_id(actor_id)
        if not player or player['user_id'] != user_id:
            await query.edit_message_text("❌ Ошибка: это действие предназначено не для вас.")
            return

        # Пропускаем действие
        await query.edit_message_text(f"ℹ️ Вы пропустили свое ночное действие ({role}).")

    else:
        # Обработка выбора цели
        role = action_type
        game_id = int(parts[2])
        actor_id = int(parts[3])
        target_id = int(parts[4])

        # Проверяем, что игра в ночной фазе
        game = await get_game(game_id)
        if not game or game['state'] != GAME_STATES['NIGHT']:
            await query.edit_message_text("❌ Действие не может быть выполнено: игра не в ночной фазе.")
            return

        # Проверяем, что актор - это тот, кто должен совершать действие
        actor = await get_player_by_id(actor_id)
        if not actor or actor['user_id'] != user_id:
            await query.edit_message_text("❌ Ошибка: это действие предназначено не для вас.")
            return

        # Проверяем, что цель существует и жива
        target = await get_player_by_id(target_id)
        if not target or not target['is_alive']:
            await query.edit_message_text("❌ Ошибка: выбранный игрок не найден или уже мертв.")
            return

        # Сохраняем действие в БД
        action_map = {
            'whore': 'block',
            'don': 'check_sheriff',
            'mafia': 'kill',
            'sheriff': 'check_mafia',
            'doctor': 'heal'
        }
        action_type_db = action_map.get(role)
        if not action_type_db:
            await query.edit_message_text("❌ Неизвестная роль.")
            return

        await save_night_action(game_id, actor_id, target_id, action_type_db)

        # Обновляем сообщение у пользователя
        if role == 'mafia':
            await query.edit_message_text(
                f"✅ Ваш голос против @{target['username']} учтен. Ожидайте решения всей мафии."
            )
        else:
            await query.edit_message_text(
                f"✅ Вы выбрали игрока @{target['username']} для действия '{action_type_db}'."
            )

async def voting_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик голосования"""
    query = update.callback_query
    await query.answer()

    data = query.data
    user_id = query.from_user.id

    # Разбираем callback_data
    # Формат: vote_{game_id}_{voter_id}_{candidate_id} или vote_abstain_{game_id}_{voter_id}
    parts = data.split('_')

    if parts[1] == 'abstain':
        # Обработка воздержания
        game_id = int(parts[2])
        voter_id = int(parts[3])

        # Проверяем, что игра в фазе голосования
        game = await get_game(game_id)
        if not game or game['state'] != 'voting':
            await query.edit_message_text("❌ Голосование уже завершено.")
            return

        # Проверяем, что голосующий - это тот, кто должен голосовать
        voter = await get_player_by_id(voter_id)
        if not voter or voter['user_id'] != user_id:
            await query.edit_message_text("❌ Ошибка: это голосование предназначено не для вас.")
            return

        # Сохраняем воздержание (vote = NULL)
        await update_player_field(voter_id, 'vote', None)
        await query.edit_message_text("✅ Вы воздержались от голосования.")

    else:
        # Обработка голоса за игрока
        game_id = int(parts[1])
        voter_id = int(parts[2])
        candidate_id = int(parts[3])

        # Проверяем, что игра в фазе голосования
        game = await get_game(game_id)
        if not game or game['state'] != 'voting':
            await query.edit_message_text("❌ Голосование уже завершено.")
            return

        # Проверяем, что голосующий - это тот, кто должен голосовать
        voter = await get_player_by_id(voter_id)
        if not voter or voter['user_id'] != user_id:
            await query.edit_message_text("❌ Ошибка: это голосование предназначено не для вас.")
            return

        # Проверяем, что кандидат существует и жив
        candidate = await get_player_by_id(candidate_id)
        if not candidate or not candidate['is_alive']:
            await query.edit_message_text("❌ Ошибка: выбранный игрок не найден или уже мертв.")
            return

        # Сохраняем голос
        await update_player_field(voter_id, 'vote', candidate_id)
        await query.edit_message_text(f"✅ Вы проголосовали против @{candidate['username']}.")

def setup_gameplay_handlers(application):
    """Регистрация обработчиков игрового процесса"""
    application.add_handler(CallbackQueryHandler(night_action_handler, pattern="^night_"))
    application.add_handler(CallbackQueryHandler(voting_handler, pattern="^vote"))
