#!/usr/bin/env bash
# Резервная копия базы бота. Запускать из папки wb-reply-bot:
#   ./deploy/backup.sh
# Копии кладутся в ./backups, старше 14 дней удаляются.
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p backups
stamp=$(date +%F_%H%M)

# Безопасная копия работающей SQLite-базы через backup API.
docker compose exec -T bot python -c "
import sqlite3
src = sqlite3.connect('/app/data/bot.db')
dst = sqlite3.connect('/app/data/backup.db')
src.backup(dst)
dst.close(); src.close()
"
docker compose cp bot:/app/data/backup.db "backups/bot-$stamp.db"
docker compose exec -T bot rm -f /app/data/backup.db

find backups -name 'bot-*.db' -mtime +14 -delete
echo "OK: backups/bot-$stamp.db"
