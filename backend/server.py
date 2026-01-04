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
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_active: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class GameSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    game_type: str
    player1_id: int
    player2_id: Optional[int] = None
    status: str = "active"  # active, completed, cancelled
    score: int = 0
    winner_id: Optional[int] = None
    game_data: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

class GameConfig(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    game_type: str
    enabled: bool = True
    description: str = ""
    settings: Dict[str, Any] = {}

class BotSettings(BaseModel):
    welcome_message: str = "🎮 Добро пожаловать в Game Bot!"
    bot_active: bool = True

# ==================== QUIZ DATA ====================

QUIZ_QUESTIONS = [
    {"question": "Столица Франции?", "options": ["Лондон", "Париж", "Берлин", "Мадрид"], "correct": 1},
    {"question": "2 + 2 = ?", "options": ["3", "4", "5", "6"], "correct": 1},
    {"question": "Какой океан самый большой?", "options": ["Атлантический", "Индийский", "Тихий", "Северный Ледовитый"], "correct": 2},
    {"question": "Сколько планет в Солнечной системе?", "options": ["7", "8", "9", "10"], "correct": 1},
    {"question": "Кто написал 'Войну и мир'?", "options": ["Достоевский", "Толстой", "Чехов", "Пушкин"], "correct": 1},
    {"question": "Год основания Москвы?", "options": ["1047", "1147", "1247", "1347"], "correct": 1},
    {"question": "Химический символ золота?", "options": ["Ag", "Au", "Fe", "Cu"], "correct": 1},
    {"question": "Сколько секунд в часе?", "options": ["3000", "3600", "4200", "6000"], "correct": 1},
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
    }
]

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

# ==================== TELEGRAM BOT HANDLERS ====================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    keyboard = [
        [InlineKeyboardButton("🎯 Викторина", callback_data="game_quiz"),
         InlineKeyboardButton("🔢 Угадай число", callback_data="game_guess")],
        [InlineKeyboardButton("⚔️ RPG Приключение", callback_data="game_rpg"),
         InlineKeyboardButton("🃏 Блэкджек", callback_data="game_blackjack")],
        [InlineKeyboardButton("❌⭕ Крестики-нолики", callback_data="game_tictactoe")],
        [InlineKeyboardButton("🏆 Таблица лидеров", callback_data="leaderboard"),
         InlineKeyboardButton("📊 Мой профиль", callback_data="profile")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_text = f"""
🎮 *Добро пожаловать, {user.first_name}!*

Я - игровой бот с множеством увлекательных игр!

*Доступные игры:*
🎯 Викторина - проверь свои знания
🔢 Угадай число - испытай удачу
⚔️ RPG - текстовое приключение
🃏 Блэкджек - карточная игра
❌⭕ Крестики-нолики - классика

Выбери игру и начинай!
"""
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
📖 *Справка по командам:*

/start - Главное меню
/quiz - Начать викторину
/guess - Угадай число
/rpg - RPG приключение
/blackjack - Играть в блэкджек
/tictactoe - Крестики-нолики
/profile - Мой профиль
/leaderboard - Таблица лидеров
/help - Эта справка

🎮 Зарабатывай очки и соревнуйся с другими игроками!
"""
    await update.message.reply_text(help_text, parse_mode='Markdown')

# ==================== QUIZ GAME ====================

async def start_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_game_enabled("quiz"):
        await update.effective_message.reply_text("❌ Викторина временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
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
        session = GameSession(
            game_type="quiz",
            player1_id=user.id,
            status="completed",
            score=points,
            winner_id=user.id
        )
        await save_game_session(session)
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё вопрос", callback_data="game_quiz"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"✅ *Правильно!* +{points} очков\n\nВопрос: {context.user_data.get('quiz_question', '')}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    else:
        session = GameSession(
            game_type="quiz",
            player1_id=user.id,
            status="completed",
            score=0
        )
        await save_game_session(session)
        
        keyboard = [[InlineKeyboardButton("🔄 Попробовать снова", callback_data="game_quiz"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"❌ *Неправильно!*\n\nВопрос: {context.user_data.get('quiz_question', '')}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )

# ==================== GUESS NUMBER GAME ====================

async def start_guess(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_game_enabled("guess"):
        await update.effective_message.reply_text("❌ Игра временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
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
        session = GameSession(
            game_type="guess",
            player1_id=user.id,
            status="completed",
            score=points,
            winner_id=user.id,
            game_data={"secret": secret, "guessed_in": 4 - attempts}
        )
        await save_game_session(session)
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="game_guess"),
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
            session = GameSession(
                game_type="guess",
                player1_id=user.id,
                status="completed",
                score=0,
                game_data={"secret": secret}
            )
            await save_game_session(session)
            
            keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="game_guess"),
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

async def start_rpg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_game_enabled("rpg"):
        await update.effective_message.reply_text("❌ RPG временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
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
    
    await update_user_score(user.id, points, won=won)
    session = GameSession(
        game_type="rpg",
        player1_id=user.id,
        status="completed",
        score=points,
        winner_id=user.id if won else None,
        game_data={"scenario": scenario['scene'], "choice": choice['text']}
    )
    await save_game_session(session)
    
    if won:
        result_text = f"🎉 *Отличный выбор!*\n\n{choice['text']}\n\n+{points} очков!"
    else:
        result_text = f"😔 *Неудача...*\n\n{choice['text']}\n\nПопробуй другую стратегию!"
    
    keyboard = [[InlineKeyboardButton("🔄 Новое приключение", callback_data="game_rpg"),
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

async def start_blackjack(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_game_enabled("blackjack"):
        await update.effective_message.reply_text("❌ Блэкджек временно недоступен")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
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
*Дилер:* {dealer_cards[0]} ?

Что делаем?"""
    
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
            session = GameSession(
                game_type="blackjack",
                player1_id=user.id,
                status="completed",
                score=0,
                game_data={"player": player_cards, "dealer": dealer_cards}
            )
            await save_game_session(session)
            
            keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="game_blackjack"),
                        InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
            await query.edit_message_text(
                f"💥 *Перебор!*\n\n*Твои карты:* {' '.join(player_cards)} = {player_total}\n*Дилер:* {' '.join(dealer_cards)} = {calculate_hand(dealer_cards)}",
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
            result = "🤝 *Ничья!*"
            points = 5
            won = False
            await update_user_score(user.id, points)
        
        session = GameSession(
            game_type="blackjack",
            player1_id=user.id,
            status="completed",
            score=points,
            winner_id=user.id if won else None,
            game_data={"player": player_cards, "dealer": dealer_cards}
        )
        await save_game_session(session)
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="game_blackjack"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"{result}\n\n*Твои карты:* {' '.join(player_cards)} = {player_total}\n*Дилер:* {' '.join(dealer_cards)} = {dealer_total}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )

# ==================== TIC TAC TOE ====================

def create_ttt_board() -> list:
    return [' '] * 9

def check_winner(board: list) -> Optional[str]:
    lines = [
        [0, 1, 2], [3, 4, 5], [6, 7, 8],  # rows
        [0, 3, 6], [1, 4, 7], [2, 5, 8],  # cols
        [0, 4, 8], [2, 4, 6]  # diagonals
    ]
    for line in lines:
        if board[line[0]] == board[line[1]] == board[line[2]] != ' ':
            return board[line[0]]
    return None

def bot_move(board: list) -> int:
    empty = [i for i, x in enumerate(board) if x == ' ']
    if empty:
        # Try to win
        for i in empty:
            test = board.copy()
            test[i] = 'O'
            if check_winner(test) == 'O':
                return i
        # Block player
        for i in empty:
            test = board.copy()
            test[i] = 'X'
            if check_winner(test) == 'X':
                return i
        # Take center or random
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

async def start_tictactoe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_game_enabled("tictactoe"):
        await update.effective_message.reply_text("❌ Игра временно недоступна")
        return
    
    user = update.effective_user
    await get_or_create_user(user.id, user.username, user.first_name)
    
    board = create_ttt_board()
    context.user_data['ttt_board'] = board
    
    keyboard = []
    for i in range(3):
        row = []
        for j in range(3):
            idx = i * 3 + j
            symbol = '⬜' if board[idx] == ' ' else ('❌' if board[idx] == 'X' else '⭕')
            row.append(InlineKeyboardButton(symbol, callback_data=f"ttt_{idx}"))
        keyboard.append(row)
    
    await update.effective_message.reply_text(
        "❌⭕ *Крестики-нолики*\n\nТы играешь за ❌\nВыбери клетку:",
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
        session = GameSession(
            game_type="tictactoe",
            player1_id=user.id,
            status="completed",
            score=points,
            winner_id=user.id,
            game_data={"board": board}
        )
        await save_game_session(session)
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="game_tictactoe"),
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
        session = GameSession(
            game_type="tictactoe",
            player1_id=user.id,
            status="completed",
            score=points,
            game_data={"board": board}
        )
        await save_game_session(session)
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="game_tictactoe"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"🤝 *Ничья!* +{points} очков\n\n{render_board(board)}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        return
    
    # Bot move
    bot_pos = bot_move(board)
    if bot_pos >= 0:
        board[bot_pos] = 'O'
    
    context.user_data['ttt_board'] = board
    winner = check_winner(board)
    
    if winner == 'O':
        session = GameSession(
            game_type="tictactoe",
            player1_id=user.id,
            status="completed",
            score=0,
            game_data={"board": board}
        )
        await save_game_session(session)
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="game_tictactoe"),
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
        session = GameSession(
            game_type="tictactoe",
            player1_id=user.id,
            status="completed",
            score=points,
            game_data={"board": board}
        )
        await save_game_session(session)
        
        keyboard = [[InlineKeyboardButton("🔄 Ещё раз", callback_data="game_tictactoe"),
                    InlineKeyboardButton("🏠 Меню", callback_data="main_menu")]]
        await query.edit_message_text(
            f"🤝 *Ничья!* +{points} очков\n\n{render_board(board)}",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        return
    
    # Continue game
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

# ==================== PROFILE & LEADERBOARD ====================

async def show_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await get_or_create_user(user.id, user.username, user.first_name)
    
    # Get rank
    rank = await db.users.count_documents({"total_score": {"$gt": db_user.get('total_score', 0)}}) + 1
    
    text = f"""📊 *Профиль: {user.first_name}*

🏆 Очки: {db_user.get('total_score', 0)}
🎮 Игр сыграно: {db_user.get('games_played', 0)}
✅ Побед: {db_user.get('wins', 0)}
📍 Место в рейтинге: #{rank}

Продолжай играть и зарабатывай очки!"""
    
    keyboard = [[InlineKeyboardButton("🏆 Таблица лидеров", callback_data="leaderboard"),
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

# ==================== CALLBACK ROUTER ====================

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    
    if data == "main_menu":
        await query.answer()
        keyboard = [
            [InlineKeyboardButton("🎯 Викторина", callback_data="game_quiz"),
             InlineKeyboardButton("🔢 Угадай число", callback_data="game_guess")],
            [InlineKeyboardButton("⚔️ RPG Приключение", callback_data="game_rpg"),
             InlineKeyboardButton("🃏 Блэкджек", callback_data="game_blackjack")],
            [InlineKeyboardButton("❌⭕ Крестики-нолики", callback_data="game_tictactoe")],
            [InlineKeyboardButton("🏆 Таблица лидеров", callback_data="leaderboard"),
             InlineKeyboardButton("📊 Мой профиль", callback_data="profile")]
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
    bot_app.add_handler(CommandHandler("quiz", start_quiz))
    bot_app.add_handler(CommandHandler("guess", start_guess))
    bot_app.add_handler(CommandHandler("rpg", start_rpg))
    bot_app.add_handler(CommandHandler("blackjack", start_blackjack))
    bot_app.add_handler(CommandHandler("tictactoe", start_tictactoe))
    bot_app.add_handler(CommandHandler("profile", show_profile))
    bot_app.add_handler(CommandHandler("leaderboard", show_leaderboard))
    bot_app.add_handler(CallbackQueryHandler(button_callback))
    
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
    # Startup
    asyncio.create_task(start_bot())
    yield
    # Shutdown
    await stop_bot()
    client.close()

app = FastAPI(lifespan=lifespan)

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# ==================== API ENDPOINTS ====================

@api_router.get("/")
async def root():
    return {"message": "Game Bot API", "status": "running"}

@api_router.get("/stats")
async def get_stats():
    total_users = await db.users.count_documents({})
    total_games = await db.game_sessions.count_documents({})
    active_today = await db.users.count_documents({
        "last_active": {"$gte": datetime.now(timezone.utc).replace(hour=0, minute=0, second=0).isoformat()}
    })
    
    # Games by type
    pipeline = [
        {"$group": {"_id": "$game_type", "count": {"$sum": 1}}}
    ]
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
    
    # Default configs if none exist
    default_games = ["quiz", "guess", "rpg", "blackjack", "tictactoe"]
    game_names = {
        "quiz": "🎯 Викторина",
        "guess": "🔢 Угадай число",
        "rpg": "⚔️ RPG Приключение",
        "blackjack": "🃏 Блэкджек",
        "tictactoe": "❌⭕ Крестики-нолики"
    }
    
    existing_types = {c["game_type"] for c in configs}
    for game in default_games:
        if game not in existing_types:
            configs.append({
                "game_type": game,
                "name": game_names.get(game, game),
                "enabled": True,
                "description": ""
            })
    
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
        {"$lookup": {
            "from": "users",
            "localField": "player1_id",
            "foreignField": "telegram_id",
            "as": "player_info"
        }},
        {"$project": {"_id": 0}}
    ]
    history = await db.game_sessions.aggregate(pipeline).to_list(limit)
    total = await db.game_sessions.count_documents({})
    return {"history": history, "total": total}

# Include the router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
