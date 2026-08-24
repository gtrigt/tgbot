# USCHOOL Bots — Telegram + MAX

Два бота в одном репозитории: Telegram (polling) и MAX (webhook).

## Структура

```
bot.py              # Telegram (как раньше: python bot.py)
max/bot.py          # MAX (python -m max.bot)
core/               # Общие тексты и константы
materials/          # Медиафайлы для обоих ботов
```

## 1. Установка на VPS

```bash
cd /opt
git clone <your-repo-url> uschool-bot
cd uschool-bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example bot.env
nano bot.env   # заполните токены
```

## 2. Переменные окружения (bot.env)

**Telegram** (уже работает):
- `BOT_TOKEN` — токен от @BotFather
- `ADMIN_ID` — ваш Telegram ID
- `CHANNEL_ENGLISH` — `@uschool_english`

**MAX** (новое):
- `MAX_BOT_TOKEN` — токен из dev.max.ru
- `MAX_CHANNEL_ID` — числовой ID канала в MAX
- `MAX_CHANNEL_LINK` — ссылка на канал для кнопки «Подписаться»
- `MAX_ADMIN_ID` — ваш ID в MAX (или оставьте пустым — возьмётся ADMIN_ID)
- `WEBHOOK_URL` — `https://ваш-домен.ru/webhook`
- `WEBHOOK_SECRET` — случайная строка для проверки запросов

## 3. MAX: подготовка канала

1. Добавьте бота **администратором** в канал USCHOOL в MAX
2. Узнайте `MAX_CHANNEL_ID` (через API или события бота)
3. Укажите ссылку на канал в `MAX_CHANNEL_LINK`

## 4. SSL и nginx для webhook

```bash
sudo apt install nginx certbot python3-certbot-nginx
sudo certbot --nginx -d bot.your-domain.ru
sudo cp deploy/nginx-max-webhook.conf /etc/nginx/sites-available/uschool-max
sudo ln -s /etc/nginx/sites-available/uschool-max /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

## 5. Systemd — оба бота параллельно

```bash
sudo cp deploy/uschool-telegram.service /etc/systemd/system/
sudo cp deploy/uschool-max.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable uschool-telegram uschool-max
sudo systemctl start uschool-telegram uschool-max
sudo systemctl status uschool-telegram uschool-max
```

## 6. Локальный запуск

```bash
# Telegram (как раньше)
python bot.py

# MAX (нужны MAX_BOT_TOKEN, MAX_CHANNEL_ID, WEBHOOK_URL)
python -m max.bot
```

## 7. Проверка

- Telegram: `/start` → подписка → меню
- MAX: открыть бота в приложении → старт → подписка → меню
- Запись на консультацию и «Задать вопрос» → уведомление админу

## Важно

- Telegram-бот **не изменил** способ запуска: `python bot.py`
- MAX требует **HTTPS webhook** — polling только для тестов
- Тексты правятся в `core/texts.py` — обновляются оба бота
