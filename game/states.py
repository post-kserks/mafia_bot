"""
Модуль для управления состояниями игры
"""

from enum import Enum

class GameState(Enum):
    """Состояния игры"""
    LOBBY = "lobby"          # Набор игроков
    NIGHT = "night"          # Ночная фаза
    DAY = "day"              # Дневная фаза
    VOTING = "voting"        # Голосование
    FINISHED = "finished"    # Игра завершена

class PlayerState(Enum):
    """Состояния игрока"""
    ALIVE = "alive"
    DEAD = "dead"
    AFK = "afk"

class ActionType(Enum):
    """Типы действий"""
    KILL = "kill"
    HEAL = "heal"
    CHECK_MAFIA = "check_mafia"
    CHECK_SHERIFF = "check_sheriff"
    BLOCK = "block"
    VOTE = "vote"
