#!/usr/bin/env bash
# Восстановить базу из бэкапа. Запускать из папки wb-reply-bot:
#   ./deploy/restore.sh backups/bot-2025-01-31_0300.db
# Бот на время восстановления останавливается.
set -euo pipefail
cd "$(dirname "$0")/.."

file=${1:?Укажите файл бэкапа, например backups/bot-2025-01-31_0300.db}
[ -f "$file" ] || { echo "Нет файла $file"; exit 1; }

docker compose stop bot
# Копируем от имени пользователя бота, чтобы у файла были правильные права.
docker compose run --rm --no-deps -v "$(realpath "$file")":/restore.db:ro bot \
  cp /restore.db /app/data/bot.db
docker compose start bot
echo "OK: база восстановлена из $file"
