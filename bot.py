import logging
import asyncio
from telegram.ext import Application
from config import BOT_TOKEN
from database.db import init_db, get_active_games, get_players_in_game
from handlers.common_handlers import setup_common_handlers
from handlers.game_handlers import setup_game_handlers, active_games
from handlers.gameplay_handlers import setup_gameplay_handlers
from handlers.settings_handlers import setup_settings_handlers
import json

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

async def setup_database():
    """Инициализация базы данных"""
    try:
        await init_db()
        logger.info("База данных успешно инициализирована")
    except Exception as e:
        logger.error(f"Ошибка инициализации БД: {e}")

async def restore_active_games():
    """Восстановление активных игр после перезапуска бота"""
    try:
        games = await get_active_games()
        for game in games:
            game_id = game['game_id']

            # Получаем игроков для этой игры
            players = await get_players_in_game(game_id)

            # Восстанавливаем игру в памяти
            active_games[game_id] = {
                'chat_id': game['chat_id'],
                'creator_id': game['creator_id'],
                'players': [
                    {
                        'user_id': p['user_id'],
                        'username': p['username'],
                        'player_id': p['player_id'],
                        'role': p['role'],
                        'is_alive': p['is_alive']
                    } for p in players
                ],
                'state': game['state'],
                'settings': json.loads(game['settings']) if game['settings'] else {},
                'current_night': game['current_night']
            }

            logger.info(f"Восстановлена игра #{game_id} с {len(players)} игроками")

        logger.info(f"Всего восстановлено {len(active_games)} активных игр")

    except Exception as e:
        logger.error(f"Ошибка при восстановлении игр: {e}")

async def main():
    """Основная функция запуска бота"""
    try:
        # Инициализация БД и восстановление игр
        await setup_database()
        await restore_active_games()

        # Создание приложения
        application = Application.builder().token(BOT_TOKEN).build()

        # Настройка обработчиков
        setup_common_handlers(application)
        setup_game_handlers(application)
        setup_gameplay_handlers(application)
        setup_settings_handlers(application)

        # Запуск бота
        logger.info("Бот запускается...")
        await application.initialize()
        await application.start()
        await application.updater.start_polling()

        logger.info("Бот успешно запущен и работает")

        # Бесконечный цикл для поддержания работы бота
        while True:
            await asyncio.sleep(1)

    except asyncio.CancelledError:
        logger.info("Получен сигнал отмены")
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        # Корректное завершение работы
        if 'application' in locals():
            await application.updater.stop()
            await application.stop()
            await application.shutdown()
        logger.info("Бот завершил работу")

if __name__ == '__main__':
    try:
        # Запуск асинхронного main
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем (Ctrl+C)")
