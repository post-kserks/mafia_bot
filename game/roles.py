"""
Модуль для управления ролями и их распределением
"""

from enum import Enum

class Role(Enum):
    """Роли в игре"""
    CIVILIAN = "civilian"    # Мирный житель
    MAFIA = "mafia"          # Мафия
    DON = "don"              # Дон мафии
    SHERIFF = "sheriff"      # Шериф
    DOCTOR = "doctor"        # Доктор
    WHORE = "whore"          # Путана

# Описания ролей для отправки игрокам
ROLE_DESCRIPTIONS = {
    Role.CIVILIAN: {
        "name": "👨‍🌾 Мирный житель",
        "description": "Твоя цель - выявить и линчевать всех мафиози днем. Не имеешь особых способностей.",
        "night_action": "Отсутствует"
    },
    Role.MAFIA: {
        "name": "🔫 Мафия",
        "description": "Твоя цель - уничтожить всех мирных жителей. Каждую ночь ты просыпаешься с другими мафиози для выбора жертвы.",
        "night_action": "Совместное голосование за жертву"
    },
    Role.DON: {
        "name": "🕵️ Дон мафии",
        "description": "Ты - лидер мафии. Твоя цель та же, что и у мафии. Каждую ночь можешь проверить одного игрока на принадлежность к шерифу.",
        "night_action": "Проверка игрока на роль Шерифа"
    },
    Role.SHERIFF: {
        "name": "👮 Шериф",
        "description": "Твоя цель - найти и обезвредить мафию. Каждую ночь можешь проверить одного игрока на причастность к мафии.",
        "night_action": "Проверка игрока на принадлежность к мафии"
    },
    Role.DOCTOR: {
        "name": "👨‍⚕️ Доктор",
        "description": "Твоя цель - защищать мирных жителей. Каждую ночь можешь вылечить одного игрока (включая себя). Не можешь лечить одного игрока две ночи подряд.",
        "night_action": "Лечение игрока"
    },
    Role.WHORE: {
        "name": "💃 Путана",
        "description": "Твоя цель - помочь мирным жителям. Каждую ночь можешь заблокировать одного игрока, лишив его способности. Не можешь блокировать одного игрока две ночи подряд.",
        "night_action": "Блокировка игрока"
    }
}

def get_role_distribution(player_count: int, settings: dict) -> dict:
    """
    Распределение ролей в зависимости от количества игроков и настроек

    Args:
        player_count: Количество игроков
        settings: Настройки игры (какие роли активны)

    Returns:
        Словарь с распределением ролей
    """
    distribution = {}

    # Базовое распределение по количеству игроков
    if player_count == 5:
        distribution = {Role.MAFIA: 2, Role.SHERIFF: 1, Role.DOCTOR: 1, Role.CIVILIAN: 1}
    elif player_count == 6:
        distribution = {Role.MAFIA: 2, Role.DON: 1, Role.SHERIFF: 1, Role.DOCTOR: 1, Role.CIVILIAN: 1}
    elif player_count == 7:
        distribution = {Role.MAFIA: 2, Role.DON: 1, Role.SHERIFF: 1, Role.DOCTOR: 1, Role.CIVILIAN: 2}
    elif player_count == 8:
        distribution = {Role.MAFIA: 2, Role.DON: 1, Role.SHERIFF: 1, Role.DOCTOR: 1, Role.WHORE: 1, Role.CIVILIAN: 2}
    else:  # 9+ игроков
        mafia_count = 3 if player_count >= 9 else 2
        civilian_count = player_count - mafia_count - 4  # Дон, Шериф, Доктор, Путана

        distribution = {
            Role.MAFIA: mafia_count,
            Role.DON: 1,
            Role.SHERIFF: 1,
            Role.DOCTOR: 1,
            Role.WHORE: 1,
            Role.CIVILIAN: civilian_count
        }

    # Применяем настройки игры
    if not settings.get('don', True):
        if Role.DON in distribution:
            distribution[Role.MAFIA] = distribution.get(Role.MAFIA, 0) + distribution.pop(Role.DON)

    if not settings.get('sheriff', True):
        distribution.pop(Role.SHERIFF, None)
        distribution[Role.CIVILIAN] = distribution.get(Role.CIVILIAN, 0) + 1

    if not settings.get('doctor', True):
        distribution.pop(Role.DOCTOR, None)
        distribution[Role.CIVILIAN] = distribution.get(Role.CIVILIAN, 0) + 1

    if not settings.get('whore', True):
        distribution.pop(Role.WHORE, None)
        distribution[Role.CIVILIAN] = distribution.get(Role.CIVILIAN, 0) + 1

    return distribution

def distribute_roles(players: list, distribution: dict) -> list:
    """
    Распределение ролей между игроками

    Args:
        players: Список игроков
        distribution: Распределение ролей

    Returns:
        Список игроков с назначенными ролями
    """
    # Создаем список всех ролей согласно распределению
    all_roles = []
    for role, count in distribution.items():
        all_roles.extend([role] * count)

    # Перемешиваем роли
    import random
    random.shuffle(all_roles)

    # Назначаем роли игрокам
    players_with_roles = []
    for i, player in enumerate(players):
        player_with_role = player.copy()
        player_with_role['role'] = all_roles[i] if i < len(all_roles) else Role.CIVILIAN
        players_with_roles.append(player_with_role)

    return players_with_roles
