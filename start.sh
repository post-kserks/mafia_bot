#!/bin/bash

# Скрипт запуска бота Мафии

set -e

echo "🎮 Запуск бота Мафии..."

# Проверяем наличие .env файла
if [ ! -f .env ]; then
    echo "❌ Файл .env не найден!"
    echo "⚠️  Создайте .env файл на основе .env.example"
    echo "📋 Пример содержимого .env:"
    echo "BOT_TOKEN=your_telegram_bot_token_here"
    echo "ADMIN_ID=123456789"
    exit 1
fi

# Проверяем наличие BOT_TOKEN в .env
if ! grep -q "BOT_TOKEN" .env; then
    echo "❌ BOT_TOKEN не найден в .env файле!"
    echo "📋 Добавьте в .env: BOT_TOKEN=your_telegram_bot_token_here"
    exit 1
fi

# Проверяем ADMIN_ID (если указан)
if grep -q "ADMIN_ID" .env; then
    ADMIN_ID=$(grep "ADMIN_ID" .env | cut -d '=' -f2)
    if ! [[ $ADMIN_ID =~ ^[0-9]+$ ]]; then
        echo "⚠️  Внимание: ADMIN_ID '$ADMIN_ID' не является числом."
        echo "ℹ️  ADMIN_ID должен быть числовым ID пользователя Telegram"
    fi
fi

# Создаем директорию для данных если не существует
mkdir -p data

echo "✅ Все проверки пройдены"
echo "🚀 Запускаем бота..."

# Запускаем бота
exec python bot.py
