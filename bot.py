import asyncio
import logging
import random
import os
from typing import List, Dict

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv

load_dotenv()

# --- Configuration ---
API_TOKEN = os.getenv("BOT_TOKEN")

if not API_TOKEN or API_TOKEN == "YOUR_BOT_TOKEN_HERE":
    print("Ошибка: Токен бота не найден! Пожалуйста, добавьте BOT_TOKEN в файл .env")
    exit(1)

logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# --- Game Data ---
def load_words():
    words_file = "words.txt"
    if os.path.exists(words_file):
        with open(words_file, "r", encoding="utf-8-sig") as f:
            return [line.strip() for line in f if line.strip()]
    return ["Школа", "Больница", "Цирк", "Завод"] # Резервный список

WORDS = load_words()

# --- FSM States ---
class GameStates(StatesGroup):
    choosing_category = State()
    choosing_players = State()
    choosing_spies = State()
    showing_roles = State()
    game_running = State()
    voting_process = State()   # Состояние передачи телефона при голосовании
    player_voting = State()    # Состояние выбора шпиона конкретным игроком

# --- Handlers ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    builder = InlineKeyboardBuilder()
    builder.button(text="🎮 Играть", callback_data="start_game")
    builder.button(text="❓ Как играть?", callback_data="how_to_play")
    builder.adjust(1)
    
    await message.answer(
        "🕵️ **Добро пожаловать в игру 'Шпион'!**\n\n"
        "Это захватывающая психологическая игра для компании. "
        "Один из вас станет шпионом, а остальные — обычными жителями, "
        "знающими секретное слово.\n\n"
        "Готовы начать?",
        parse_mode="Markdown",
        reply_markup=builder.as_markup()
    )

@dp.callback_query(F.data == "how_to_play")
async def how_to_play(callback: types.CallbackQuery):
    instruction = (
        "📖 **Правила игры 'Шпион':**\n\n"
        "1. **Раздача ролей:** Все игроки по очереди берут телефон, нажимают 'Показать роль' и запоминают свою роль и слово. После этого обязательно нажимают 'Скрыть роль'.\n"
        "2. **Кто есть кто:** Все игроки, кроме одного, знают секретную локацию (слово). Один игрок — шпион, он не знает слова.\n"
        "3. **Обсуждение:** Игроки задают друг другу вопросы о локации. Жители пытаются вычислить шпиона, а шпион — понять слово и не выдать себя.\n"
        "4. **Голосование:** В любой момент можно начать голосование командой `/vote`. Для поимки шпиона должно проголосовать **большинство**.\n"
        "5. **Ничья:** Если голоса разделились поровну, никто не выбывает, и обсуждение продолжается.\n"
        "6. **Победа:** Жители побеждают, если находят шпиона большинством. Шпион побеждает, если жители ошибаются или если он угадывает слово."
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад", callback_data="back_to_start")
    
    await callback.message.edit_text(
        instruction,
        parse_mode="Markdown",
        reply_markup=builder.as_markup()
    )

@dp.callback_query(F.data == "back_to_start")
async def back_to_start(callback: types.CallbackQuery, state: FSMContext):
    await cmd_start(callback.message, state)
    await callback.message.delete()

@dp.callback_query(F.data == "start_game")
async def start_game_category(callback: types.CallbackQuery, state: FSMContext):
    builder = InlineKeyboardBuilder()
    builder.button(text="🌵 Brawl Stars", callback_data="cat_brawl")
    builder.button(text="👑 Clash Royale", callback_data="cat_clash")
    builder.button(text="🏠 Из жизни", callback_data="cat_life")
    builder.button(text="➡️ Другое", callback_data="cat_other")
    builder.adjust(1)
    
    await callback.message.edit_text(
        "Выберите категорию слов:",
        reply_markup=builder.as_markup()
    )
    await state.set_state(GameStates.choosing_category)

@dp.callback_query(F.data == "cat_other")
async def other_categories(callback: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="⚽ Футболисты", callback_data="cat_football")
    builder.button(text="🏀 Баскетболисты", callback_data="cat_basketball")
    builder.button(text="🔙 Назад", callback_data="start_game")
    builder.adjust(1)
    
    await callback.message.edit_text(
        "Другие категории:",
        reply_markup=builder.as_markup()
    )

@dp.callback_query(F.data.startswith("cat_"))
async def category_selected(callback: types.CallbackQuery, state: FSMContext):
    category = callback.data
    await state.update_data(category=category)
    
    builder = InlineKeyboardBuilder()
    for i in range(3, 11):
        builder.button(text=str(i), callback_data=f"players_{i}")
    builder.adjust(4)
    
    await callback.message.edit_text(
        "Сколько человек будет играть?",
        reply_markup=builder.as_markup()
    )
    await state.set_state(GameStates.choosing_players)

@dp.callback_query(F.data.startswith("players_"), GameStates.choosing_players)
async def players_selected(callback: types.CallbackQuery, state: FSMContext):
    num_players = int(callback.data.split("_")[1])
    await state.update_data(total_players=num_players)
    
    builder = InlineKeyboardBuilder()
    # Максимум шпионов: не более трети игроков, чтобы игра имела смысл
    max_spies = max(1, num_players // 3)
    for i in range(1, max_spies + 1):
        builder.button(text=str(i), callback_data=f"spies_{i}")
    builder.adjust(3)
    
    await callback.message.edit_text(
        f"Выбрано игроков: {num_players}\nСколько будет шпионов?",
        reply_markup=builder.as_markup()
    )
    await state.set_state(GameStates.choosing_spies)

@dp.callback_query(F.data.startswith("spies_"), GameStates.choosing_spies)
async def spies_selected(callback: types.CallbackQuery, state: FSMContext):
    num_spies = int(callback.data.split("_")[1])
    data = await state.get_data()
    num_players = data['total_players']
    category = data['category']
    
    # Загрузка слов
    file_map = {
        "cat_brawl": "cat_brawl.txt",
        "cat_clash": "cat_clash.txt",
        "cat_life": "words.txt",
        "cat_football": "cat_football.txt",
        "cat_basketball": "cat_basketball.txt"
    }
    
    filename = file_map.get(category, "words.txt")
    try:
        with open(filename, "r", encoding="utf-8-sig") as f:
            words = [line.strip() for line in f if line.strip()]
    except Exception as e:
        await callback.answer(f"Ошибка загрузки слов: {e}")
        words = ["Ошибка"]

    word = random.choice(words)
    
    # Распределение ролей
    roles = ["citizen"] * (num_players - num_spies) + ["spy"] * num_spies
    random.shuffle(roles)
    
    await state.update_data(
        num_spies=num_spies,
        roles=roles,
        word=word,
        current_player_index=0
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="Показать роль", callback_data="show_role")
    
    await callback.message.edit_text(
        f"Игра настроена!\nИгроков: {num_players}\nШпионов: {num_spies}\n\nПередайте телефон Игроку 1.",
        reply_markup=builder.as_markup()
    )
    await state.set_state(GameStates.showing_roles)

def get_show_role_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Показать роль", callback_data="show_role")
    return builder.as_markup()

def get_hide_role_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Скрыть роль", callback_data="hide_role")
    return builder.as_markup()

@dp.callback_query(F.data == "show_role")
async def show_role(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    curr_idx = data['current_player_index']
    role = data['roles'][curr_idx]
    word = data['word']
    
    if role == "spy":
        text = "🕵️ Вы — ШПИОН!\nПостарайтесь не выдать себя."
    else:
        text = f"👤 Вы — Обычный житель.\nЗагаданное слово: **{word}**"
    
    await callback.message.edit_text(
        text,
        parse_mode="Markdown",
        reply_markup=get_hide_role_keyboard()
    )

@dp.callback_query(F.data == "hide_role")
async def hide_role(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    curr_idx = data['current_player_index'] + 1
    total = data['total_players']
    
    if curr_idx < total:
        await state.update_data(current_player_index=curr_idx)
        await callback.message.edit_text(
            f"Передайте телефон Игроку {curr_idx + 1}.",
            reply_markup=get_show_role_keyboard()
        )
    else:
        await callback.message.edit_text(
            "Все игроки узнали свои роли!\nНачинайте обсуждение. Удачи!\n\n"
            "Чтобы начать голосование, используйте команду /vote",
            parse_mode="Markdown",
            reply_markup=get_game_controls_keyboard()
        )
        await state.set_state(GameStates.game_running)

def get_game_controls_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Завершить игру", callback_data="end_game")
    builder.button(text="Загаданное слово", callback_data="show_word")
    builder.adjust(2)
    return builder.as_markup()

@dp.callback_query(F.data == "show_word")
async def show_word(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    # Проверяем, идет ли игра (есть ли слово в данных)
    if 'word' not in data:
        await callback.answer("Игра еще не началась или уже закончена.")
        return

    word = data.get('word', 'Неизвестно')
    
    builder = InlineKeyboardBuilder()
    builder.button(text="Убрать", callback_data="delete_msg")
    
    await callback.message.answer(
        f"Загаданное слово: **{word}**",
        parse_mode="Markdown",
        reply_markup=builder.as_markup()
    )
    await callback.answer()

@dp.callback_query(F.data == "delete_msg")
async def delete_msg(callback: types.CallbackQuery):
    await callback.message.delete()
    await callback.answer()

@dp.callback_query(F.data == "end_game")
async def end_game(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if 'word' not in data:
        await callback.answer("Игра еще не началась или уже закончена.")
        return

    word = data.get('word', 'Неизвестно')
    roles = data.get('roles', [])
    
    # Находим номера всех шпионов
    spy_nums = [i + 1 for i, role in enumerate(roles) if role == "spy"]
    spy_text = ", ".join(map(str, spy_nums))
    
    await callback.message.edit_text(
        f"Игра завершена досрочно.\n"
        f"Шпионами были Игроки: {spy_text}.\n"
        f"Загаданное слово: **{word}**",
        parse_mode="Markdown",
        reply_markup=None
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="Новая игра", callback_data="new_game")
    await callback.message.answer("Хотите начать новую игру?", reply_markup=builder.as_markup())
    await state.clear() # Полностью очищаем состояние

@dp.message(Command("vote"), GameStates.game_running)
async def cmd_vote(message: types.Message, state: FSMContext):
    await state.update_data(
        voting_player_index=0,
        votes=[]  # Список голосов: кто за кого проголосовал
    )
    
    await message.answer(
        "Начинаем голосование! Передайте телефон Игроку 1.",
        reply_markup=get_start_vote_keyboard()
    )
    await state.set_state(GameStates.voting_process)

def get_start_vote_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Я готов голосовать", callback_data="ready_to_vote")
    return builder.as_markup()

@dp.callback_query(F.data == "ready_to_vote", GameStates.voting_process)
async def ready_to_vote(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    curr_idx = data['voting_player_index']
    total = data['total_players']
    
    builder = InlineKeyboardBuilder()
    for i in range(1, total + 1):
        # Игрок не может голосовать за самого себя
        if i != curr_idx + 1:
            builder.button(text=f"Игрок {i}", callback_data=f"vote_for_{i}")
    builder.adjust(3)
    
    await callback.message.edit_text(
        f"Игрок {curr_idx + 1}, кто по вашему мнению шпион?",
        reply_markup=builder.as_markup()
    )
    await state.set_state(GameStates.player_voting)

@dp.callback_query(F.data.startswith("vote_for_"), GameStates.player_voting)
async def process_player_vote(callback: types.CallbackQuery, state: FSMContext):
    voted_for = int(callback.data.split("_")[-1])
    data = await state.get_data()
    votes = data.get('votes', [])
    votes.append(voted_for)
    
    curr_idx = data['voting_player_index'] + 1
    total = data['total_players']
    
    await state.update_data(votes=votes, voting_player_index=curr_idx)
    
    if curr_idx < total:
        await callback.message.edit_text(
            f"Голос принят! Передайте телефон Игроку {curr_idx + 1}.",
            reply_markup=get_start_vote_keyboard()
        )
        await state.set_state(GameStates.voting_process)
    else:
        # Все проголосовали, проверяем результаты
        await check_voting_results(callback.message, state, votes)

async def check_voting_results(message: types.Message, state: FSMContext, votes: List[int]):
    data = await state.get_data()
    roles = data['roles']
    word = data['word']
    
    # Считаем количество голосов за каждого игрока
    from collections import Counter
    vote_counts = Counter(votes)
    
    # Находим игрока с максимальным количеством голосов
    top_votes = vote_counts.most_common(2)
    most_voted, count = top_votes[0]
    
    # Проверяем, есть ли явный лидер (большинство) или ничья
    is_tie = len(top_votes) > 1 and top_votes[0][1] == top_votes[1][1]
    
    target_idx = most_voted - 1
    is_spy = roles[target_idx] == "spy"
    
    # Находим номера всех шпионов для вывода в конце
    spy_nums = [i + 1 for i, role in enumerate(roles) if role == "spy"]
    spy_text = ", ".join(map(str, spy_nums))
    
    result_text = "📊 **Результаты голосования:**\n\n"
    for i, v in enumerate(votes):
        result_text += f"Игрок {i+1} ➔ Игрок {v}\n"
    
    if not is_tie:
        result_text += f"\n👥 Большинство проголосовало против Игрока {most_voted}.\n"
        if is_spy:
            result_text += f"\n🎉 **ПОБЕДА ЖИТЕЛЕЙ!**\nИгрок {most_voted} действительно был шпионом!\n"
            result_text += f"Все шпионы: {spy_text}\n"
            result_text += f"Загаданное слово: **{word}**"
            await message.edit_text(result_text, parse_mode="Markdown")
            
            builder = InlineKeyboardBuilder()
            builder.button(text="🎮 Новая игра", callback_data="new_game")
            await message.answer("Хотите сыграть еще раз?", reply_markup=builder.as_markup())
            await state.clear()
        else:
            result_text += f"\n💀 **ПОБЕДА ШПИОНА!**\nИгрок {most_voted} — обычный житель.\n"
            result_text += f"Настоящими шпионами были Игроки: {spy_text}!\n"
            result_text += f"Загаданное слово: **{word}**"
            await message.edit_text(result_text, parse_mode="Markdown")
            
            builder = InlineKeyboardBuilder()
            builder.button(text="🎮 Новая игра", callback_data="new_game")
            await message.answer("Хотите сыграть еще раз?", reply_markup=builder.as_markup())
            await state.clear()
    else:
        result_text += f"\n⚖️ **НИЧЬЯ!**\nГолоса распределились поровну. Никто не покинул игру.\n\nПродолжайте обсуждение!"
        await message.edit_text(result_text, reply_markup=get_game_controls_keyboard(), parse_mode="Markdown")
        
        # Возвращаем в состояние игры
        await state.set_state(GameStates.game_running)
        await message.answer(
            "Когда будете готовы проголосовать снова, используйте /vote"
        )

@dp.callback_query(F.data == "new_game")
async def new_game(callback: types.CallbackQuery, state: FSMContext):
    await cmd_start(callback.message, state)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
