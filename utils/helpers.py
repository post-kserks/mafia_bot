import random
import json
from game.roles import get_role_distribution, ROLE_DESCRIPTIONS, Role

async def assign_roles(players: list, settings: dict) -> list:
    """Распределение ролей среди игроков"""
    player_count = len(players)
    role_distribution = get_role_distribution(player_count)

    # Применяем настройки игры
    if not settings.get('doctor', True):
        role_distribution.pop(Role.DOCTOR.value, None)
    if not settings.get('whore', True):
        role_distribution.pop(Role.WHORE.value, None)
    if not settings.get('don', True):
        role_distribution.pop(Role.DON.value, None)
    if not settings.get('sheriff', True):
        role_distribution.pop(Role.SHERIFF.value, None)

    # Создаем список ролей
    roles = []
    for role, count in role_distribution.items():
        roles.extend([role] * count)

    # Если ролей не хватает (из-за отключенных настроек), добавляем мирных
    while len(roles) < player_count:
        roles.append(Role.CIVILIAN.value)

    # Перемешиваем роли
    random.shuffle(roles)

    # Назначаем роли игрокам
    for i, player in enumerate(players):
        player['role'] = roles[i]

    return players

async def get_mafia_team_string(players: list) -> str:
    """Получить строку с составом мафии"""
    mafia_players = []
    for player in players:
        if player['role'] in [Role.MAFIA.value, Role.DON.value]:
            mafia_players.append(player['username'])

    if mafia_players:
        return ", ".join(mafia_players)
    return "нет"

async def format_role_message(player: dict, players: list) -> str:
    """Форматирование сообщения с ролью для игрока"""
    role_description = ROLE_DESCRIPTIONS.get(player['role'], "")

    if player['role'] in [Role.MAFIA.value, Role.DON.value]:
        mafia_team = await get_mafia_team_string(players)
        return role_description.format(mafia_team=mafia_team)

    return role_description

async def check_win_condition(players: list) -> str:
    """Проверка условий победы"""
    alive_players = [p for p in players if p['is_alive']]
    mafia_count = len([p for p in alive_players if p['role'] in [Role.MAFIA.value, Role.DON.value]])
    civilian_count = len([p for p in alive_players if p['role'] not in [Role.MAFIA.value, Role.DON.value]])

    if mafia_count == 0:
        return "civilians"
    elif mafia_count >= civilian_count:
        return "mafia"
    else:
        return "continue"

async def get_player_display_info(players: list, show_roles: bool = False) -> str:
    """Получить отформатированную информацию об игроках"""
    lines = []
    for i, player in enumerate(players, 1):
        status = "❤️" if player['is_alive'] else "💀"
        role = f" ({player['role']})" if show_roles else ""
        lines.append(f"{i}. {status} {player['username']}{role}")

    return "\n".join(lines)
