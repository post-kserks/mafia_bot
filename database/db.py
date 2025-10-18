import aiosqlite
import json
from datetime import datetime
from config import DEFAULT_GAME_SETTINGS, GAME_STATES

async def init_db():
    """Инициализация базы данных"""
    async with aiosqlite.connect('mafia.db') as db:
        # Создание таблицы games
        await db.execute('''
            CREATE TABLE IF NOT EXISTS games (
                game_id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                creator_id INTEGER NOT NULL,
                state TEXT DEFAULT 'lobby',
                settings TEXT DEFAULT '{}',
                current_night INTEGER DEFAULT 1,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Создание таблицы players
        await db.execute('''
            CREATE TABLE IF NOT EXISTS players (
                player_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                game_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                role TEXT,
                is_alive BOOLEAN DEFAULT TRUE,
                vote INTEGER DEFAULT NULL,
                last_healed INTEGER DEFAULT NULL,
                last_blocked INTEGER DEFAULT NULL,
                FOREIGN KEY (game_id) REFERENCES games (game_id)
            )
        ''')

        # Создание таблицы night_actions
        await db.execute('''
            CREATE TABLE IF NOT EXISTS night_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id INTEGER NOT NULL,
                night_number INTEGER NOT NULL,
                actor_id INTEGER NOT NULL,
                target_id INTEGER,
                action_type TEXT NOT NULL,
                successful BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (game_id) REFERENCES games (game_id),
                FOREIGN KEY (actor_id) REFERENCES players (player_id),
                FOREIGN KEY (target_id) REFERENCES players (player_id)
            )
        ''')

        await db.commit()

async def create_game(chat_id: int, creator_id: int, settings: dict = None) -> int:
    """Создание новой игры"""
    if settings is None:
        settings = DEFAULT_GAME_SETTINGS

    async with aiosqlite.connect('mafia.db') as db:
        cursor = await db.execute(
            'INSERT INTO games (chat_id, creator_id, settings) VALUES (?, ?, ?)',
            (chat_id, creator_id, json.dumps(settings))
        )
        await db.commit()
        return cursor.lastrowid

async def get_game(game_id: int) -> dict:
    """Получение информации об игре"""
    async with aiosqlite.connect('mafia.db') as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute('SELECT * FROM games WHERE game_id = ?', (game_id,))
        game = await cursor.fetchone()
        return dict(game) if game else None

async def update_game_state(game_id: int, state: str):
    """Обновление состояния игры"""
    async with aiosqlite.connect('mafia.db') as db:
        await db.execute(
            'UPDATE games SET state = ? WHERE game_id = ?',
            (state, game_id)
        )
        await db.commit()

async def update_game_settings(game_id: int, settings: dict):
    """Обновление настроек игры"""
    async with aiosqlite.connect('mafia.db') as db:
        await db.execute(
            'UPDATE games SET settings = ? WHERE game_id = ?',
            (json.dumps(settings), game_id)
        )
        await db.commit()

async def add_player_to_game(game_id: int, user_id: int, username: str):
    """Добавление игрока в игру"""
    async with aiosqlite.connect('mafia.db') as db:
        # Проверяем, не добавлен ли уже игрок
        cursor = await db.execute(
            'SELECT * FROM players WHERE game_id = ? AND user_id = ?',
            (game_id, user_id)
        )
        existing = await cursor.fetchone()

        if not existing:
            await db.execute(
                'INSERT INTO players (user_id, game_id, username) VALUES (?, ?, ?)',
                (user_id, game_id, username)
            )
            await db.commit()

async def get_players_in_game(game_id: int) -> list:
    """Получение списка игроков в игре"""
    async with aiosqlite.connect('mafia.db') as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            'SELECT * FROM players WHERE game_id = ? ORDER BY player_id',
            (game_id,)
        )
        players = await cursor.fetchall()
        return [dict(player) for player in players]

async def remove_player_from_game(game_id: int, user_id: int):
    """Удаление игрока из игры"""
    async with aiosqlite.connect('mafia.db') as db:
        await db.execute(
            'DELETE FROM players WHERE game_id = ? AND user_id = ?',
            (game_id, user_id)
        )
        await db.commit()

async def update_player_role(player_id: int, role: str):
    """Обновление роли игрока"""
    async with aiosqlite.connect('mafia.db') as db:
        await db.execute(
            'UPDATE players SET role = ? WHERE player_id = ?',
            (role, player_id)
        )
        await db.commit()

async def get_player_by_id(player_id: int) -> dict:
    """Получение игрока по ID"""
    async with aiosqlite.connect('mafia.db') as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute('SELECT * FROM players WHERE player_id = ?', (player_id,))
        player = await cursor.fetchone()
        return dict(player) if player else None

async def save_night_action(game_id: int, actor_id: int, target_id: int, action_type: str, night_number: int = 1):
    """Сохранение ночного действия"""
    async with aiosqlite.connect('mafia.db') as db:
        await db.execute(
            '''INSERT INTO night_actions
               (game_id, night_number, actor_id, target_id, action_type)
               VALUES (?, ?, ?, ?, ?)''',
            (game_id, night_number, actor_id, target_id, action_type)
        )
        await db.commit()

async def get_night_actions(game_id: int, night_number: int = 1):
    """Получение ночных действий для игры и ночи"""
    async with aiosqlite.connect('mafia.db') as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            '''SELECT * FROM night_actions
               WHERE game_id = ? AND night_number = ?''',
            (game_id, night_number)
        )
        actions = await cursor.fetchall()
        return [dict(action) for action in actions]

async def update_player_field(player_id: int, field: str, value):
    """Обновление поля игрока"""
    async with aiosqlite.connect('mafia.db') as db:
        await db.execute(
            f'UPDATE players SET {field} = ? WHERE player_id = ?',
            (value, player_id)
        )
        await db.commit()

async def get_active_games():
    """Получение всех активных игр (для восстановления после перезапуска)"""
    async with aiosqlite.connect('mafia.db') as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            'SELECT * FROM games WHERE state != ?',
            (GAME_STATES['FINISHED'],)
        )
        games = await cursor.fetchall()
        return [dict(game) for game in games]
