import telebot
from telebot import types
import json
import time
import threading

# === ТВОИ ДАННЫЕ ===
TOKEN = '7705033150:AAH9r3bV9X8l9x5v3n8k2j6h4g2d1f9e8c7b'  # ← Если у тебя другой — замени!
CHANNEL_ID = '@TvoyAvaKanal'           # ← твой канал
ADMIN_ID = 1965596636                  # ← ТВОЙ ID
YOOMONEY_WALLET = '4100119402646391'   # ← ТВОЙ ЮMoney

bot = telebot.TeleBot(TOKEN)

# === БАЗА ДАННЫХ ===
users = {}      # {user_id: {'cart': [], 'paid': False, 'order_id': None}}
orders = {}     # {order_id: {'user_id': , 'items': [], 'paid': False, 'chat': []}}

# === ТОВАРЫ ===
products = {
    'ava_300': {'name': 'Аватарка', 'price': 300},
    'pack_700': {'name': 'Пак 3 авы', 'price': 700},
    'custom_500': {'name': 'Кастом (твоя идея)', 'price': 500}
}

# === Проверка подписки ===
def is_subscribed(user_id):
    try:
        status = bot.get_chat_member(CHANNEL_ID, user_id).status
        return status in ['member', 'administrator', 'creator']
    except:
        return False

# === Генерация ID заказа ===
def generate_order_id():
    return str(int(time.time() * 1000))[-6:]

# === Главное меню ===
def main_menu():
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("Корзина", callback_data="cart"))
    markup.add(types.InlineKeyboardButton("Товары", callback_data="products"))
    return markup

# === Старт ===
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    if user_id not in users:
        users[user_id] = {'cart': [], 'paid': False, 'order_id': None}
    
    if not is_subscribed(user_id):
        markup = types.InlineKeyboardMarkup()
        btn = types.InlineKeyboardButton("Подписаться", url=f"https://t.me/{CHANNEL_ID.replace('@', '')}")
        markup.add(btn)
        bot.send_message(message.chat.id, "Подпишись на @TvoyAvaKanal, чтобы заказать!", reply_markup=markup)
        return
    
    bot.send_message(message.chat.id, 
        "Привет! Выбери аватарку и оформи заказ.\nПосле оплаты — мастер свяжется.", 
        reply_markup=main_menu())

# === Товары ===
@bot.callback_query_handler(func=lambda call: call.data == 'products')
def show_products(call):
    if not is_subscribed(call.from_user.id):
        bot.answer_callback_query(call.id, "Подпишись на канал!")
        return
    
    markup = types.InlineKeyboardMarkup()
    for pid, p in products.items():
        markup.add(types.InlineKeyboardButton(f"{p['name']} — {p['price']} ₽", callback_data=f"add_{pid}"))
    markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))
    bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                          text="Выбери товар:", reply_markup=markup)

# === Добавить в корзину ===
@bot.callback_query_handler(func=lambda call: call.data.startswith('add_'))
def add_to_cart(call):
    user_id = call.from_user.id
    product_id = call.data.split('_')[1]
    users[user_id]['cart'].append(product_id)
    bot.answer_callback_query(call.id, f"Добавлено: {products[product_id]['name']}")

# === Корзина ===
@bot.callback_query_handler(func=lambda call: call.data == 'cart')
def show_cart(call):
    user_id = call.from_user.id
    cart = users[user_id]['cart']
    if not cart:
        bot.answer_callback_query(call.id, "Корзина пуста")
        return
    
    total = sum(products[p]['price'] for p in cart)
    text = "Твоя корзина:\n"
    for p in cart:
        text += f"• {products[p]['name']} — {products[p]['price']} ₽\n"
    text += f"\nИтого: {total} ₽"
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("Оплатить", callback_data="pay"))
    markup.add(types.InlineKeyboardButton("Очистить", callback_data="clear_cart"))
    markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))
    
    bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                          text=text, reply_markup=markup)

# === Очистить корзину ===
@bot.callback_query_handler(func=lambda call: call.data == 'clear_cart')
def clear_cart(call):
    users[call.from_user.id]['cart'] = []
    bot.answer_callback_query(call.id, "Корзина очищена")

# === Оплата ===
@bot.callback_query_handler(func=lambda call: call.data == 'pay')
def pay_order(call):
    user_id = call.from_user.id
    cart = users[user_id]['cart']
    total = sum(products[p]['price'] for p in cart)
    
    order_id = generate_order_id()
    users[user_id]['order_id'] = order_id
    orders[order_id] = {
        'user_id': user_id,
        'items': cart[:],
        'paid': False,
        'chat': []
    }
    
    markup = types.InlineKeyboardMarkup()
    pay_url = f"https://yoomoney.ru/to/{YOOMONEY_WALLET}/{total}"
    markup.add(types.InlineKeyboardButton(f"Оплатить {total} ₽", url=pay_url))
    
    bot.send_message(call.message.chat.id, 
        f"Заказ #{order_id}\nСумма: {total} ₽\nОплати по кнопке. После — мастер свяжется!",
        reply_markup=markup)

# === Ручное подтверждение оплаты (только ты) ===
@bot.message_handler(commands=['paid'])
def admin_paid(message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        order_id = message.text.split()[1]
        if order_id in orders and not orders[order_id]['paid']:
            orders[order_id]['paid'] = True
            user_id = orders[order_id]['user_id']
            bot.send_message(user_id, "Оплата получена! Мастер свяжется через 1-2 часа, в зависимости от того спит или нет.")
            bot.send_message(ADMIN_ID, f"Заказ #{order_id} оплачен! Напиши: /reply {order_id} Привет!")
    except:
        bot.send_message(ADMIN_ID, "Использование: /paid 123456")

# === Ответ клиенту через бота ===
@bot.message_handler(commands=['reply'])
def reply_to_user(message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        _, order_id, *text = message.text.split()
        text = ' '.join(text)
        if order_id in orders and orders[order_id]['paid']:
            user_id = orders[order_id]['user_id']
            bot.send_message(user_id, f"Мастер: {text}")
            orders[order_id]['chat'].append(f"Ты: {text}")
            bot.send_message(ADMIN_ID, f"Отправлено клиенту #{order_id}")
        else:
            bot.send_message(ADMIN_ID, "Заказ не найден или не оплачен")
    except:
        bot.send_message(ADMIN_ID, "Использование: /reply 123456 Привет!")

# === Админ-панель ===
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id != ADMIN_ID:
        return
    text = "АДМИН-ПАНЕЛЬ\n\nАктивные заказы:\n"
    for oid, o in orders.items():
        status = "ОПЛАЧЕН" if o['paid'] else "Ждёт оплату"
        text += f"• #{oid} — {status}\n"
    text += "\nКоманды:\n/paid 123456 — подтвердить\n/reply 123456 текст — написать"
    bot.send_message(ADMIN_ID, text)

# === Запуск ===
print("Бот запущен...")
bot.polling(none_stop=True)