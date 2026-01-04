# 🎮 Telegram Game Bot - Инструкция по установке

## 📱 Установка в Termux (Android)

### 1. Установка Termux
Скачайте Termux из F-Droid (НЕ из Google Play - там устаревшая версия):
https://f-droid.org/packages/com.termux/

### 2. Настройка Termux
```bash
# Обновление пакетов
pkg update && pkg upgrade -y

# Установка Python и зависимостей
pkg install python python-pip git -y

# Установка MongoDB (локальная база данных)
pkg install mongodb -y

# Запуск MongoDB
mongod --dbpath $HOME/mongodb &
```

### 3. Клонирование проекта
```bash
# Создайте папку для бота
mkdir ~/gamebot && cd ~/gamebot

# Скопируйте файлы проекта (или скачайте с GitHub)
```

### 4. Установка Python зависимостей
Создайте файл `requirements.txt`:
```
python-telegram-bot==21.0
python-dotenv
motor
pymongo
```

```bash
pip install -r requirements.txt
```

### 5. Создайте файл .env
```bash
nano .env
```

Добавьте:
```
TELEGRAM_BOT_TOKEN=ваш_токен_от_botfather
MONGO_URL=mongodb://localhost:27017
DB_NAME=gamebot
```

### 6. Создайте bot.py (упрощенная версия без FastAPI)
Для Termux лучше использовать чистый бот без веб-сервера:

```python
# bot.py - упрощенная версия для Termux
import asyncio
from telegram.ext import Application
# ... (код бота)

if __name__ == "__main__":
    app = Application.builder().token(TOKEN).build()
    # добавьте handlers
    app.run_polling()
```

### 7. Запуск бота
```bash
# Убедитесь что MongoDB запущен
mongod --dbpath $HOME/mongodb &

# Запустите бота
python bot.py
```

### 8. Запуск в фоне (чтобы бот работал после закрытия Termux)
```bash
# Установите tmux
pkg install tmux

# Создайте сессию
tmux new -s gamebot

# Запустите бота внутри tmux
python bot.py

# Отсоедините сессию: Ctrl+B, затем D
# Вернуться к сессии: tmux attach -t gamebot
```

---

## 🖥️ Установка на VPS/сервере (рекомендуется)

### 1. Требования
- Ubuntu 20.04+
- Python 3.9+
- MongoDB 4.4+

### 2. Установка
```bash
# Обновление системы
sudo apt update && sudo apt upgrade -y

# Установка Python
sudo apt install python3 python3-pip -y

# Установка MongoDB
sudo apt install mongodb -y
sudo systemctl start mongodb
sudo systemctl enable mongodb

# Клонирование проекта
git clone <your-repo> gamebot
cd gamebot

# Установка зависимостей
pip3 install -r requirements.txt

# Настройка .env
cp .env.example .env
nano .env  # добавьте токен
```

### 3. Запуск как сервис (systemd)
```bash
# Создайте файл сервиса
sudo nano /etc/systemd/system/gamebot.service
```

```ini
[Unit]
Description=Telegram Game Bot
After=network.target mongodb.service

[Service]
Type=simple
User=your_username
WorkingDirectory=/home/your_username/gamebot
ExecStart=/usr/bin/python3 bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Активация сервиса
sudo systemctl daemon-reload
sudo systemctl enable gamebot
sudo systemctl start gamebot

# Проверка статуса
sudo systemctl status gamebot

# Просмотр логов
journalctl -u gamebot -f
```

---

## 🎮 Доступные игры (13 штук)

| Игра | Команда | Описание | Очки |
|------|---------|----------|------|
| 🎯 Викторина | /quiz | Отвечай на вопросы | +10 |
| 🔢 Угадай число | /guess | 3 попытки угадать 1-10 | до +30 |
| ⚔️ RPG | /rpg | Текстовое приключение | до +25 |
| 🃏 Блэкджек | /blackjack | Карточная игра 21 | +20 |
| ❌⭕ Крестики-нолики | /tictactoe | Классика против бота | +15 |
| 🎰 Слоты | /slots | Крути барабаны | до +100 |
| 🎲 Кости | /dice | Угадай больше/меньше 7 | +15 |
| 🧩 Загадки | /riddle | Отгадывай загадки | до +20 |
| 📝 Виселица | /hangman | Угадай слово по буквам | +25 |
| 🪨 Камень-ножницы | /rps | Классическая игра | +10 |
| 🧮 Математика | /math | Реши пример | +15 |
| 🎬 Угадай фильм | /movie | По эмодзи угадай фильм | +20 |
| ✅❌ Правда/Ложь | /truefalse | Проверь знания | +10 |
| 🎱 Магический шар | /magicball | Задай вопрос | - |

---

## 🚀 Идеи для расширения

### Бесплатные улучшения:
1. **Ежедневные задания** - бонус за активность
2. **Ачивки** - награды за достижения
3. **Турниры** - соревнования между игроками
4. **Реферальная система** - приглашай друзей
5. **Уровни** - прогрессия игрока
6. **Магазин** - трата очков на бонусы

### С AI (платные API):
1. **AI Чат** - общение с GPT
2. **AI Генерация изображений** - картинки по описанию
3. **AI Сторителлер** - уникальные RPG истории
4. **AI Гадалка** - персонализированные предсказания

### Для AI нужен API ключ:
- OpenAI: https://platform.openai.com/api-keys
- Google AI: https://makersuite.google.com/app/apikey

---

## 📞 Поддержка

Если есть вопросы - пиши в Issues на GitHub!
