import os
import telebot
from telebot import types
import requests

TOKEN = os.environ.get("TG_TOKEN", "ВСТАВЬТЕ_СЮДА_ТОКЕН_ЕСЛИ_НЕ_ЧЕРЕЗ_ПЕРЕМЕННЫЕ")
bot = telebot.TeleBot(TOKEN)

# База Unusual-предметов Dota 2 по героям
ITEMS_DB = {
    "Lycan": [
        "Unusual Claws of the Grey Ghost",
        "Unusual Mantle of the Grey Ghost",
        "Unusual Form of the Grey Ghost",
        "Unusual Shoulders of the Grey Ghost"
    ],
    "Pudge": [
        "Unusual Jolly Reaver's Hook",
        "Unusual Frosty Feast"
    ],
    "Juggernaut": [
        "Unusual Edge of the Lost Order",
        "Unusual Blade of the Wandering Demon"
    ],
    "Курьеры (Couriers)": [
        "Unusual Baby Roshan",
        "Unusual Cluckles the Brave",
        "Unusual Skip the Delivery Frog",
        "Unusual Hollow Jack"
    ]
}

EFFECTS = [
    "Snowdrift",
    "Frostbloom",
    "Trail of the Grey Ghost",
    "Ethereal Flame",
    "Bleak Hallucination",
    "Любой эффект (без фильтра)"
]

user_choice = {}
STEAM_API = "https://steamcommunity." + "com/market/listings/570/"
MARKET_API = "https://market." + "dota2.net/api/v2/prices/RUB.json"
MARKET_SEARCH = "https://market." + "dota2.net/?s=price&t=all&search="

@bot.message_handler(commands=["start"])
def start(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(hero, callback_data=f"hero|{hero}") for hero in ITEMS_DB.keys()]
    markup.add(*buttons)
    bot.send_message(message.chat.id, "🐺 Выберите героя или категорию Unusual-предметов:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("hero|"))
def select_hero(call):
    hero = call.data.split("|")[1]
    user_choice[call.message.chat.id] = {"hero": hero}
    markup = types.InlineKeyboardMarkup(row_width=1)
    buttons = [types.InlineKeyboardButton(item, callback_data=f"item|{idx}") for idx, item in enumerate(ITEMS_DB[hero])]
    buttons.append(types.InlineKeyboardButton("⬅️ Назад к героям", callback_data="back_heroes"))
    markup.add(*buttons)
    bot.edit_message_text(f"Герой: **{hero}**\nВыберите предмет:", call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "back_heroes")
def back_heroes(call):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(hero, callback_data=f"hero|{hero}") for hero in ITEMS_DB.keys()]
    markup.add(*buttons)
    bot.edit_message_text("🐺 Выберите героя или категорию Unusual-предметов:", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("item|"))
def select_item(call):
    chat_id = call.message.chat.id
    hero = user_choice.get(chat_id, {}).get("hero", "Lycan")
    item_idx = int(call.data.split("|")[1])
    item_name = ITEMS_DB[hero][item_idx]
    user_choice[chat_id]["item"] = item_name

    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(eff, callback_data=f"eff|{idx}") for idx, eff in enumerate(EFFECTS)]
    markup.add(*buttons)
    bot.edit_message_text(f"Предмет: **{item_name}**\nВыберите эффект:", chat_id, call.message.message_id, parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("eff|"))
def check_price(call):
    chat_id = call.message.chat.id
    item_name = user_choice.get(chat_id, {}).get("item", "Unusual Claws of the Grey Ghost")
    eff_idx = int(call.data.split("|")[1])
    effect = EFFECTS[eff_idx]

    bot.edit_message_text(f"🔎 Проверяю цены в Steam и Market.Dota2.net для:\n**{item_name}** ({effect})...", chat_id, call.message.message_id, parse_mode="Markdown")

    encoded_name = requests.utils.quote(item_name)
    
    # 1. Проверка Steam
    render_url = f"{STEAM_API}{encoded_name}/render/"
    params = {"start": 0, "count": 10, "currency": 5, "language": "russian"}
    if not effect.startswith("Любой"):
        params["query"] = effect
        params["filter"] = effect
        steam_link = f"{STEAM_API}{encoded_name}?filter={requests.utils.quote(effect)}"
    else:
        steam_link = f"{STEAM_API}{encoded_name}"

    steam_res = "❌ Нет в наличии (или лимит запросов)"
    try:
        resp = requests.get(render_url, params=params, headers={"User-Agent": "Mozilla/5.0"}, timeout=12).json()
        prices = [
            (lot["converted_price"] + lot["converted_fee"]) / 100.0
            for lot in resp.get("listinginfo", {}).values()
            if "converted_price" in lot and "converted_fee" in lot
        ]
        if prices:
            steam_res = f"от **{min(prices):.2f} ₽** (лотов: {len(prices)})"
    except Exception:
        pass

    # 2. Проверка Market.Dota2.net
    market_link = f"{MARKET_SEARCH}{encoded_name}"
    market_res = "❌ Не найдено в прайсе"
    try:
        m_resp = requests.get(MARKET_API, timeout=12).json()
        if m_resp.get("success"):
            m_prices = [
                float(i["price"]) for i in m_resp.get("items", [])
                if i.get("market_hash_name") == item_name
            ]
            if m_prices:
                market_res = f"от **{min(m_prices):.2f} ₽** (любой эффект)"
    except Exception:
        pass

    text = (
        f"📊 **Результаты поиска**\n"
        f"Предмет: **{item_name}**\n"
        f"Эффект: **{effect}**\n\n"
        f"🔹 **Steam:** {steam_res}\n"
        f"🔗 [Открыть в Steam]({steam_link})\n\n"
        f"🔸 **Market.Dota2.net:** {market_res}\n"
        f"🔗 [Открыть на Market]({market_link})"
    )

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔄 Искать другой предмет", callback_data="back_heroes"))
    bot.send_message(chat_id, text, parse_mode="Markdown", disable_web_page_preview=True, reply_markup=markup)

if __name__ == "__main__":
    print("Бот запущен на Amvera...")
    bot.infinity_polling()
