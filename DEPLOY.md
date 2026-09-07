# USCHOOL Bots — Telegram + MAX

Два бота в одном репозитории. Оба работают на одном VPS, домен не нужен.

```
bot.py              # Telegram: python bot.py
max/bot.py          # MAX:      python -m max.bot
core/               # Общие тексты и константы
materials/          # Медиафайлы для обоих ботов
deploy/             # systemd-сервисы
```

## Установка на чистый сервер

Всё выполняется от `root` по SSH. Проверено на Ubuntu / Debian.

### 1. Системные пакеты

```bash
apt update
apt install -y git python3 python3-venv python3-pip
```

### 2. Код

```bash
git clone https://github.com/gtrigt/tgbot.git /opt/uschool-bot
cd /opt/uschool-bot
```

### 3. Виртуальное окружение

```bash
python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt
```

### 4. Секреты

Файл `bot.env` в git не хранится — его нужно принести отдельно.

С локального компьютера (выполнять **на своей машине**, не на сервере):

```bash
scp bot.env root@IP_СЕРВЕРА:/opt/uschool-bot/bot.env
```

Либо создать на сервере: `nano /opt/uschool-bot/bot.env`, взяв за образец `.env.example`.

Затем закрыть доступ:

```bash
chmod 600 /opt/uschool-bot/bot.env
```

Обязательные переменные:

| Переменная | Назначение |
| --- | --- |
| `BOT_TOKEN` | токен Telegram-бота |
| `ADMIN_ID` | ваш Telegram ID для уведомлений |
| `MAX_BOT_TOKEN` | токен бота MAX из dev.max.ru |
| `MAX_ADMIN_ID` | ваш ID в MAX |
| `MAX_CHANNEL_ID` | числовой ID канала в MAX |
| `MAX_CHANNEL_LINK` | ссылка на канал для кнопки подписки |
| `MAX_USE_POLLING` | `true` — работа без домена |

### 5. Проверка конфигурации

```bash
cd /opt/uschool-bot
venv/bin/python -c "
from config import BOT_TOKEN, ADMIN_ID, MAX_BOT_TOKEN, MAX_CHANNEL_ID, MAX_ADMIN_ID, MAX_USE_POLLING
print('telegram token:', bool(BOT_TOKEN), '| admin:', ADMIN_ID)
print('max token:', bool(MAX_BOT_TOKEN), '| channel:', MAX_CHANNEL_ID, '| admin:', MAX_ADMIN_ID)
print('polling:', MAX_USE_POLLING)
"
```

Все значения должны быть заполнены, `polling` — `True`.

### 6. Автозапуск

```bash
cd /opt/uschool-bot
cp deploy/uschool-telegram.service /etc/systemd/system/
cp deploy/uschool-max.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now uschool-telegram uschool-max
systemctl status uschool-telegram uschool-max --no-pager
```

Оба сервиса должны быть `active (running)`.

### 7. Проверка работы

- Telegram: `/start` → подписка → меню
- MAX: открыть бота → «Начать» → подписка → меню
- «Запись на консультацию» → уведомление приходит админу

## Обслуживание

```bash
# логи
journalctl -u uschool-telegram -n 50 --no-pager
journalctl -u uschool-max -n 50 -f

# обновление кода
cd /opt/uschool-bot && git pull
venv/bin/pip install -r requirements.txt
systemctl restart uschool-telegram uschool-max
```

## Важное

- Путь `/opt/uschool-bot` зашит в сервис-файлы. При другом пути поправьте `WorkingDirectory` и `ExecStart`.
- Бот MAX должен быть **администратором канала**, иначе проверка подписки не работает.
- Кнопка «Начать» в MAX приходит один раз на пользователя. Для повторной проверки удалите чат с ботом.
- Тексты правятся в `core/texts.py` — меняются сразу в обоих ботах.
- Webhook для MAX не нужен. Он описан в `deploy/nginx-max-webhook.conf`, если позже понадобится домен.
