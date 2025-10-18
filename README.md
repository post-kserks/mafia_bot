# 🎮 Telegram Бот для игры в Мафию

Бот для игры в классическую Мафию в Telegram с поддержкой всех основных ролей и настроек.

## 🚀 Быстрый старт

### Требования
- Docker и Docker Compose
- Telegram Bot Token от [@BotFather](https://t.me/BotFather)

### Установка

1. **Клонируйте репозиторий**
```bash
git clone <repository-url>
cd mafia_bot
```

2. **Настройте переменные окружения**
```bash
cp .env.example .env
# Отредактируйте .env файл, добавив ваш BOT_TOKEN
```

3. **Запустите бота**
```bash
# С помощью Docker Compose (рекомендуется)
docker-compose up -d

# Или с помощью Docker
docker build -t mafia-bot .
docker run -d --name mafia-bot -v $(pwd)/.env:/app/.env:ro -v $(pwd)/data:/app/data mafia-bot
```

4. **Проверьте логи**
```bash
docker-compose logs -f
```

## ⚙️ Настройка

### Переменные окружения (.env)
```env
BOT_TOKEN=your_telegram_bot_token_here
ADMIN_ID=your_telegram_id_here
```

### Команды бота
- `/start` - Начало работы
- `/help` - Справка по командам
- `/rules` - Правила игры
- `/new_game` - Создать новую игру
- `/join <id>` - Присоединиться к игре
- `/start_game` - Начать игру
- `/role` - Узнать свою роль

## 🏗️ Разработка

### Локальная разработка
```bash
# Создайте виртуальное окружение
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate     # Windows

# Установите зависимости
pip install -r requirements.txt

# Запустите бота
python bot.py
```

### Сборка образа
```bash
docker build -t mafia-bot .
```

### Тестирование
```bash
# Запуск тестов (если есть)
python -m pytest tests/
```

## 📁 Структура проекта
```
mafia_bot/
├── bot.py                 # Главный файл бота
├── config.py             # Конфигурация
├── database/             # Работа с базой данных
├── game/                 # Игровая логика
├── handlers/             # Обработчики команд
├── utils/                # Вспомогательные функции
├── data/                 # Данные (база данных)
├── Dockerfile           # Конфигурация Docker
└── docker-compose.yml   # Docker Compose
```

## 🔧 Администрирование

### Обновление бота
```bash
docker-compose pull
docker-compose up -d
```

### Просмотр логов
```bash
docker-compose logs -f
```

### Резервное копирование
```bash
# База данных сохраняется в папке data/
cp data/mafia.db backup_$(date +%Y%m%d).db
```

## 🎯 Особенности
- ✅ Полная реализация классической Мафии
- ✅ Поддержка всех ролей (Мафия, Дон, Шериф, Доктор, Путана)
- ✅ Настройка игры через инлайн-кнопки
- ✅ Восстановление игр после перезапуска
- ✅ Docker контейнеризация
- ✅ Безопасная работа с БД

## 📞 Поддержка
Если у вас возникли проблемы:
1. Проверьте логи: `docker-compose logs`
2. Убедитесь, что BOT_TOKEN корректен
3. Проверьте права доступа к папке data/

## 📄 Лицензия
MIT License
```

---

**Файл 33: Обновленный `bot.py` (добавляем обработку сигналов для graceful shutdown)**
**Расположение:** корень проекта (`mafia_bot/bot.py`)
**Содержимое:**
```python
import logging
import signal
import asyncio
import json
from telegram.ext import Application
from config import BOT_TOKEN
from database.db import init_db, get_active_games, get_players_in_game
from handlers.common_handlers import setup_common_handlers
from handlers.game_handlers import setup_game_handlers, active_games
from handlers.gameplay_handlers import setup_gameplay_handlers
from handlers.settings_handlers import setup_settings_handlers

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Глобальная переменная для Application
application = None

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

def signal_handler(signum, frame):
    """Обработчик сигналов для graceful shutdown"""
    logger.info(f"Получен сигнал {signum}. Завершаем работу...")
    if application:
        logger.info("Останавливаем бота...")
        # Останавливаем бота асинхронно
        asyncio.create_task(application.stop())

async def main():
    """Основная функция запуска бота"""
    global application

    # Настройка обработчиков сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        # Создание приложения
        application = Application.builder().token(BOT_TOKEN).build()

        # Настройка обработчиков
        setup_common_handlers(application)
        setup_game_handlers(application)
        setup_gameplay_handlers(application)
        setup_settings_handlers(application)

        # Запуск бота
        logger.info("Бот запускается...")
        await application.run_polling()

    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        logger.info("Бот завершил работу")

if __name__ == '__main__':
    # Инициализация БД и восстановление игр перед запуском
    asyncio.run(setup_database())
    asyncio.run(restore_active_games())
    asyncio.run(main())
```

---

Теперь у вас есть полная Docker-конфигурация для проекта:

## 🐳 Docker файлы:

1. **`Dockerfile`** - конфигурация контейнера
2. **`docker-compose.yml`** - оркестрация сервисов
3. **`.dockerignore`** - исключения для сборки
4. **`start.sh`** - скрипт запуска
5. **`README.md`** - документация

## 🚀 Команды для запуска:

```bash
# Сборка и запуск
docker-compose up -d

# Просмотр логов
docker-compose logs -f

# Остановка
docker-compose down

# Пересборка
docker-compose up -d --build
```

## 🔧 Особенности Docker-конфигурации:

- **Безопасность**: Используется non-root пользователь
- **Надежность**: Automatic restart политика
- **Персистентность**: Volume для данных БД
- **Логирование**: Настроен JSON логгинг
- **Graceful shutdown**: Обработка сигналов остановки

Бот готов к развертыванию в продакшн! 🎯
