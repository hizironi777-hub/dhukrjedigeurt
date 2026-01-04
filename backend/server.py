from fastapi import FastAPI, APIRouter, HTTPException, BackgroundTasks
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
import random
import asyncio
from contextlib import asynccontextmanager

# Telegram imports
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Bot
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Telegram Bot Token
TELEGRAM_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '')

# Global bot application
bot_app: Optional[Application] = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ==================== MODELS ====================

class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    telegram_id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    total_score: int = 0
    games_played: int = 0
    wins: int = 0
    games_tutorial_shown: List[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_active: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class GameSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    game_type: str
    player1_id: int
    player2_id: Optional[int] = None
    status: str = "active"
    score: int = 0
    winner_id: Optional[int] = None
    game_data: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

# ==================== GAME DATA ====================

QUIZ_QUESTIONS = [
    {"question": "Столица Франции?", "options": ["Лондон", "Париж", "Берлин", "Мадрид"], "correct": 1},
    {"question": "2 + 2 = ?", "options": ["3", "4", "5", "6"], "correct": 1},
    {"question": "Какой океан самый большой?", "options": ["Атлантический", "Индийский", "Тихий", "Северный Ледовитый"], "correct": 2},
    {"question": "Сколько планет в Солнечной системе?", "options": ["7", "8", "9", "10"], "correct": 1},
    {"question": "Кто написал 'Войну и мир'?", "options": ["Достоевский", "Толстой", "Чехов", "Пушкин"], "correct": 1},
    {"question": "Год основания Москвы?", "options": ["1047", "1147", "1247", "1347"], "correct": 1},
    {"question": "Химический символ золота?", "options": ["Ag", "Au", "Fe", "Cu"], "correct": 1},
    {"question": "Сколько секунд в часе?", "options": ["3000", "3600", "4200", "6000"], "correct": 1},
    {"question": "Какая планета ближе всего к Солнцу?", "options": ["Венера", "Марс", "Меркурий", "Земля"], "correct": 2},
    {"question": "Сколько цветов в радуге?", "options": ["5", "6", "7", "8"], "correct": 2},
    {"question": "Кто изобрёл лампочку?", "options": ["Тесла", "Эдисон", "Ньютон", "Эйнштейн"], "correct": 1},
    {"question": "Столица Японии?", "options": ["Пекин", "Сеул", "Токио", "Бангкок"], "correct": 2},
    {"question": "Самое большое животное на Земле?", "options": ["Слон", "Синий кит", "Жираф", "Акула"], "correct": 1},
    {"question": "В каком году началась Вторая мировая война?", "options": ["1937", "1939", "1941", "1945"], "correct": 1},
    {"question": "Сколько материков на Земле?", "options": ["5", "6", "7", "8"], "correct": 2},
]

RPG_SCENARIOS = [
    {
        "scene": "🏰 Вы стоите у входа в тёмную пещеру. Слышны странные звуки изнутри.",
        "choices": [
            {"text": "⚔️ Войти с мечом наготове", "result": "win", "points": 10},
            {"text": "🔥 Зажечь факел и осторожно войти", "result": "win", "points": 15},
            {"text": "🏃 Убежать", "result": "lose", "points": 0}
        ]
    },
    {
        "scene": "🐉 Перед вами огромный дракон! Он ещё не заметил вас.",
        "choices": [
            {"text": "⚔️ Атаковать!", "result": "lose", "points": 0},
            {"text": "🤫 Прокрасться мимо", "result": "win", "points": 20},
            {"text": "💬 Попытаться договориться", "result": "win", "points": 25}
        ]
    },
    {
        "scene": "💎 Вы нашли сундук с сокровищами, но он под замком.",
        "choices": [
            {"text": "🔨 Сломать замок", "result": "win", "points": 10},
            {"text": "🗝️ Поискать ключ", "result": "win", "points": 20},
            {"text": "❌ Оставить сундук", "result": "lose", "points": 0}
        ]
    },
    {
        "scene": "🌊 Вы на берегу бурной реки. Нужно переправиться.",
        "choices": [
            {"text": "🏊 Переплыть", "result": "lose", "points": 0},
            {"text": "🌉 Найти мост", "result": "win", "points": 15},
            {"text": "🪵 Построить плот", "result": "win", "points": 20}
        ]
    },
    {
        "scene": "👻 В заброшенном замке вы слышите шёпот призрака.",
        "choices": [
            {"text": "👂 Выслушать призрака", "result": "win", "points": 25},
            {"text": "🏃 Бежать прочь", "result": "lose", "points": 0},
            {"text": "💡 Зажечь свечу", "result": "win", "points": 15}
        ]
    }
]

RIDDLES = [
    {"question": "Что можно увидеть с закрытыми глазами?", "answer": "сон", "hints": ["Это происходит ночью", "Все люди это делают"]},
    {"question": "Без рук, без ног, а рисовать умеет?", "answer": "мороз", "hints": ["Бывает зимой", "Рисует на окнах"]},
    {"question": "Сто одёжек и все без застёжек?", "answer": "капуста", "hints": ["Это овощ", "Зелёного цвета"]},
    {"question": "Висит груша, нельзя скушать?", "answer": "лампочка", "hints": ["Даёт свет", "Есть в каждом доме"]},
    {"question": "Зимой и летом одним цветом?", "answer": "ёлка", "hints": ["Растёт в лесу", "Наряжают на Новый год"]},
    {"question": "Не лает, не кусает, а в дом не пускает?", "answer": "замок", "hints": ["Из металла", "Открывается ключом"]},
    {"question": "Два кольца, два конца, посередине гвоздик?", "answer": "ножницы", "hints": ["Режут бумагу", "Есть у портного"]},
    {"question": "Течёт, течёт — не вытечет, бежит, бежит — не выбежит?", "answer": "река", "hints": ["Много воды", "Впадает в море"]},
]

HANGMAN_WORDS = [
    {"word": "программист", "category": "Профессия"},
    {"word": "телефон", "category": "Техника"},
    {"word": "шоколад", "category": "Еда"},
    {"word": "крокодил", "category": "Животное"},
    {"word": "велосипед", "category": "Транспорт"},
    {"word": "библиотека", "category": "Место"},
    {"word": "подсолнух", "category": "Растение"},
    {"word": "компьютер", "category": "Техника"},
    {"word": "бабочка", "category": "Насекомое"},
    {"word": "футболист", "category": "Профессия"},
]

EMOJI_MOVIES = [
    {"emoji": "🦁👑", "answer": "король лев", "hint": "Мультфильм Disney"},
    {"emoji": "🧊❄️👸", "answer": "холодное сердце", "hint": "Эльза и Анна"},
    {"emoji": "🕷️🦸‍♂️", "answer": "человек паук", "hint": "Супергерой Marvel"},
    {"emoji": "🧙‍♂️💍", "answer": "властелин колец", "hint": "Фродо и Кольцо"},
    {"emoji": "🦈", "answer": "челюсти", "hint": "Фильм ужасов про акулу"},
    {"emoji": "👻🔫", "answer": "охотники за привидениями", "hint": "Who you gonna call?"},
    {"emoji": "🚢💔", "answer": "титаник", "hint": "Ди Каприо и Уинслет"},
    {"emoji": "🦇🃏", "answer": "тёмный рыцарь", "hint": "Бэтмен против Джокера"},
    {"emoji": "🏠👦🎄", "answer": "один дома", "hint": "Кевин и грабители"},
    {"emoji": "🐀👨‍🍳", "answer": "рататуй", "hint": "Крыса-повар"},
]

MATH_PROBLEMS = [
    {"question": "15 × 7 = ?", "answer": 105},
    {"question": "144 ÷ 12 = ?", "answer": 12},
    {"question": "23 + 89 = ?", "answer": 112},
    {"question": "256 - 178 = ?", "answer": 78},
    {"question": "13 × 13 = ?", "answer": 169},
    {"question": "√144 = ?", "answer": 12},
    {"question": "45 + 67 - 23 = ?", "answer": 89},
    {"question": "8 × 9 + 15 = ?", "answer": 87},
    {"question": "100 ÷ 4 × 3 = ?", "answer": 75},
    {"question": "17² - 200 = ?", "answer": 89},
]

TRUE_FALSE = [
    {"statement": "Великая Китайская стена видна из космоса", "answer": False, "explanation": "Это миф! Стена слишком узкая."},
    {"statement": "Молния может ударить дважды в одно место", "answer": True, "explanation": "Это правда! Высокие объекты часто получают несколько ударов."},
    {"statement": "Золотая рыбка помнит только 3 секунды", "answer": False, "explanation": "Миф! Рыбки помнят месяцами."},
    {"statement": "Человек использует только 10% мозга", "answer": False, "explanation": "Миф! Мы используем весь мозг."},
    {"statement": "Собаки видят только чёрно-белое", "answer": False, "explanation": "Миф! Собаки видят синий и жёлтый."},
    {"statement": "Эверест — самая высокая гора", "answer": True, "explanation": "Правда! 8848 метров."},
    {"statement": "Бананы растут на деревьях", "answer": False, "explanation": "Миф! Банан — это трава."},
    {"statement": "Луна светит своим светом", "answer": False, "explanation": "Миф! Луна отражает свет Солнца."},
]

SLOT_SYMBOLS = ["🍒", "🍋", "🍊", "🍇", "💎", "7️⃣", "🔔", "⭐"]
MAGIC_BALL_ANSWERS = [
    "✨ Определённо да!",
    "🌟 Скорее всего да",
    "🔮 Знаки указывают на да",
    "💫 Возможно...",
    "🌙 Спроси позже",
    "☁️ Сейчас не ясно",
    "⚡ Не рассчитывай на это",
    "🌑 Мой ответ — нет",
    "💨 Очень сомнительно",
    "🎱 Без комментариев"
]

# ==================== TUTORIALS ====================

GAME_TUTORIALS = {
    "quiz": """
🎯 *Как играть в Викторину:*

1️⃣ Я задаю вопрос с 4 вариантами ответа
2️⃣ Выбери правильный вариант
3️⃣ За правильный ответ: *+10 очков*

💡 Совет: Не торопись, подумай хорошенько!
""",
    "guess": """
🔢 *Как играть в "Угадай число":*

1️⃣ Я загадываю число от 1 до 10
2️⃣ У тебя *3 попытки* угадать
3️⃣ После каждой попытки я подскажу: больше или меньше
4️⃣ Чем быстрее угадаешь, тем больше очков!

🏆 Награды:
• 1-я попытка: *30 очков*
• 2-я попытка: *20 очков*  
• 3-я попытка: *10 очков*
""",
    "rpg": """
⚔️ *Как играть в RPG Приключение:*

1️⃣ Ты попадаешь в случайную ситуацию
2️⃣ Выбираешь одно из трёх действий
3️⃣ Разные выборы дают разные награды!

💡 Совет: Думай стратегически — агрессия не всегда лучший выбор!

🏆 Очки: от *10 до 25* за успешный выбор
""",
    "blackjack": """
🃏 *Как играть в Блэкджек (21):*

🎯 Цель: Набрать 21 очко или больше чем дилер (но не больше 21!)

📋 Правила:
• Карты 2-10 = номинал
• J, Q, K = 10 очков
• Туз = 11 (или 1, если перебор)

🎮 Действия:
• 🎴 *Ещё карту* — взять ещё карту
• ✋ *Хватит* — остановиться

🏆 Победа: *+20 очков*
""",
    "tictactoe": """
❌⭕ *Как играть в Крестики-нолики:*

1️⃣ Ты играешь за ❌, бот за ⭕
2️⃣ Нажимай на пустые клетки
3️⃣ Собери 3 в ряд (по горизонтали, вертикали или диагонали)

🏆 Награды:
• Победа: *+15 очков*
• Ничья: *+5 очков*

💡 Совет: Займи центр первым ходом!
""",
    "slots": """
🎰 *Как играть в Слоты:*

1️⃣ Нажми "Крутить!"
2️⃣ Барабаны остановятся случайным образом
3️⃣ Совпадения дают очки!

🏆 Награды:
• 3 одинаковых: *+50 очков* 🎉
• 2 одинаковых: *+10 очков*
• 💎💎💎: *+100 очков* (Джекпот!)
• 7️⃣7️⃣7️⃣: *+77 очков* (Lucky 7!)
""",
    "dice": """
🎲 *Как играть в Кости:*

1️⃣ Выбери: *Больше 7* или *Меньше 7*
2️⃣ Бросаются 2 кубика
3️⃣ Угадал — получаешь очки!

📊 Вероятности:
• Меньше 7: 41.7%
• Ровно 7: 16.7% (ничья)
• Больше 7: 41.7%

🏆 Победа: *+15 очков*
""",
    "riddle": """
🧩 *Как играть в Загадки:*

1️⃣ Читаешь загадку
2️⃣ Пишешь ответ текстом (одно слово)
3️⃣ Можно попросить *подсказку* (но меньше очков)

🏆 Награды:
• Без подсказок: *+20 очков*
• С 1 подсказкой: *+10 очков*
• С 2 подсказками: *+5 очков*
""",
    "hangman": """
📝 *Как играть в Виселицу:*

1️⃣ Угадывай слово по буквам
2️⃣ У тебя *6 ошибок* (как в классической игре)
3️⃣ Я показываю категорию слова

🎮 Нажимай на буквы, чтобы угадать!

🏆 Победа: *+25 очков*
""",
    "rps": """
🪨 *Как играть в Камень-Ножницы-Бумага:*

📋 Правила просты:
• 🪨 Камень бьёт ✂️ Ножницы
• ✂️ Ножницы режут 📄 Бумагу  
• 📄 Бумага накрывает 🪨 Камень

🏆 Победа: *+10 очков*
""",
    "math": """
🧮 *Как играть в Математику:*

1️⃣ Решаешь пример
2️⃣ Выбираешь правильный ответ из 4 вариантов
3️⃣ Есть таймер — думай быстро!

🏆 Правильный ответ: *+15 очков*
""",
    "emoji_movie": """
🎬 *Как играть в "Угадай фильм":*

1️⃣ Смотришь на эмодзи-подсказку
2️⃣ Угадываешь название фильма
3️⃣ Можно попросить текстовую подсказку

🏆 Награды:
• Без подсказки: *+20 очков*
• С подсказкой: *+10 очков*
""",
    "truefalse": """
✅❌ *Как играть в "Правда или Ложь":*

1️⃣ Читаешь утверждение
2️⃣ Выбираешь: Правда ✅ или Ложь ❌
3️⃣ Узнаёшь интересный факт!

🏆 Правильный ответ: *+10 очков*
""",
    "magicball": """
🎱 *Как использовать Магический Шар:*

1️⃣ Задай вопрос (да/нет)
2️⃣ Встряхни шар
3️⃣ Получи мистический ответ!

🔮 Это игра на удачу — очки не начисляются
Просто для развлечения! ✨
"""
}

# ==================== DATABASE HELPERS ====================

async def get_or_create_user(telegram_id: int, username: str = None, first_name: str = None) -> dict:
    user = await db.users.find_one({"telegram_id": telegram_id})
    if not user:
        new_user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name
        )
        await db.users.insert_one(new_user.dict())
        user = new_user.dict()
    else:
        await db.users.update_one(
            {"telegram_id": telegram_id},
            {"$set": {"last_active": datetime.now(timezone.utc).isoformat()}}
        )
    return user

async def update_user_score(telegram_id: int, points: int, won: bool = False):
    update = {
        "$inc": {"total_score": points, "games_played": 1},
        "$set": {"last_active": datetime.now(timezone.utc).isoformat()}
    }
    if won:
        update["$inc"]["wins"] = 1
    await db.users.update_one({"telegram_id": telegram_id}, update)

async def save_game_session(session: GameSession):
    await db.game_sessions.insert_one(session.dict())

async def is_game_enabled(game_type: str) -> bool:
    config = await db.game_configs.find_one({"game_type": game_type})
    if config:
        return config.get("enabled", True)
    return True

async def should_show_tutorial(telegram_id: int, game_type: str) -> bool:
    user = await db.users.find_one({"telegram_id": telegram_id})
    if user:
        shown = user.get("games_tutorial_shown", [])
        return game_type not in shown
    return True

async def mark_tutorial_shown(telegram_id: int, game_type: str):
    await db.users.update_one(
        {"telegram_id": telegram_id},
        {"$addToSet": {"games_tutorial_shown": game_type}}
    )

async def show_tutorial_if_needed(update: Update, context: ContextTypes.DEFAULT_TYPE, game_type: str) -> bool:
    """Returns True if tutorial was shown"""
    user = update.effective_user
    if await should_show_tutorial(user.id, game_type):
        tutorial = GAME_TUTORIALS.get(game_type, "")
        if tutorial:
            keyboard = [[InlineKeyboardButton("▶️ Понятно, играть!", callback_data=f"skip_tutorial_{game_type}")]]
            await update.effective_message.reply_text(
                tutorial,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
            await mark_tutorial_shown(user.id, game_type)
            return True
    return False

# ==================== TELEGRAM BOT HANDLERS ====================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    keyboard = [
        [InlineKeyboardButton("🎯 Викторина", callback_data="game_quiz"),
         InlineKeyboardButton("🔢 Угадай число", callback_data="game_guess")],
        [InlineKeyboardButton("⚔️ RPG", callback_data="game_rpg"),
         InlineKeyboardButton("🃏 Блэкджек", callback_data="game_blackjack")],
        [InlineKeyboardButton("❌⭕ Крестики-нолики", callback_data="game_tictactoe"),
         InlineKeyboardButton("🎰 Слоты", callback_data="game_slots")],
        [InlineKeyboardButton("🎲 Кости", callback_data="game_dice"),
         InlineKeyboardButton("🧩 Загадки", callback_data="game_riddle")],
        [InlineKeyboardButton("📝 Виселица", callback_data="game_hangman"),
         InlineKeyboardButton("🪨 Камень-ножницы", callback_data="game_rps")],
        [InlineKeyboardButton("🧮 Математика", callback_data="game_math"),
         InlineKeyboardButton("🎬 Угадай фильм", callback_data="game_emoji_movie")],
        [InlineKeyboardButton("✅❌ Правда/Ложь", callback_data="game_truefalse"),
         InlineKeyboardButton("🎱 Магический шар", callback_data="game_magicball")],
        [InlineKeyboardButton("🏆 Лидеры", callback_data="leaderboard"),
         InlineKeyboardButton("📊 Профиль", callback_data="profile")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_text = f"""
🎮 *Добро пожаловать, {user.first_name}!*

Я - игровой бот с *13 играми*!

*Классика:*
🎯 Викторина • 🔢 Угадай число • ⚔️ RPG
🃏 Блэкджек • ❌⭕ Крестики-нолики

*Казино:*
🎰 Слоты • 🎲 Кости

*Головоломки:*
🧩 Загадки • 📝 Виселица • 🧮 Математика
🎬 Угадай фильм • ✅❌ Правда/Ложь

*Развлечения:*
🪨 Камень-ножницы-бумага • 🎱 Магический шар

Выбери игру! 👇
"""
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
📖 *Справка по командам:*

*Основные:*
/start - Главное меню
/help - Эта справка
/profile - Мой профиль
/leaderboard - Таблица лидеров

*Игры:*
/quiz - Викторина
/guess - Угадай число
/rpg - RPG приключение
/blackjack - Блэкджек
/tictactoe - Крестики-нолики
/slots - Слоты
/dice - Кости
/riddle - Загадки
/hangman - Виселица
/rps - Камень-ножницы-бумага
/math - Математика
/movie - Угадай фильм
/truefalse - Правда или ложь
/magicball - Магический шар

💡 *При первом входе в игру ты увидишь обучение!*
"""
    await update.message.reply_text(help_text, parse_mode='Markdown')

# ==================== QUIZ GAME ====================

async def start_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("quiz"):
        await update.effective_message.reply_text("❌ Викторина временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "quiz"):
        return
    
    question = random.choice(QUIZ_QUESTIONS)
    context.user_data['quiz_answer'] = question['correct']
    context.user_data['quiz_question'] = question['question']
    
    keyboard = [[InlineKeyboardButton(opt, callback_data=f"quiz_{i}")] 
                for i, opt in enumerate(question['options'])]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.effective_message.reply_text(
        f"🎯 *Викторина*\n\n{question['question']}", 
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def handle_quiz_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    answer_idx = int(query.data.split("_")[1])
    correct = context.user_data.get('quiz_answer', -1)
    user = update.effective_user
    
    if answer_idx == correct:
        points = 10
        await update_user_score(user.id, points, won=True)
        await save_game_session(GameSession(game_type="quiz", player1_id=user.id, status="completed", score=points, winner_id=user.id))
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё вопрос", callback_data="play_quiz"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"✅ *Правильно!* +{points} очков",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    else:
        await save_game_session(GameSession(game_type="quiz", player1_id=user.id, status="completed", score=0))
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_quiz"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"❌ *Неправильно!*",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )

# ==================== GUESS NUMBER GAME ====================

async def start_guess(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("guess"):
        await update.effective_message.reply_text("❌ Игра временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "guess"):
        return
    
    secret = random.randint(1, 10)
    context.user_data['guess_number'] = secret
    context.user_data['guess_attempts'] = 3
    
    keyboard = [[InlineKeyboardButton(str(i), callback_data=f"guess_{i}") for i in range(1, 6)],
                [InlineKeyboardButton(str(i), callback_data=f"guess_{i}") for i in range(6, 11)]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.effective_message.reply_text(
        "🔢 *Угадай число от 1 до 10!*\n\nУ тебя 3 попытки",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def handle_guess_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    guess = int(query.data.split("_")[1])
    secret = context.user_data.get('guess_number', 0)
    attempts = context.user_data.get('guess_attempts', 0)
    user = update.effective_user
    
    if guess == secret:
        points = attempts * 10
        await update_user_score(user.id, points, won=True)
        await save_game_session(GameSession(game_type="guess", player1_id=user.id, status="completed", score=points, winner_id=user.id))
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_guess"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"🎉 *Угадал!* Число было {secret}\n+{points} очков!",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    else:
        attempts -= 1
        context.user_data['guess_attempts'] = attempts
        
        if attempts <= 0:
            await save_game_session(GameSession(game_type="guess", player1_id=user.id, status="completed", score=0))
            
            keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_guess"),
                        InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
            await query.edit_message_text(
                f"😔 *Попытки закончились!*\nЧисло было: {secret}",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
        else:
            hint = "📈 Больше!" if guess < secret else "📉 Меньше!"
            keyboard = [[InlineKeyboardButton(str(i), callback_data=f"guess_{i}") for i in range(1, 6)],
                        [InlineKeyboardButton(str(i), callback_data=f"guess_{i}") for i in range(6, 11)]]
            await query.edit_message_text(
                f"❌ Не угадал! {hint}\n\nОсталось попыток: {attempts}",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )

# ==================== RPG GAME ====================

async def start_rpg(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("rpg"):
        await update.effective_message.reply_text("❌ RPG временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "rpg"):
        return
    
    scenario = random.choice(RPG_SCENARIOS)
    context.user_data['rpg_scenario'] = scenario
    
    keyboard = [[InlineKeyboardButton(choice['text'], callback_data=f"rpg_{i}")] 
                for i, choice in enumerate(scenario['choices'])]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.effective_message.reply_text(
        f"⚔️ *RPG Приключение*\n\n{scenario['scene']}",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def handle_rpg_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    choice_idx = int(query.data.split("_")[1])
    scenario = context.user_data.get('rpg_scenario', {})
    choice = scenario['choices'][choice_idx]
    user = update.effective_user
    
    points = choice['points']
    won = choice['result'] == 'win'
    
    if points > 0:
        await update_user_score(user.id, points, won=won)
    await save_game_session(GameSession(game_type="rpg", player1_id=user.id, status="completed", score=points, winner_id=user.id if won else None))
    
    if won:
        result_text = f"🎉 *Отличный выбор!*\n\n+{points} очков!"
    else:
        result_text = f"😔 *Неудача...*\n\nПопробуй другую стратегию!"
    
    keyboard = [[InlineKeyboardButton("🔄 Новое приключение", callback_data="play_rpg"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await query.edit_message_text(result_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

# ==================== BLACKJACK GAME ====================

def get_card_value(card: str) -> int:
    if card in ['J', 'Q', 'K']:
        return 10
    elif card == 'A':
        return 11
    return int(card)

def calculate_hand(cards: list) -> int:
    total = sum(get_card_value(c) for c in cards)
    aces = cards.count('A')
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total

def deal_card() -> str:
    cards = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
    return random.choice(cards)

async def start_blackjack(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("blackjack"):
        await update.effective_message.reply_text("❌ Блэкджек временно недоступен")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "blackjack"):
        return
    
    player_cards = [deal_card(), deal_card()]
    dealer_cards = [deal_card(), deal_card()]
    
    context.user_data['bj_player'] = player_cards
    context.user_data['bj_dealer'] = dealer_cards
    
    player_total = calculate_hand(player_cards)
    
    keyboard = [[InlineKeyboardButton("🎴 Ещё карту", callback_data="bj_hit"),
                InlineKeyboardButton("✋ Хватит", callback_data="bj_stand")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = f"""🃏 *Блэкджек*

*Твои карты:* {' '.join(player_cards)} = {player_total}
*Дилер:* {dealer_cards[0]} ?"""
    
    await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode='Markdown')

async def handle_blackjack(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    action = query.data.split("_")[1]
    player_cards = context.user_data.get('bj_player', [])
    dealer_cards = context.user_data.get('bj_dealer', [])
    user = update.effective_user
    
    if action == "hit":
        player_cards.append(deal_card())
        context.user_data['bj_player'] = player_cards
        player_total = calculate_hand(player_cards)
        
        if player_total > 21:
            await save_game_session(GameSession(game_type="blackjack", player1_id=user.id, status="completed", score=0))
            
            keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_blackjack"),
                        InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
            await query.edit_message_text(
                f"💥 *Перебор!*\n\n*Твои карты:* {' '.join(player_cards)} = {player_total}",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
        else:
            keyboard = [[InlineKeyboardButton("🎴 Ещё карту", callback_data="bj_hit"),
                        InlineKeyboardButton("✋ Хватит", callback_data="bj_stand")]]
            await query.edit_message_text(
                f"🃏 *Блэкджек*\n\n*Твои карты:* {' '.join(player_cards)} = {player_total}\n*Дилер:* {dealer_cards[0]} ?",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
    
    elif action == "stand":
        player_total = calculate_hand(player_cards)
        dealer_total = calculate_hand(dealer_cards)
        
        while dealer_total < 17:
            dealer_cards.append(deal_card())
            dealer_total = calculate_hand(dealer_cards)
        
        if dealer_total > 21 or player_total > dealer_total:
            points = 20
            await update_user_score(user.id, points, won=True)
            result = f"🎉 *Ты выиграл!* +{points} очков"
            won = True
        elif player_total < dealer_total:
            result = "😔 *Дилер выиграл!*"
            points = 0
            won = False
        else:
            result = "🤝 *Ничья!* +5 очков"
            points = 5
            won = False
            await update_user_score(user.id, points)
        
        await save_game_session(GameSession(game_type="blackjack", player1_id=user.id, status="completed", score=points, winner_id=user.id if won else None))
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_blackjack"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"{result}\n\n*Ты:* {' '.join(player_cards)} = {player_total}\n*Дилер:* {' '.join(dealer_cards)} = {dealer_total}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )

# ==================== TIC TAC TOE ====================

def create_ttt_board() -> list:
    return [' '] * 9

def check_winner(board: list) -> Optional[str]:
    lines = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [0, 3, 6], [1, 4, 7], [2, 5, 8], [0, 4, 8], [2, 4, 6]]
    for line in lines:
        if board[line[0]] == board[line[1]] == board[line[2]] != ' ':
            return board[line[0]]
    return None

def bot_move(board: list) -> int:
    empty = [i for i, x in enumerate(board) if x == ' ']
    if empty:
        for i in empty:
            test = board.copy()
            test[i] = 'O'
            if check_winner(test) == 'O':
                return i
        for i in empty:
            test = board.copy()
            test[i] = 'X'
            if check_winner(test) == 'X':
                return i
        if 4 in empty:
            return 4
        return random.choice(empty)
    return -1

def render_board(board: list) -> str:
    symbols = {'X': '❌', 'O': '⭕', ' ': '⬜'}
    rows = []
    for i in range(3):
        row = ' '.join(symbols[board[i*3 + j]] for j in range(3))
        rows.append(row)
    return '\n'.join(rows)

async def start_tictactoe(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("tictactoe"):
        await update.effective_message.reply_text("❌ Игра временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "tictactoe"):
        return
    
    board = create_ttt_board()
    context.user_data['ttt_board'] = board
    
    keyboard = []
    for i in range(3):
        row = []
        for j in range(3):
            idx = i * 3 + j
            row.append(InlineKeyboardButton('⬜', callback_data=f"ttt_{idx}"))
        keyboard.append(row)
    
    await update.effective_message.reply_text(
        "❌⭕ *Крестики-нолики*\n\nТы играешь за ❌",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_tictactoe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    pos = int(query.data.split("_")[1])
    board = context.user_data.get('ttt_board', create_ttt_board())
    user = update.effective_user
    
    if board[pos] != ' ':
        return
    
    board[pos] = 'X'
    winner = check_winner(board)
    
    if winner == 'X':
        points = 15
        await update_user_score(user.id, points, won=True)
        await save_game_session(GameSession(game_type="tictactoe", player1_id=user.id, status="completed", score=points, winner_id=user.id))
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_tictactoe"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"🎉 *Ты выиграл!* +{points} очков\n\n{render_board(board)}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        return
    
    if ' ' not in board:
        points = 5
        await update_user_score(user.id, points)
        await save_game_session(GameSession(game_type="tictactoe", player1_id=user.id, status="completed", score=points))
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_tictactoe"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"🤝 *Ничья!* +{points} очков\n\n{render_board(board)}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        return
    
    bot_pos = bot_move(board)
    if bot_pos >= 0:
        board[bot_pos] = 'O'
    
    context.user_data['ttt_board'] = board
    winner = check_winner(board)
    
    if winner == 'O':
        await save_game_session(GameSession(game_type="tictactoe", player1_id=user.id, status="completed", score=0))
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_tictactoe"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"😔 *Бот выиграл!*\n\n{render_board(board)}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        return
    
    if ' ' not in board:
        points = 5
        await update_user_score(user.id, points)
        await save_game_session(GameSession(game_type="tictactoe", player1_id=user.id, status="completed", score=points))
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_tictactoe"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"🤝 *Ничья!* +{points} очков\n\n{render_board(board)}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        return
    
    keyboard = []
    for i in range(3):
        row = []
        for j in range(3):
            idx = i * 3 + j
            symbol = '⬜' if board[idx] == ' ' else ('❌' if board[idx] == 'X' else '⭕')
            row.append(InlineKeyboardButton(symbol, callback_data=f"ttt_{idx}"))
        keyboard.append(row)
    
    await query.edit_message_text(
        f"❌⭕ *Твой ход:*\n\n{render_board(board)}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

# ==================== SLOTS GAME ====================

async def start_slots(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("slots"):
        await update.effective_message.reply_text("❌ Слоты временно недоступны")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "slots"):
        return
    
    keyboard = [[InlineKeyboardButton("🎰 Крутить!", callback_data="slots_spin")]]
    await update.effective_message.reply_text(
        "🎰 *Слоты*\n\n[ ❓ | ❓ | ❓ ]\n\nНажми чтобы крутить!",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_slots(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    
    result = [random.choice(SLOT_SYMBOLS) for _ in range(3)]
    
    points = 0
    message = ""
    
    if result[0] == result[1] == result[2]:
        if result[0] == '💎':
            points = 100
            message = "💎💎💎 *ДЖЕКПОТ!* +100 очков!"
        elif result[0] == '7️⃣':
            points = 77
            message = "7️⃣7️⃣7️⃣ *LUCKY 7!* +77 очков!"
        else:
            points = 50
            message = f"🎉 *ТРИ В РЯД!* +50 очков!"
        await update_user_score(user.id, points, won=True)
    elif result[0] == result[1] or result[1] == result[2] or result[0] == result[2]:
        points = 10
        message = "👍 *Два совпадения!* +10 очков"
        await update_user_score(user.id, points)
    else:
        message = "😔 *Не повезло...*"
    
    await save_game_session(GameSession(game_type="slots", player1_id=user.id, status="completed", score=points, winner_id=user.id if points > 0 else None))
    
    keyboard = [[InlineKeyboardButton("🎰 Крутить ещё!", callback_data="slots_spin"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await query.edit_message_text(
        f"🎰 *Слоты*\n\n[ {result[0]} | {result[1]} | {result[2]} ]\n\n{message}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

# ==================== DICE GAME ====================

async def start_dice(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("dice"):
        await update.effective_message.reply_text("❌ Кости временно недоступны")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "dice"):
        return
    
    keyboard = [[InlineKeyboardButton("📉 Меньше 7", callback_data="dice_low"),
                InlineKeyboardButton("📈 Больше 7", callback_data="dice_high")]]
    await update.effective_message.reply_text(
        "🎲 *Кости*\n\nБросаем 2 кубика.\nУгадай: сумма будет больше или меньше 7?",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_dice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    bet = query.data.split("_")[1]
    user = update.effective_user
    
    dice1 = random.randint(1, 6)
    dice2 = random.randint(1, 6)
    total = dice1 + dice2
    
    dice_emoji = {1: "⚀", 2: "⚁", 3: "⚂", 4: "⚃", 5: "⚄", 6: "⚅"}
    
    points = 0
    if total == 7:
        message = f"🤝 *Ничья!* Сумма ровно 7"
    elif (bet == "low" and total < 7) or (bet == "high" and total > 7):
        points = 15
        message = f"🎉 *Угадал!* +15 очков"
        await update_user_score(user.id, points, won=True)
    else:
        message = f"😔 *Не угадал!*"
    
    await save_game_session(GameSession(game_type="dice", player1_id=user.id, status="completed", score=points, winner_id=user.id if points > 0 else None))
    
    keyboard = [[InlineKeyboardButton("🎲 Ещё раз", callback_data="play_dice"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await query.edit_message_text(
        f"🎲 *Кости*\n\n{dice_emoji[dice1]} + {dice_emoji[dice2]} = *{total}*\n\n{message}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

# ==================== RIDDLE GAME ====================

async def start_riddle(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("riddle"):
        await update.effective_message.reply_text("❌ Загадки временно недоступны")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "riddle"):
        return
    
    riddle = random.choice(RIDDLES)
    context.user_data['riddle'] = riddle
    context.user_data['riddle_hints'] = 0
    context.user_data['waiting_riddle_answer'] = True
    
    keyboard = [[InlineKeyboardButton("💡 Подсказка", callback_data="riddle_hint"),
                InlineKeyboardButton("🏳️ Сдаюсь", callback_data="riddle_giveup")]]
    await update.effective_message.reply_text(
        f"🧩 *Загадка*\n\n_{riddle['question']}_\n\n📝 Напиши ответ одним словом:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_riddle_hint(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    riddle = context.user_data.get('riddle', {})
    hints_used = context.user_data.get('riddle_hints', 0)
    
    if hints_used >= len(riddle.get('hints', [])):
        await query.answer("Подсказки закончились!", show_alert=True)
        return
    
    hint = riddle['hints'][hints_used]
    context.user_data['riddle_hints'] = hints_used + 1
    
    keyboard = [[InlineKeyboardButton("💡 Ещё подсказка", callback_data="riddle_hint"),
                InlineKeyboardButton("🏳️ Сдаюсь", callback_data="riddle_giveup")]]
    await query.edit_message_text(
        f"🧩 *Загадка*\n\n_{riddle['question']}_\n\n💡 Подсказка {hints_used + 1}: {hint}\n\n📝 Напиши ответ:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_riddle_giveup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    riddle = context.user_data.get('riddle', {})
    context.user_data['waiting_riddle_answer'] = False
    user = update.effective_user
    
    await save_game_session(GameSession(game_type="riddle", player1_id=user.id, status="completed", score=0))
    
    keyboard = [[InlineKeyboardButton("🔄 Новая загадка", callback_data="play_riddle"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await query.edit_message_text(
        f"🧩 *Загадка*\n\n_{riddle['question']}_\n\n✅ Ответ: *{riddle['answer']}*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def check_riddle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('waiting_riddle_answer'):
        return False
    
    riddle = context.user_data.get('riddle', {})
    user_answer = update.message.text.lower().strip()
    correct_answer = riddle.get('answer', '').lower()
    user = update.effective_user
    hints_used = context.user_data.get('riddle_hints', 0)
    
    context.user_data['waiting_riddle_answer'] = False
    
    if user_answer == correct_answer:
        points = max(5, 20 - hints_used * 5)
        await update_user_score(user.id, points, won=True)
        await save_game_session(GameSession(game_type="riddle", player1_id=user.id, status="completed", score=points, winner_id=user.id))
        
        keyboard = [[InlineKeyboardButton("🔄 Новая загадка", callback_data="play_riddle"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await update.message.reply_text(
            f"✅ *Правильно!* +{points} очков",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    else:
        keyboard = [[InlineKeyboardButton("💡 Подсказка", callback_data="riddle_hint"),
                    InlineKeyboardButton("🏳️ Сдаюсь", callback_data="riddle_giveup")]]
        context.user_data['waiting_riddle_answer'] = True
        await update.message.reply_text(
            f"❌ *Неправильно!* Попробуй ещё раз\n\n_{riddle['question']}_",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    return True

# ==================== HANGMAN GAME ====================

def render_hangman(word: str, guessed: set) -> str:
    return ' '.join(c if c in guessed else '_' for c in word)

def get_hangman_keyboard(guessed: set) -> InlineKeyboardMarkup:
    russian_alphabet = "абвгдежзийклмнопрстуфхцчшщъыьэюя"
    keyboard = []
    row = []
    for letter in russian_alphabet:
        if letter not in guessed:
            row.append(InlineKeyboardButton(letter.upper(), callback_data=f"hm_{letter}"))
        if len(row) == 8:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("🏳️ Сдаюсь", callback_data="hm_giveup")])
    return InlineKeyboardMarkup(keyboard)

async def start_hangman(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("hangman"):
        await update.effective_message.reply_text("❌ Виселица временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "hangman"):
        return
    
    word_data = random.choice(HANGMAN_WORDS)
    context.user_data['hm_word'] = word_data['word']
    context.user_data['hm_category'] = word_data['category']
    context.user_data['hm_guessed'] = set()
    context.user_data['hm_errors'] = 0
    
    word_display = render_hangman(word_data['word'], set())
    
    await update.effective_message.reply_text(
        f"📝 *Виселица*\n\n🏷️ Категория: {word_data['category']}\n\n`{word_display}`\n\n❤️❤️❤️❤️❤️❤️ (6 жизней)",
        reply_markup=get_hangman_keyboard(set()),
        parse_mode='Markdown'
    )

async def handle_hangman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data.split("_")[1]
    user = update.effective_user
    
    if data == "giveup":
        word = context.user_data.get('hm_word', '')
        await save_game_session(GameSession(game_type="hangman", player1_id=user.id, status="completed", score=0))
        
        keyboard = [[InlineKeyboardButton("🔄 Новое слово", callback_data="play_hangman"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"📝 *Виселица*\n\n🏳️ Сдался!\n\n✅ Слово было: *{word}*",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        return
    
    letter = data
    word = context.user_data.get('hm_word', '')
    category = context.user_data.get('hm_category', '')
    guessed = context.user_data.get('hm_guessed', set())
    errors = context.user_data.get('hm_errors', 0)
    
    guessed.add(letter)
    context.user_data['hm_guessed'] = guessed
    
    if letter not in word:
        errors += 1
        context.user_data['hm_errors'] = errors
    
    word_display = render_hangman(word, guessed)
    lives = '❤️' * (6 - errors) + '🖤' * errors
    
    if '_' not in word_display:
        points = 25
        await update_user_score(user.id, points, won=True)
        await save_game_session(GameSession(game_type="hangman", player1_id=user.id, status="completed", score=points, winner_id=user.id))
        
        keyboard = [[InlineKeyboardButton("🔄 Новое слово", callback_data="play_hangman"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"📝 *Виселица*\n\n🎉 *Угадал!* +{points} очков\n\n✅ Слово: *{word}*",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    elif errors >= 6:
        await save_game_session(GameSession(game_type="hangman", player1_id=user.id, status="completed", score=0))
        
        keyboard = [[InlineKeyboardButton("🔄 Новое слово", callback_data="play_hangman"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"📝 *Виселица*\n\n☠️ *Проиграл!*\n\n✅ Слово было: *{word}*",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    else:
        await query.edit_message_text(
            f"📝 *Виселица*\n\n🏷️ Категория: {category}\n\n`{word_display}`\n\n{lives}",
            reply_markup=get_hangman_keyboard(guessed),
            parse_mode='Markdown'
        )

# ==================== ROCK PAPER SCISSORS ====================

async def start_rps(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("rps"):
        await update.effective_message.reply_text("❌ Игра временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "rps"):
        return
    
    keyboard = [[InlineKeyboardButton("🪨 Камень", callback_data="rps_rock"),
                InlineKeyboardButton("📄 Бумага", callback_data="rps_paper"),
                InlineKeyboardButton("✂️ Ножницы", callback_data="rps_scissors")]]
    await update.effective_message.reply_text(
        "🪨📄✂️ *Камень-Ножницы-Бумага*\n\nВыбирай!",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_rps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    player_choice = query.data.split("_")[1]
    bot_choice = random.choice(["rock", "paper", "scissors"])
    user = update.effective_user
    
    choices = {"rock": "🪨 Камень", "paper": "📄 Бумага", "scissors": "✂️ Ножницы"}
    
    wins = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
    
    points = 0
    if player_choice == bot_choice:
        result = "🤝 *Ничья!*"
    elif wins[player_choice] == bot_choice:
        points = 10
        result = f"🎉 *Ты выиграл!* +10 очков"
        await update_user_score(user.id, points, won=True)
    else:
        result = "😔 *Бот выиграл!*"
    
    await save_game_session(GameSession(game_type="rps", player1_id=user.id, status="completed", score=points, winner_id=user.id if points > 0 else None))
    
    keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="play_rps"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await query.edit_message_text(
        f"🪨📄✂️ *Камень-Ножницы-Бумага*\n\nТы: {choices[player_choice]}\nБот: {choices[bot_choice]}\n\n{result}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

# ==================== MATH GAME ====================

async def start_math(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("math"):
        await update.effective_message.reply_text("❌ Математика временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "math"):
        return
    
    problem = random.choice(MATH_PROBLEMS)
    correct = problem['answer']
    
    options = [correct]
    while len(options) < 4:
        fake = correct + random.randint(-20, 20)
        if fake != correct and fake not in options and fake > 0:
            options.append(fake)
    random.shuffle(options)
    
    context.user_data['math_answer'] = correct
    
    keyboard = [[InlineKeyboardButton(str(opt), callback_data=f"math_{opt}") for opt in options[:2]],
                [InlineKeyboardButton(str(opt), callback_data=f"math_{opt}") for opt in options[2:]]]
    await update.effective_message.reply_text(
        f"🧮 *Математика*\n\n{problem['question']}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_math(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    answer = int(query.data.split("_")[1])
    correct = context.user_data.get('math_answer', 0)
    user = update.effective_user
    
    if answer == correct:
        points = 15
        await update_user_score(user.id, points, won=True)
        await save_game_session(GameSession(game_type="math", player1_id=user.id, status="completed", score=points, winner_id=user.id))
        result = f"✅ *Правильно!* +{points} очков"
    else:
        await save_game_session(GameSession(game_type="math", player1_id=user.id, status="completed", score=0))
        result = f"❌ *Неправильно!* Ответ: {correct}"
    
    keyboard = [[InlineKeyboardButton("🔄 Ещё пример", callback_data="play_math"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await query.edit_message_text(
        f"🧮 *Математика*\n\n{result}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

# ==================== EMOJI MOVIE GAME ====================

async def start_emoji_movie(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("emoji_movie"):
        await update.effective_message.reply_text("❌ Игра временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "emoji_movie"):
        return
    
    movie = random.choice(EMOJI_MOVIES)
    context.user_data['emoji_movie'] = movie
    context.user_data['emoji_hint_used'] = False
    context.user_data['waiting_movie_answer'] = True
    
    keyboard = [[InlineKeyboardButton("💡 Подсказка", callback_data="movie_hint"),
                InlineKeyboardButton("🏳️ Сдаюсь", callback_data="movie_giveup")]]
    await update.effective_message.reply_text(
        f"🎬 *Угадай фильм по эмодзи!*\n\n{movie['emoji']}\n\n📝 Напиши название фильма:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_movie_hint(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    movie = context.user_data.get('emoji_movie', {})
    context.user_data['emoji_hint_used'] = True
    
    keyboard = [[InlineKeyboardButton("🏳️ Сдаюсь", callback_data="movie_giveup")]]
    await query.edit_message_text(
        f"🎬 *Угадай фильм по эмодзи!*\n\n{movie['emoji']}\n\n💡 Подсказка: {movie['hint']}\n\n📝 Напиши название:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_movie_giveup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    movie = context.user_data.get('emoji_movie', {})
    context.user_data['waiting_movie_answer'] = False
    user = update.effective_user
    
    await save_game_session(GameSession(game_type="emoji_movie", player1_id=user.id, status="completed", score=0))
    
    keyboard = [[InlineKeyboardButton("🔄 Новый фильм", callback_data="play_emoji_movie"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await query.edit_message_text(
        f"🎬 *Угадай фильм*\n\n{movie['emoji']}\n\n✅ Это был: *{movie['answer'].title()}*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def check_movie_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('waiting_movie_answer'):
        return False
    
    movie = context.user_data.get('emoji_movie', {})
    user_answer = update.message.text.lower().strip()
    correct_answer = movie.get('answer', '').lower()
    user = update.effective_user
    hint_used = context.user_data.get('emoji_hint_used', False)
    
    context.user_data['waiting_movie_answer'] = False
    
    if user_answer == correct_answer or correct_answer in user_answer:
        points = 10 if hint_used else 20
        await update_user_score(user.id, points, won=True)
        await save_game_session(GameSession(game_type="emoji_movie", player1_id=user.id, status="completed", score=points, winner_id=user.id))
        
        keyboard = [[InlineKeyboardButton("🔄 Новый фильм", callback_data="play_emoji_movie"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await update.message.reply_text(
            f"✅ *Правильно!* +{points} очков\n\n🎬 {movie['answer'].title()}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    else:
        keyboard = [[InlineKeyboardButton("💡 Подсказка", callback_data="movie_hint"),
                    InlineKeyboardButton("🏳️ Сдаюсь", callback_data="movie_giveup")]]
        context.user_data['waiting_movie_answer'] = True
        await update.message.reply_text(
            f"❌ *Неправильно!* Попробуй ещё раз\n\n{movie['emoji']}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    return True

# ==================== TRUE FALSE GAME ====================

async def start_truefalse(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    if not await is_game_enabled("truefalse"):
        await update.effective_message.reply_text("❌ Игра временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "truefalse"):
        return
    
    fact = random.choice(TRUE_FALSE)
    context.user_data['tf_fact'] = fact
    
    keyboard = [[InlineKeyboardButton("✅ Правда", callback_data="tf_true"),
                InlineKeyboardButton("❌ Ложь", callback_data="tf_false")]]
    await update.effective_message.reply_text(
        f"✅❌ *Правда или Ложь?*\n\n_{fact['statement']}_",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

async def handle_truefalse(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    answer = query.data.split("_")[1] == "true"
    fact = context.user_data.get('tf_fact', {})
    correct = fact.get('answer', True)
    user = update.effective_user
    
    if answer == correct:
        points = 10
        await update_user_score(user.id, points, won=True)
        await save_game_session(GameSession(game_type="truefalse", player1_id=user.id, status="completed", score=points, winner_id=user.id))
        result = f"✅ *Правильно!* +{points} очков"
    else:
        await save_game_session(GameSession(game_type="truefalse", player1_id=user.id, status="completed", score=0))
        result = "❌ *Неправильно!*"
    
    keyboard = [[InlineKeyboardButton("🔄 Ещё факт", callback_data="play_truefalse"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await query.edit_message_text(
        f"✅❌ *Правда или Ложь?*\n\n_{fact['statement']}_\n\n{result}\n\n💡 {fact['explanation']}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

# ==================== MAGIC BALL GAME ====================

async def start_magicball(update: Update, context: ContextTypes.DEFAULT_TYPE, skip_tutorial: bool = False):
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    if not skip_tutorial and await show_tutorial_if_needed(update, context, "magicball"):
        return
    
    context.user_data['waiting_magicball'] = True
    
    await update.effective_message.reply_text(
        "🎱 *Магический Шар*\n\n🔮 Задай вопрос, на который можно ответить 'да' или 'нет':",
        parse_mode='Markdown'
    )

async def check_magicball_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('waiting_magicball'):
        return False
    
    context.user_data['waiting_magicball'] = False
    question = update.message.text
    answer = random.choice(MAGIC_BALL_ANSWERS)
    
    keyboard = [[InlineKeyboardButton("🔮 Спросить ещё", callback_data="play_magicball"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    await update.message.reply_text(
        f"🎱 *Магический Шар*\n\n❓ _{question}_\n\n{answer}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )
    
    return True

# ==================== PROFILE & LEADERBOARD ====================

async def show_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await get_or_create_user(user.id, user.username, user.first_name)
    
    rank = await db.users.count_documents({"total_score": {"$gt": db_user.get('total_score', 0)}}) + 1
    
    text = f"""📊 *Профиль: {user.first_name}*

🏆 Очки: *{db_user.get('total_score', 0)}*
🎮 Игр сыграно: {db_user.get('games_played', 0)}
✅ Побед: {db_user.get('wins', 0)}
📍 Место в рейтинге: #{rank}

Продолжай играть!"""
    
    keyboard = [[InlineKeyboardButton("🏆 Лидеры", callback_data="leaderboard"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    
    await update.effective_message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def show_leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    top_users = await db.users.find().sort("total_score", -1).limit(10).to_list(10)
    
    text = "🏆 *Таблица лидеров*\n\n"
    medals = ["🥇", "🥈", "🥉"]
    
    for i, user in enumerate(top_users):
        medal = medals[i] if i < 3 else f"{i+1}."
        name = user.get('first_name') or user.get('username') or 'Игрок'
        score = user.get('total_score', 0)
        text += f"{medal} *{name}* - {score} очков\n"
    
    if not top_users:
        text += "Пока никто не играл. Будь первым!"
    
    keyboard = [[InlineKeyboardButton("📊 Мой профиль", callback_data="profile"),
                InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
    
    await update.effective_message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

# ==================== MESSAGE HANDLER ====================

async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Check for riddle answer
    if await check_riddle_answer(update, context):
        return
    
    # Check for movie answer
    if await check_movie_answer(update, context):
        return
    
    # Check for magic ball question
    if await check_magicball_question(update, context):
        return

# ==================== CALLBACK ROUTER ====================

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    
    # Skip tutorial and play
    if data.startswith("skip_tutorial_"):
        game = data.replace("skip_tutorial_", "")
        game_funcs = {
            "quiz": start_quiz, "guess": start_guess, "rpg": start_rpg,
            "blackjack": start_blackjack, "tictactoe": start_tictactoe,
            "slots": start_slots, "dice": start_dice, "riddle": start_riddle,
            "hangman": start_hangman, "rps": start_rps, "math": start_math,
            "emoji_movie": start_emoji_movie, "truefalse": start_truefalse,
            "magicball": start_magicball
        }
        if game in game_funcs:
            await query.answer()
            await game_funcs[game](update, context, skip_tutorial=True)
        return
    
    # Play games (after tutorial or replay)
    if data.startswith("play_"):
        game = data.replace("play_", "")
        game_funcs = {
            "quiz": start_quiz, "guess": start_guess, "rpg": start_rpg,
            "blackjack": start_blackjack, "tictactoe": start_tictactoe,
            "slots": start_slots, "dice": start_dice, "riddle": start_riddle,
            "hangman": start_hangman, "rps": start_rps, "math": start_math,
            "emoji_movie": start_emoji_movie, "truefalse": start_truefalse,
            "magicball": start_magicball
        }
        if game in game_funcs:
            await query.answer()
            await game_funcs[game](update, context, skip_tutorial=True)
        return
    
    if data == "main_menu":
        await query.answer()
        keyboard = [
            [InlineKeyboardButton("🎯 Викторина", callback_data="game_quiz"),
             InlineKeyboardButton("🔢 Угадай число", callback_data="game_guess")],
            [InlineKeyboardButton("⚔️ RPG", callback_data="game_rpg"),
             InlineKeyboardButton("🃏 Блэкджек", callback_data="game_blackjack")],
            [InlineKeyboardButton("❌⭕ Крестики-нолики", callback_data="game_tictactoe"),
             InlineKeyboardButton("🎰 Слоты", callback_data="game_slots")],
            [InlineKeyboardButton("🎲 Кости", callback_data="game_dice"),
             InlineKeyboardButton("🧩 Загадки", callback_data="game_riddle")],
            [InlineKeyboardButton("📝 Виселица", callback_data="game_hangman"),
             InlineKeyboardButton("🪨 Камень-ножницы", callback_data="game_rps")],
            [InlineKeyboardButton("🧮 Математика", callback_data="game_math"),
             InlineKeyboardButton("🎬 Угадай фильм", callback_data="game_emoji_movie")],
            [InlineKeyboardButton("✅❌ Правда/Ложь", callback_data="game_truefalse"),
             InlineKeyboardButton("🎱 Магический шар", callback_data="game_magicball")],
            [InlineKeyboardButton("🏆 Лидеры", callback_data="leaderboard"),
             InlineKeyboardButton("📊 Профиль", callback_data="profile")]
        ]
        await query.edit_message_text(
            "🎮 *Главное меню*\n\nВыбери игру:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    elif data == "game_quiz":
        await start_quiz(update, context)
    elif data == "game_guess":
        await start_guess(update, context)
    elif data == "game_rpg":
        await start_rpg(update, context)
    elif data == "game_blackjack":
        await start_blackjack(update, context)
    elif data == "game_tictactoe":
        await start_tictactoe(update, context)
    elif data == "game_slots":
        await start_slots(update, context)
    elif data == "game_dice":
        await start_dice(update, context)
    elif data == "game_riddle":
        await start_riddle(update, context)
    elif data == "game_hangman":
        await start_hangman(update, context)
    elif data == "game_rps":
        await start_rps(update, context)
    elif data == "game_math":
        await start_math(update, context)
    elif data == "game_emoji_movie":
        await start_emoji_movie(update, context)
    elif data == "game_truefalse":
        await start_truefalse(update, context)
    elif data == "game_magicball":
        await start_magicball(update, context)
    elif data == "leaderboard":
        await show_leaderboard(update, context)
    elif data == "profile":
        await show_profile(update, context)
    elif data.startswith("quiz_"):
        await handle_quiz_answer(update, context)
    elif data.startswith("guess_"):
        await handle_guess_answer(update, context)
    elif data.startswith("rpg_"):
        await handle_rpg_choice(update, context)
    elif data.startswith("bj_"):
        await handle_blackjack(update, context)
    elif data.startswith("ttt_"):
        await handle_tictactoe(update, context)
    elif data.startswith("slots_"):
        await handle_slots(update, context)
    elif data.startswith("dice_"):
        await handle_dice(update, context)
    elif data.startswith("riddle_"):
        if "hint" in data:
            await handle_riddle_hint(update, context)
        else:
            await handle_riddle_giveup(update, context)
    elif data.startswith("hm_"):
        await handle_hangman(update, context)
    elif data.startswith("rps_"):
        await handle_rps(update, context)
    elif data.startswith("math_"):
        await handle_math(update, context)
    elif data.startswith("movie_"):
        if "hint" in data:
            await handle_movie_hint(update, context)
        else:
            await handle_movie_giveup(update, context)
    elif data.startswith("tf_"):
        await handle_truefalse(update, context)

# ==================== BOT LIFECYCLE ====================

async def start_bot():
    global bot_app
    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set")
        return
    
    bot_app = Application.builder().token(TELEGRAM_TOKEN).build()
    
    # Add handlers
    bot_app.add_handler(CommandHandler("start", start_command))
    bot_app.add_handler(CommandHandler("help", help_command))
    bot_app.add_handler(CommandHandler("quiz", lambda u, c: start_quiz(u, c)))
    bot_app.add_handler(CommandHandler("guess", lambda u, c: start_guess(u, c)))
    bot_app.add_handler(CommandHandler("rpg", lambda u, c: start_rpg(u, c)))
    bot_app.add_handler(CommandHandler("blackjack", lambda u, c: start_blackjack(u, c)))
    bot_app.add_handler(CommandHandler("tictactoe", lambda u, c: start_tictactoe(u, c)))
    bot_app.add_handler(CommandHandler("slots", lambda u, c: start_slots(u, c)))
    bot_app.add_handler(CommandHandler("dice", lambda u, c: start_dice(u, c)))
    bot_app.add_handler(CommandHandler("riddle", lambda u, c: start_riddle(u, c)))
    bot_app.add_handler(CommandHandler("hangman", lambda u, c: start_hangman(u, c)))
    bot_app.add_handler(CommandHandler("rps", lambda u, c: start_rps(u, c)))
    bot_app.add_handler(CommandHandler("math", lambda u, c: start_math(u, c)))
    bot_app.add_handler(CommandHandler("movie", lambda u, c: start_emoji_movie(u, c)))
    bot_app.add_handler(CommandHandler("truefalse", lambda u, c: start_truefalse(u, c)))
    bot_app.add_handler(CommandHandler("magicball", lambda u, c: start_magicball(u, c)))
    bot_app.add_handler(CommandHandler("profile", show_profile))
    bot_app.add_handler(CommandHandler("leaderboard", show_leaderboard))
    bot_app.add_handler(CallbackQueryHandler(button_callback))
    bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))
    
    await bot_app.initialize()
    await bot_app.start()
    await bot_app.updater.start_polling(drop_pending_updates=True)
    logger.info("Telegram bot started successfully!")

async def stop_bot():
    global bot_app
    if bot_app:
        await bot_app.updater.stop()
        await bot_app.stop()
        await bot_app.shutdown()
        logger.info("Telegram bot stopped")

# ==================== FASTAPI APP ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    asyncio.create_task(start_bot())
    yield
    await stop_bot()
    client.close()

app = FastAPI(lifespan=lifespan)
api_router = APIRouter(prefix="/api")

# ==================== API ENDPOINTS ====================

@api_router.get("/")
async def root():
    return {"message": "Game Bot API", "status": "running", "games": 13}

@api_router.get("/stats")
async def get_stats():
    total_users = await db.users.count_documents({})
    total_games = await db.game_sessions.count_documents({})
    active_today = await db.users.count_documents({
        "last_active": {"$gte": datetime.now(timezone.utc).replace(hour=0, minute=0, second=0).isoformat()}
    })
    
    pipeline = [{"$group": {"_id": "$game_type", "count": {"$sum": 1}}}]
    games_by_type = await db.game_sessions.aggregate(pipeline).to_list(100)
    
    return {
        "total_users": total_users,
        "total_games": total_games,
        "active_today": active_today,
        "games_by_type": {g["_id"]: g["count"] for g in games_by_type}
    }

@api_router.get("/users")
async def get_users(skip: int = 0, limit: int = 50):
    users = await db.users.find({}, {"_id": 0}).sort("total_score", -1).skip(skip).limit(limit).to_list(limit)
    total = await db.users.count_documents({})
    return {"users": users, "total": total}

@api_router.get("/leaderboard")
async def get_leaderboard(limit: int = 20):
    users = await db.users.find({}, {"_id": 0}).sort("total_score", -1).limit(limit).to_list(limit)
    return {"leaderboard": users}

@api_router.get("/games")
async def get_games(skip: int = 0, limit: int = 50, game_type: str = None):
    query = {}
    if game_type:
        query["game_type"] = game_type
    games = await db.game_sessions.find(query, {"_id": 0}).sort("created_at", -1).skip(skip).limit(limit).to_list(limit)
    total = await db.game_sessions.count_documents(query)
    return {"games": games, "total": total}

@api_router.get("/game-configs")
async def get_game_configs():
    configs = await db.game_configs.find({}, {"_id": 0}).to_list(100)
    
    default_games = ["quiz", "guess", "rpg", "blackjack", "tictactoe", "slots", "dice", "riddle", "hangman", "rps", "math", "emoji_movie", "truefalse"]
    game_names = {
        "quiz": "🎯 Викторина", "guess": "🔢 Угадай число", "rpg": "⚔️ RPG",
        "blackjack": "🃏 Блэкджек", "tictactoe": "❌⭕ Крестики-нолики",
        "slots": "🎰 Слоты", "dice": "🎲 Кости", "riddle": "🧩 Загадки",
        "hangman": "📝 Виселица", "rps": "🪨 Камень-ножницы-бумага",
        "math": "🧮 Математика", "emoji_movie": "🎬 Угадай фильм",
        "truefalse": "✅❌ Правда или ложь"
    }
    
    existing_types = {c["game_type"] for c in configs}
    for game in default_games:
        if game not in existing_types:
            configs.append({"game_type": game, "name": game_names.get(game, game), "enabled": True})
    
    return {"configs": configs}

class GameConfigUpdate(BaseModel):
    game_type: str
    enabled: bool

@api_router.put("/game-configs")
async def update_game_config(config: GameConfigUpdate):
    await db.game_configs.update_one(
        {"game_type": config.game_type},
        {"$set": {"enabled": config.enabled}},
        upsert=True
    )
    return {"success": True, "game_type": config.game_type, "enabled": config.enabled}

@api_router.get("/history")
async def get_history(skip: int = 0, limit: int = 100):
    pipeline = [
        {"$sort": {"created_at": -1}},
        {"$skip": skip},
        {"$limit": limit},
        {"$lookup": {"from": "users", "localField": "player1_id", "foreignField": "telegram_id", "as": "player_info"}},
        {"$project": {"_id": 0}}
    ]
    history = await db.game_sessions.aggregate(pipeline).to_list(limit)
    total = await db.game_sessions.count_documents({})
    return {"history": history, "total": total}

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
