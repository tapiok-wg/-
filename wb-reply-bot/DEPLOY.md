# Запуск на сервере

Инструкция для чистого VPS на Ubuntu 24.04. Бот работает в Docker, сам перезапускается
после сбоев и перезагрузки сервера, а база хранится в отдельном томе и переживает
обновления. Открывать порты наружу не нужно: бот сам ходит в Telegram (long polling).

## 1. Сервер

Хватит самого дешёвого VPS: 1 vCPU, 1 ГБ RAM, 10 ГБ диска, Ubuntu 24.04.

**Важно, где стоит сервер.** Ему нужен доступ к двум сервисам:

- `api.anthropic.com`: Claude API работает не во всех странах. С сервера в России
  запросы будут отклоняться. Подходит сервер в стране из
  [списка поддерживаемых](https://www.anthropic.com/supported-countries), например в Европе.
- `feedbacks-api.wildberries.ru`: API WB. Работает ли он с зарубежных IP, я проверить
  не смог, поэтому проверьте это в шаге 5 до запуска бота.

Если какой-то из сервисов не открывается, смените страну сервера. Большинство хостеров
позволяют пересоздать VPS в другой локации за пару минут.

## 2. Подготовка сервера

Подключитесь по SSH (IP и пароль хостер присылает на почту):

```bash
ssh root@IP_СЕРВЕРА
```

Обновите систему и поставьте Docker официальным скриптом:

```bash
apt update && apt upgrade -y
```

```bash
curl -fsSL https://get.docker.com | sh
```

Закройте все входящие порты, кроме SSH:

```bash
ufw allow OpenSSH && ufw --force enable
```

## 3. Код

Код лежит в ветке `claude/pensive-curie-xfnqoo` репозитория `tapiok-wg/-`.

**Если репозиторий публичный:**

```bash
git clone -b claude/pensive-curie-xfnqoo https://github.com/tapiok-wg/-.git ~/app
```

**Если приватный**, дайте серверу ключ только на чтение. Создайте ключ на сервере:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
```

```bash
cat ~/.ssh/id_ed25519.pub
```

Скопируйте выведенную строку в GitHub: репозиторий → Settings → Deploy keys → Add deploy key
(галочку «Allow write access» не ставьте). Потом:

```bash
git clone -b claude/pensive-curie-xfnqoo git@github.com:tapiok-wg/-.git ~/app
```

## 4. Настройки

```bash
cd ~/app/wb-reply-bot && cp .env.example .env && chmod 600 .env
```

Сгенерируйте ключ шифрования:

```bash
docker run --rm python:3.13-slim python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Откройте `.env` и заполните:

```bash
nano .env
```

| Переменная | Что вписать |
|---|---|
| `TELEGRAM_BOT_TOKEN` | токен от @BotFather |
| `ANTHROPIC_API_KEY` | ключ с console.anthropic.com |
| `ENCRYPTION_KEY` | строка из команды выше |
| `ADMIN_IDS` | ваш Telegram id (узнать у @userinfobot) |
| `SUPPORT_CONTACT` | куда писать по оплате, например `@your_support` |

Сохранить в nano: `Ctrl+O`, `Enter`, выйти: `Ctrl+X`.

**Сохраните `ENCRYPTION_KEY` в менеджере паролей.** Если он потеряется, токены WB
в базе не расшифровать, и всем клиентам придётся подключаться заново.

## 5. Проверка связи (до запуска)

```bash
for h in api.telegram.org api.anthropic.com feedbacks-api.wildberries.ru; do printf '%s: ' $h; curl -s -o /dev/null -w '%{http_code}\n' --max-time 10 https://$h/ || echo "нет связи"; done
```

Любой трёхзначный код (200, 401, 404 и т. п.) значит, что сервис доступен.
Если `000` или «нет связи», сервис с этого сервера недоступен (см. шаг 1).

Проверка ключа Claude (должен вернуться JSON со списком моделей, а не ошибка):

```bash
curl -s https://api.anthropic.com/v1/models -H "x-api-key: $(grep ^ANTHROPIC_API_KEY .env | cut -d= -f2)" -H "anthropic-version: 2023-06-01" | head -c 300; echo
```

## 6. Запуск

```bash
docker compose up -d --build
```

Посмотреть логи (выход: `Ctrl+C`, бот продолжит работать):

```bash
docker compose logs -f
```

В норме в логах есть `Start polling` и `Run polling for bot @имя_бота`. Откройте бота
в Telegram и нажмите /start.

Список команд в меню Telegram: @BotFather → /setcommands → ваш бот → отправьте:

```
start - Начало и помощь
check - Проверить новые отзывы
status - Настройки и подписка
subscribe - Оформить подписку
mode - Режим: manual или auto
tone - Тон ответов магазина
signature - Подпись в ответах
paysupport - Вопросы по оплате
terms - Условия
```

## 7. Резервные копии

Разовая копия базы (кладётся в `backups/`, копии старше 14 дней удаляются):

```bash
./deploy/backup.sh
```

Каждый день в 03:00 автоматически:

```bash
(crontab -l 2>/dev/null; echo "0 3 * * * cd $HOME/app/wb-reply-bot && ./deploy/backup.sh >> backups/backup.log 2>&1") | crontab -
```

Копии на том же сервере не спасут, если сервер умрёт. Раз в неделю скачивайте их
к себе (команду запускайте на своём компьютере):

```bash
scp -r root@IP_СЕРВЕРА:app/wb-reply-bot/backups ./wb-backups
```

Восстановить базу из копии:

```bash
./deploy/restore.sh backups/bot-ГГГГ-ММ-ДД_ЧЧММ.db
```

## 8. Обновление

Когда в репозитории появится новая версия:

```bash
cd ~/app/wb-reply-bot && ./deploy/backup.sh && git pull && docker compose up -d --build
```

База и настройки при обновлении сохраняются.

## Если что-то не так

| Симптом | Что делать |
|---|---|
| `docker compose ps` показывает `Restarting` | `docker compose logs --tail 50` и смотреть последнюю ошибку |
| `Не заданы переменные окружения` | не заполнен `.env`, см. шаг 4 |
| `Unauthorized` от Telegram | неверный `TELEGRAM_BOT_TOKEN` |
| `Неверный ANTHROPIC_API_KEY` в черновиках | проверьте ключ и баланс на console.anthropic.com |
| `Cannot connect to host api.telegram.org` | у сервера нет доступа к Telegram, см. шаг 5 |
| Ошибки 403 от Claude при верном ключе | сервер в неподдерживаемой стране, см. шаг 1 |
| Ошибки WB API при верном токене | проверьте доступ к WB с сервера (шаг 5) и категорию токена |

Остановить бота: `docker compose stop`. Запустить снова: `docker compose start`.
