import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback

# --- SOZLAMALAR ---
BOT_TOKEN = "8231289408:AAELWqzXnEsI4EUFLCJugsJwMJ9LmqIqE1M"
ADMIN_ID = 719139730
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- ISH VAQTLARI VA GRAFIK ---
# Sizning talabingiz bo'yicha shakllantirilgan vaqtlar ro'yxati
AVAILABLE_TIMES = [
    "14:30", "15:30", "16:30", "17:30", 
    "18:30-19:00 (Kechki ovqat)", # Bu vaqtni band qilib qo'yamiz
    "19:00", "20:00", "21:00", "22:00"
]

# --- MA'LUMOTLAR BAZASI ---
def init_db():
    conn = sqlite3.connect('barber_booking.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS bookings 
                      (user_id INTEGER, date TEXT, time TEXT, phone TEXT, name TEXT)''')
    conn.commit()
    conn.close()

def add_booking(uid, date, time, phone, name):
    conn = sqlite3.connect('barber_booking.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO bookings VALUES (?, ?, ?, ?, ?)", (uid, date, time, phone, name))
    conn.commit()
    conn.close()

def is_time_booked(date, time):
    conn = sqlite3.connect('barber_booking.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM bookings WHERE date=? AND time=?", (date, time))
    res = cursor.fetchone()
    conn.close()
    return res is not None

def get_all_users():
    conn = sqlite3.connect('barber_booking.db')
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT user_id FROM bookings")
    users = [row[0] for row in cursor.fetchall()]
    conn.close()
    return users

class BookingState(StatesGroup):
    waiting_date = State()
    waiting_time = State()
    waiting_contact = State()
    waiting_cancel_reason = State()

# --- KLAVIATURALAR ---
def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📋 NAVBAT OLISH")],
            [KeyboardButton(text="📊 BARCHA NAVBATLAR"), KeyboardButton(text="🧾 MENING NAVBATIM")],
            [KeyboardButton(text="🖼 NARXLAR"), KeyboardButton(text="📍 LOKATSIYA")]
        ], resize_keyboard=True
    )

def queue_filter_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Bugungi navbatlar", callback_data="filter_today")],
        [InlineKeyboardButton(text="🗓 Kelgusi navbatlar", callback_data="filter_future")],
        [InlineKeyboardButton(text="⬅️ ORQAGA", callback_data="cancel_action")]
    ])

def date_selection_menu():
    today = datetime.now().strftime("%Y-%m-%d")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Bugun", callback_data=f"date_{today}")],
        [InlineKeyboardButton(text="Ertaga", callback_data=f"date_{tomorrow}")],
        [InlineKeyboardButton(text="📅 Boshqa kun (Kalendar)", callback_data="open_calendar")],
        [InlineKeyboardButton(text="❌ BEKOR QILISH", callback_data="cancel_action")]
    ])

# --- ESLATMA FUNKSIYASI ---
async def send_reminder(uid, b_date, b_time):
    try:
        target = datetime.strptime(f"{b_date} {b_time}", "%Y-%m-%d %H:%M")
        reminder_time = target - timedelta(hours=1)
        wait_sec = (reminder_time - datetime.now()).total_seconds()
        if wait_sec > 0:
            await asyncio.sleep(wait_sec)
            await bot.send_message(uid, f"🔔 ESLATMA: Navbatingizga 1 soat qoldi!\nVaqt: {b_time}\nIltimos, kechikmang. 😊")
    except:
        pass

# --- HANDLERLAR ---

@dp.message(Command("start"))
async def start_handler(message: types.Message, state: FSMContext):
    await state.clear()
    init_db()
    await message.answer("✂️ JAM1K BARBER 🇺🇿\nAsosiy menyu:", reply_markup=main_menu())

@dp.message(F.text == "📋 NAVBAT OLISH")
async def start_booking(message: types.Message):
    await message.answer("Qaysi kun uchun navbat olmoqchisiz?", reply_markup=date_selection_menu())

@dp.message(F.text == "🖼 NARXLAR")
async def show_prices(message: types.Message):
    price_text = "💰 **Bizning narxlar:**\n\n🔸 Kattalar: 50 000\n🔸 Kichkinalar: 35 000\n🔸 Okantovka: 30 000\n🔸 Soch bo'yash: 30 000\n🔸 Niqob: 30 000"
    await message.answer(price_text, parse_mode="Markdown")

@dp.message(F.text == "📊 BARCHA NAVBATLAR")
async def show_filter_options(message: types.Message):
    await message.answer("Qaysi navbatlarni ko'rmoqchisiz?", reply_markup=queue_filter_menu())

@dp.callback_query(F.data.startswith("filter_"))
async def filter_queues(callback: types.CallbackQuery):
    mode = callback.data.split("_")[1]
    today_str = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect('barber_booking.db')
    cursor = conn.cursor()
    if mode == "today":
        cursor.execute("SELECT time FROM bookings WHERE date=? ORDER BY time ASC", (today_str,))
        title = "📅 Bugungi navbatlar"
    else:
        cursor.execute("SELECT date, time FROM bookings WHERE date>? ORDER BY date, time ASC", (today_str,))
        title = "🗓 Kelgusi navbatlar"
    res = cursor.fetchall()
    conn.close()
    
    if res:
        msg = f"**{title}:**\n\n"
        for r in res:
            msg += f"• {r[0]} | {r[1]}\n" if mode == "future" else f"• {r[0]} - Band\n"
        await callback.message.edit_text(msg, parse_mode="Markdown", reply_markup=queue_filter_menu())
    else:
        await callback.message.edit_text(f"{title} hozircha yo'q.", reply_markup=queue_filter_menu())

@dp.message(F.text == "🧾 MENING NAVBATIM")
async def my_booking(message: types.Message):
    uid = message.from_user.id
    conn = sqlite3.connect('barber_booking.db')
    cursor = conn.cursor()
    cursor.execute("SELECT date, time FROM bookings WHERE user_id=? ORDER BY date ASC, time ASC LIMIT 1", (uid,))
    res = cursor.fetchone()
    conn.close()
    
    if res:
        b_date, b_time = res[0], res[1]
        target = datetime.strptime(f"{b_date} {b_time}", "%Y-%m-%d %H:%M")
        diff = target - datetime.now()
        
        if diff.total_seconds() > 0:
            days = diff.days
            hours, rem = divmod(diff.seconds, 3600)
            mins, _ = divmod(rem, 60)
            time_left = f"{days} kun, {hours} soat, {mins} daqiqa" if days > 0 else f"{hours} soat, {mins} daqiqa"
            
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ NAVBATNI BEKOR QILISH", callback_data=f"cancel_booking_{b_date}_{b_time}")]])
            await message.answer(f"📅 Navbatingiz: {b_date} | {b_time}\n⏳ Qoldi: {time_left}", reply_markup=kb)
        else:
            await message.answer(f"✅ Sizning vaqtingiz keldi: {b_date} | {b_time}")
    else:
        await message.answer("Sizda faol navbat yo'q.")

@dp.callback_query(F.data.startswith("cancel_booking_"))
async def ask_cancel_reason(callback: types.CallbackQuery, state: FSMContext):
    data = callback.data.split("_")
    await state.update_data(c_date=data[2], c_time=data[3])
    await callback.message.answer("Iltimos, bekor qilish sababini yozing:")
    await state.set_state(BookingState.waiting_cancel_reason)
    await callback.answer()

@dp.message(BookingState.waiting_cancel_reason)
async def process_cancellation(message: types.Message, state: FSMContext):
    data = await state.get_data()
    b_date, b_time = data['c_date'], data['c_time']
    uid = message.from_user.id
    
    conn = sqlite3.connect('barber_booking.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM bookings WHERE user_id=? AND date=? AND time=?", (uid, b_date, b_time))
    conn.commit()
    conn.close()

    await message.answer("✅ Navbatingiz bekor qilindi.", reply_markup=main_menu())
    await bot.send_message(ADMIN_ID, f"🚫 BEKOR: {message.from_user.full_name}\nSana: {b_date} {b_time}\nSabab: {message.text}")
    
    all_users = get_all_users()
    for user in all_users:
        try:
            if user != uid:
                await bot.send_message(user, f"📢 BO'SH JOY!\n{b_date} soat {b_time} dagi navbat bekor qilindi!")
        except: pass
    await state.clear()

@dp.callback_query(F.data == "open_calendar")
async def open_cal(callback: types.CallbackQuery):
    await callback.message.edit_text("Sanani tanlang:", reply_markup=await SimpleCalendar().start_calendar())

@dp.callback_query(SimpleCalendarCallback.filter())
async def process_cal(callback: types.CallbackQuery, callback_data: SimpleCalendarCallback, state: FSMContext):
    selected, date = await SimpleCalendar().process_selection(callback, callback_data)
    if selected:
        date_str = date.strftime("%Y-%m-%d")
        await state.update_data(chosen_date=date_str)
        await show_times(callback.message, date_str)

async def show_times(message: types.Message, date_str):
    kb = []
    for t in AVAILABLE_TIMES:
        # Ovqatlanish vaqtini tugma sifatida chiqarish, lekin bosishni imkonsiz qilish
        if "Kechki ovqat" in t:
            kb.append([InlineKeyboardButton(text=f"🍱 {t}", callback_data="lunch_break")])
        elif not is_time_booked(date_str, t):
            kb.append([InlineKeyboardButton(text=t, callback_data=f"time_{t}")])
    kb.append([InlineKeyboardButton(text="⬅️ ORQAGA", callback_data="cancel_action")])
    await message.edit_text(f"📅 {date_str} bo'sh vaqtlar:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

@dp.callback_query(F.data == "lunch_break")
async def lunch_info(callback: types.CallbackQuery):
    await callback.answer("Bu vaqtda usta ovqatlanadi, iltimos boshqa vaqtni tanlang. 🍱", show_alert=True)

@dp.callback_query(F.data.startswith("date_"))
async def date_cb(callback: types.CallbackQuery, state: FSMContext):
    date_str = callback.data.split("_")[1]
    await state.update_data(chosen_date=date_str)
    await show_times(callback.message, date_str)

@dp.callback_query(F.data.startswith("time_"))
async def time_cb(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(chosen_time=callback.data.split("_")[1])
    await callback.message.delete()
    kb = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📱 Kontaktni ulashish", request_contact=True)], [KeyboardButton(text="⬅️ BEKOR QILISH")]], resize_keyboard=True)
    await callback.message.answer("📞 Kontaktingizni yuboring:", reply_markup=kb)
    await state.set_state(BookingState.waiting_contact)

@dp.message(BookingState.waiting_contact, F.contact)
async def final_booking(message: types.Message, state: FSMContext):
    data = await state.get_data()
    date, time = data['chosen_date'], data['chosen_time']
    add_booking(message.from_user.id, date, time, message.contact.phone_number, message.from_user.full_name)
    await message.answer(f"✅ Navbat olindi: {date} {time}", reply_markup=main_menu())
    await bot.send_message(ADMIN_ID, f"🆕 Navbat: {message.from_user.full_name}\nSana: {date} {time}")
    asyncio.create_task(send_reminder(message.from_user.id, date, time))
    await state.clear()

@dp.callback_query(F.data == "cancel_action")
async def cancel_action(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Amal bekor qilindi.")
    await callback.message.answer("Asosiy menyu:", reply_markup=main_menu())

@dp.message(F.text == "📍 LOKATSIYA")
async def loc(message: types.Message):
    await message.answer_location(latitude=40.854342, longitude=69.613434)
    await message.answer("📍 Aura Beauty Studio, Almalyk")

async def main():
    init_db()
    logging.basicConfig(level=logging.INFO)
    print("Barber bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass