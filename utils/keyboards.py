from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def create_lobby_keyboard(game_id: int):
    """Клавиатура для лобби игры"""
    keyboard = [
        [InlineKeyboardButton("📋 Список игроков", callback_data=f"players_{game_id}")],
        [InlineKeyboardButton("⚙️ Настройки игры", callback_data=f"settings_{game_id}")],
        [InlineKeyboardButton("▶️ Начать игру", callback_data=f"start_{game_id}")],
        [InlineKeyboardButton("❌ Отменить игру", callback_data=f"cancel_{game_id}")]
    ]
    return InlineKeyboardMarkup(keyboard)

def create_settings_keyboard(game_settings: dict, game_id: int):
    """Клавиатура для настроек игры"""
    doctor_text = "✅ Доктор" if game_settings.get('doctor', True) else "❌ Доктор"
    whore_text = "✅ Путана" if game_settings.get('whore', True) else "❌ Путана"
    don_text = "✅ Дон" if game_settings.get('don', True) else "❌ Дон"
    sheriff_text = "✅ Шериф" if game_settings.get('sheriff', True) else "❌ Шериф"

    discussion_time = game_settings.get('discussion_time', 120)
    voting_time = game_settings.get('voting_time', 60)

    keyboard = [
        [InlineKeyboardButton(doctor_text, callback_data=f"toggle_doctor_{game_id}")],
        [InlineKeyboardButton(whore_text, callback_data=f"toggle_whore_{game_id}")],
        [InlineKeyboardButton(don_text, callback_data=f"toggle_don_{game_id}")],
        [InlineKeyboardButton(sheriff_text, callback_data=f"toggle_sheriff_{game_id}")],
        [
            InlineKeyboardButton("Обсуждение: 1м", callback_data=f"set_discussion_60_{game_id}"),
            InlineKeyboardButton("2м", callback_data=f"set_discussion_120_{game_id}"),
            InlineKeyboardButton("3м", callback_data=f"set_discussion_180_{game_id}")
        ],
        [
            InlineKeyboardButton("Голосование: 30с", callback_data=f"set_voting_30_{game_id}"),
            InlineKeyboardButton("60с", callback_data=f"set_voting_60_{game_id}"),
            InlineKeyboardButton("90с", callback_data=f"set_voting_90_{game_id}")
        ],
        [InlineKeyboardButton("🔙 Назад", callback_data=f"back_lobby_{game_id}")]
    ]
    return InlineKeyboardMarkup(keyboard)

def create_night_action_keyboard(players: list, action_type: str, game_id: int):
    """Клавиатура для ночных действий"""
    keyboard = []
    for player in players:
        if player['is_alive']:
            player_name = player['username']
            keyboard.append([
                InlineKeyboardButton(
                    f"🎯 {player_name}",
                    callback_data=f"night_{action_type}_{player['player_id']}_{game_id}"
                )
            ])

    # Кнопка пропуска действия
    keyboard.append([
        InlineKeyboardButton(
            "⏭️ Пропустить действие",
            callback_data=f"night_skip_{action_type}_{game_id}"
        )
    ])

    return InlineKeyboardMarkup(keyboard)

def create_voting_keyboard(players: list, game_id: int):
    """Клавиатура для голосования днем"""
    keyboard = []
    for player in players:
        if player['is_alive']:
            player_name = player['username']
            keyboard.append([
                InlineKeyboardButton(
                    f"🗳️ {player_name}",
                    callback_data=f"vote_{player['player_id']}_{game_id}"
                )
            ])

    # Кнопка воздержания
    keyboard.append([
        InlineKeyboardButton(
            "🤷 Воздержаться",
            callback_data=f"vote_abstain_{game_id}"
        )
    ])

    return InlineKeyboardMarkup(keyboard)
