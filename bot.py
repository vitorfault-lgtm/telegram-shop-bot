import os
import random
import sqlite3
import string
import qrcode
from io import BytesIO
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, BotCommand
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    filters, ContextTypes, ConversationHandler
)

# ================= CONFIGURATION =================
TOKEN = "9065732707:AAELaBiQkpbHt_dRuwosxXIbMjFW5sa3hbs"
DEFAULT_UPI_ID = "bharatpe.8y0l1s2n7z76332@fbpe"
ADMIN_ID = 6516079642
CUSTOM_QR_PATH = "custom_qr.png"

SETUP_PROCESS_URL = "https://youtu.be/H0xIgqhs7QU?si=jUIGB7fUWvDP86fc"
CUSTOMER_PROOF_URL = "https://t.me/VITORFAULT/154?single"

# Conversation States
(
    AWAITING_COUPON,
    AWAITING_KEY_ADD,
    AWAITING_COUPON_ADD,
    AWAITING_BLOCK_USER,
    AWAITING_PRODUCT_ADD,
    AWAITING_PRICE_EDIT,
    AWAITING_NEW_UPI,
    AWAITING_NEW_QR,
    AWAITING_BINANCE_LINK,
    AWAITING_MANUAL_SEND,
) = range(1, 11)

# Default Categories & Products structure (With USD $)
DEFAULT_PRODUCTS = {
    "💎 Fluorite Keys": [
        ("7 DAY KEY | 900 INR | 9$", "Fluorite 7 Day Key", 900),
        ("1 MONTH KEY | 1500 INR | 15$", "Fluorite 1 Month Key", 1500)
    ],
    "🤖 Android Keys": [
        ("7 DAY KEY | 600 INR | 6$", "Android 7 Day Key", 600),
        ("1 MONTH KEY | 1000 INR | 10$", "Android 1 Month Key", 1000),
        ("FULL SEASON KEY | 2000 INR | 20$", "Android Full Season Key", 2000)
    ],
    "📱 Full iOS Panel": [
        ("FULL IOS PANEL | 3000 INR | 30$", "Full iOS Panel", 3000)
    ],
    "🛠️ Full Android Panel": [
        ("FULL ANDROID PANEL | 2000 INR | 20$", "Full Android Panel", 2000)
    ],
    "📦 GBox": [
        ("GBOX 6 MONTH | 1000 INR | 10$", "GBox 6 Month", 1000),
        ("GBOX 1 YEAR | 1500 INR | 15$", "GBox 1 Year", 1500)
    ],
    "✍️ Fluorite Magic": [
        ("1 day | 300 INR | 3$", "Fluorite Magic 1 day", 300),
        ("7 day | 850 INR | 9$", "Fluorite Magic 7 day", 850),
        ("1 mon | 1500 INR | 15$", "Fluorite Magic 1 mon", 1500)
    ],
    "🔑 Fluorite Proxy": [
        ("1 day | 200 INR | 2$", "Fluorite Proxy 1 day", 200),
        ("7 day | 550 INR | 6$", "Fluorite Proxy 7 day", 550),
        ("1 mon | 1200 INR | 12$", "Fluorite Proxy 1 mon", 1200)
    ],
    "🌐 Fluorite External": [
        ("1 day | 300 INR | 3$", "Fluorite External 1 day", 300),
        ("7 day | 750 INR | 8$", "Fluorite External 7 day", 750),
        ("1 mon | 1400 INR | 15$", "Fluorite External 1 mon", 1400)
    ]
}

# ================= DATABASE SETUP =================
def init_db():
    conn = sqlite3.connect("shop_data.db")
    cursor = conn.cursor()

    cursor.execute('''CREATE TABLE IF NOT EXISTS keys (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        key_code TEXT UNIQUE,
                        status TEXT DEFAULT 'AVAILABLE'
                    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS coupons (
                        code TEXT PRIMARY KEY,
                        discount INT
                    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS blocked_users (
                        user_id TEXT PRIMARY KEY
                    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS orders (
                        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INT,
                        item TEXT,
                        amount INT,
                        status TEXT
                    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS products (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        category TEXT,
                        btn_label TEXT,
                        item_name TEXT,
                        price INT
                    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS settings (
                        key TEXT PRIMARY KEY,
                        value TEXT
                    )''')

    cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('upi_id', ?)", (DEFAULT_UPI_ID,))

    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] == 0:
        for cat, items in DEFAULT_PRODUCTS.items():
            for label, item_name, price in items:
                cursor.execute(
                    "INSERT INTO products (category, btn_label, item_name, price) VALUES (?, ?, ?, ?)",
                    (cat, label, item_name, price)
                )
    else:
        cursor.execute("UPDATE products SET category='✍️ Fluorite Magic' WHERE category='✍️ Esign'")
        cursor.execute("UPDATE products SET category='🔑 Fluorite Proxy' WHERE category='🔑 Monite Key'")

        # Replace old Esign items under Fluorite Magic with the new 1 day / 7 day / 1 mon items
        cursor.execute("DELETE FROM products WHERE category='✍️ Fluorite Magic' AND lower(item_name) LIKE '%esign%'")
        cursor.execute("SELECT COUNT(*) FROM products WHERE category='✍️ Fluorite Magic'")
        if cursor.fetchone()[0] == 0:
            for label, item_name, price in DEFAULT_PRODUCTS["✍️ Fluorite Magic"]:
                cursor.execute(
                    "INSERT INTO products (category, btn_label, item_name, price) VALUES (?, ?, ?, ?)",
                    ("✍️ Fluorite Magic", label, item_name, price)
                )

        for cat in ["🔑 Fluorite Proxy", "🌐 Fluorite External"]:
            cursor.execute("SELECT COUNT(*) FROM products WHERE category=?", (cat,))
            if cursor.fetchone()[0] == 0:
                for label, item_name, price in DEFAULT_PRODUCTS[cat]:
                    cursor.execute(
                        "INSERT INTO products (category, btn_label, item_name, price) VALUES (?, ?, ?, ?)",
                        (cat, label, item_name, price)
                    )

    default_coupons = [
        ("IOSKEY300D", 300), ("KEYS200D", 200),
        ("VIPOFF500D", 500), ("PROMO100D", 100), ("SAVE400D", 400)
    ]
    for code, disc in default_coupons:
        cursor.execute("INSERT OR IGNORE INTO coupons VALUES (?, ?)", (code, disc))

    sample_keys = [
        "HGK38YLSF8FN0LIA", "PLM92KSHA71629AL", "OQI1827364510PLA", "ZXM9821736451290",
        "QWE1234567890RTY", "UIO0987654321PAS", "DFG6543210987JKL", "CVB7890123456MNO"
    ]
    for k in sample_keys:
        cursor.execute("INSERT OR IGNORE INTO keys (key_code) VALUES (?)", (k,))

    conn.commit()
    conn.close()

init_db()

# Settings Helpers
def get_current_upi():
    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key='upi_id'")
    row = c.fetchone()
    conn.close()
    return row[0] if row else DEFAULT_UPI_ID

def set_current_upi(new_upi):
    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('upi_id', ?)", (new_upi,))
    conn.commit()
    conn.close()

# DB Helpers
def get_categories_from_db():
    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("SELECT DISTINCT category FROM products")
    rows = c.fetchall()
    conn.close()
    return [r[0] for r in rows]

def get_products_by_category(category):
    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("SELECT id, btn_label, item_name, price FROM products WHERE category=?", (category,))
    rows = c.fetchall()
    conn.close()
    return rows

def generate_random_key(length=16):
    chars = string.ascii_uppercase + string.digits
    return "".join(random.choices(chars, k=length))

def get_duration_heading(item_name):
    lower = (item_name or "").lower()
    if "1 day" in lower:
        return "1 Day key"
    if "7 day" in lower:
        return "7 Day key"
    if "1 mon" in lower or "1 month" in lower or "31 day" in lower:
        return "1 Mon key"
    return "1 Day key"

def build_normal_order_admin_kb(order_id, user_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Approve Order", callback_data=f"appr_{order_id}_{user_id}", api_kwargs={"style": "primary"}),
            InlineKeyboardButton("❌ Reject Order", callback_data=f"rejc_{order_id}_{user_id}", api_kwargs={"style": "danger"})
        ],
        [
            InlineKeyboardButton("✍️ Type and Send", callback_data=f"typesend_{order_id}_{user_id}", api_kwargs={"style": "primary"})
        ]
    ])

def esc(text):
    if not text:
        return ""
    return str(text).replace('_', '\\_').replace('*', '\\*').replace('`', '\\`')

# ================= KEYBOARDS WITH ALL BLUE & CANCEL RED =================
def get_user_menu():
    kb = [
        [
            KeyboardButton("💎 Fluorite Keys", style="primary"),
            KeyboardButton("🤖 Android Keys", style="primary")
        ],
        [
            KeyboardButton("📱 Full iOS Panel", style="primary"),
            KeyboardButton("🛠️ Full Android Panel", style="primary")
        ],
        [
            KeyboardButton("📦 GBox", style="primary"),
            KeyboardButton("✍️ Fluorite Magic", style="primary")
        ],
        [
            KeyboardButton("🔑 Fluorite Proxy", style="primary"),
            KeyboardButton("🌐 Fluorite External", style="primary")
        ],
        [
            KeyboardButton("👤 Profile", style="success"),
            KeyboardButton("📜 My Orders", style="success")
        ]
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)

def get_admin_menu():
    kb = [
        [
            KeyboardButton("📦 Manage Products", style="primary"),
            KeyboardButton("📋 Orders", style="success")
        ],
        [
            KeyboardButton("🏷️ Discount Coupon", style="primary"),
            KeyboardButton("💳 Payment Method", style="primary")
        ],
        [
            KeyboardButton("🚫 Block User", style="danger"),
            KeyboardButton("❌ Exit Admin", style="danger")
        ]
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)

def get_payment_buttons():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎟️ Apply Discount Coupon", callback_data="prompt_coupon", api_kwargs={"style": "primary"})],
        [InlineKeyboardButton("📤 Upload Payment Screenshot", callback_data="prompt_upload_ss", api_kwargs={"style": "primary"})],
        [InlineKeyboardButton("🪙 Pay in Binance USDT", callback_data="req_binance_pay", api_kwargs={"style": "primary"})],
        [InlineKeyboardButton("🔙 Back to Main Menu", callback_data="close_payment", api_kwargs={"style": "primary"})],
        [InlineKeyboardButton("❌ Cancel Order", callback_data="cancel_order", api_kwargs={"style": "danger"})]
    ])

def get_single_cancel_button():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("❌ Cancel Order", callback_data="cancel_order", api_kwargs={"style": "danger"})]
    ])

# ================= COMMAND / START & MENU COMMANDS =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)

    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("SELECT user_id FROM blocked_users WHERE user_id=?", (user_id,))
    if c.fetchone():
        conn.close()
        await update.message.reply_text("🚫 **You are blocked from using this bot.**", parse_mode="Markdown")
        return
    conn.close()

    if update.effective_user.id == ADMIN_ID:
        await update.message.reply_text("⚡ **Welcome Admin!** Select option from panel:", reply_markup=get_admin_menu())
    else:
        await update.message.reply_text("✨ **Welcome to the Shop!** Choose a product category below:", reply_markup=get_user_menu())

async def setup_process_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(SETUP_PROCESS_URL)

async def customer_proof_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(CUSTOMER_PROOF_URL)

# ================= PHOTO SCREENSHOT FORWARDING =================
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    item_name = context.user_data.get('last_item', 'Fluorite 7 Day Key')
    amount = context.user_data.get('discounted_amount', context.user_data.get('last_amount', 900))

    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("INSERT INTO orders (user_id, item, amount, status) VALUES (?, ?, ?, ?)", (user.id, item_name, amount, "PENDING"))
    order_id = c.lastrowid
    conn.commit()
    conn.close()

    await update.message.reply_text(
        "⏳ **Payment Screenshot Received!**\n\nPlease wait up to **10 minutes** while admin verifies your payment.",
        parse_mode="Markdown"
    )

    admin_btn = build_normal_order_admin_kb(order_id, user.id)

    username_str = f"(@{esc(user.username)})" if user.username else ""
    full_name = esc(user.first_name)
    if user.last_name:
        full_name += f" {esc(user.last_name)}"

    admin_caption = (
        f"🔔 **Incoming Store Purchase Request!**\n\n"
        f"👤 **Client:** {full_name} {username_str}\n"
        f"🆔 **User ID:** `{user.id}`\n"
        f"📦 **Product:** {esc(item_name)}\n"
        f"💰 **Transferred:** {amount} INR"
    )

    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=update.message.photo[-1].file_id,
        caption=admin_caption,
        parse_mode="Markdown",
        reply_markup=admin_btn
    )

# ================= TEXT HANDLER =================
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()

    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("SELECT user_id FROM blocked_users WHERE user_id=?", (str(user_id),))
    if c.fetchone():
        conn.close()
        await update.message.reply_text("🚫 **You are blocked.**")
        return
    conn.close()

    # Admin Menu Options
    if user_id == ADMIN_ID:
        if text == "📦 Manage Products":
            categories = get_categories_from_db()
            kb = []
            for cat in categories:
                kb.append([InlineKeyboardButton(f"📁 {cat}", callback_data=f"admcat_{cat}", api_kwargs={"style": "primary"})])

            kb.append([
                InlineKeyboardButton("➕ Add Key Stock", callback_data="admin_add_key", api_kwargs={"style": "primary"}),
                InlineKeyboardButton("➖ Remove Key Stock", callback_data="admin_rem_key", api_kwargs={"style": "danger"})
            ])
            await update.message.reply_text("📦 **Manage Product Categories & Price List:**\n\nSelect a category to edit prices or add new products:", reply_markup=InlineKeyboardMarkup(kb))
            return

        elif text == "📋 Orders":
            conn = sqlite3.connect("shop_data.db")
            c = conn.cursor()
            c.execute("SELECT order_id, user_id, item, amount, status FROM orders WHERE status='PENDING' ORDER BY order_id DESC LIMIT 5")
            rows = c.fetchall()
            conn.close()

            if not rows:
                await update.message.reply_text("📋 No pending orders right now.", parse_mode="Markdown")
                return

            for r in rows:
                ord_id, u_id, item, amt, st = r
                admin_btn = build_normal_order_admin_kb(ord_id, u_id)
                msg = (
                    f"📋 **Order #{ord_id}**\n\n"
                    f"👤 **User ID:** `{u_id}`\n"
                    f"📦 **Product:** {esc(item)}\n"
                    f"💰 **Transferred:** {amt} INR\n"
                    f"Status: **{st}**"
                )
                await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=admin_btn)
            return

        elif text == "🏷️ Discount Coupon":
            kb = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("➕ Add Coupon", callback_data="admin_add_coupon", api_kwargs={"style": "primary"}),
                    InlineKeyboardButton("➖ Remove Coupon", callback_data="admin_rem_coupon", api_kwargs={"style": "danger"})
                ]
            ])
            await update.message.reply_text("🏷️ **Manage Discount Coupons:**", reply_markup=kb)
            return

        elif text == "💳 Payment Method":
            kb = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("✏️ Edit UPI ID", callback_data="admin_edit_upi", api_kwargs={"style": "primary"}),
                    InlineKeyboardButton("🖼️ Change QR", callback_data="admin_change_qr", api_kwargs={"style": "primary"})
                ]
            ])
            current_upi = get_current_upi()
            await update.message.reply_text(f"💳 **Payment Method Configuration:**\n\nCurrent UPI ID: `{current_upi}`", parse_mode="Markdown", reply_markup=kb)
            return

        elif text == "🚫 Block User":
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("🛑 Enter User ID/Username to Block", callback_data="admin_block_prompt", api_kwargs={"style": "danger"})]])
            await update.message.reply_text("🚫 **Block User Panel:**", reply_markup=kb)
            return

        elif text == "❌ Exit Admin":
            await update.message.reply_text("Returned to User Menu.", reply_markup=get_user_menu())
            return

    # Customer Options
    categories = get_categories_from_db()

    if text in categories:
        products = get_products_by_category(text)
        kb = []
        for p_id, btn_label, item_name, price in products:
            cb_data = f"pay_{item_name}_{price}"
            kb.append([InlineKeyboardButton(btn_label, callback_data=cb_data, api_kwargs={"style": "primary"})])

        await update.message.reply_text(f"Select option for {text}:", reply_markup=InlineKeyboardMarkup(kb))

    elif text == "👤 Profile":
        user = update.effective_user
        profile_text = f"👤 **User Profile Info**\n\n• **Name:** {esc(user.first_name)}\n• **Username:** @{esc(user.username) if user.username else 'N/A'}\n• **User ID:** `{user.id}`"
        await update.message.reply_text(profile_text, parse_mode="Markdown")

    elif text == "📜 My Orders":
        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("SELECT order_id, item, amount, status FROM orders WHERE user_id=? ORDER BY order_id DESC LIMIT 5", (user_id,))
        rows = c.fetchall()
        conn.close()

        back_kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Main Menu", callback_data="close_payment", api_kwargs={"style": "primary"})]])

        if not rows:
            await update.message.reply_text("📜 **Your Order History**\n\nYou haven't placed any orders yet!", parse_mode="Markdown", reply_markup=back_kb)
            return

        orders_msg = "📜 **Your Recent Purchase History:**\n\n"
        for r in rows:
            ord_id, item, amt, status = r
            status_icon = "🟢" if status == "APPROVED" else ("🔴" if status == "REJECTED" else "⏳")
            orders_msg += (
                f"🆔 **Order ID:** #{ord_id}\n"
                f"📦 **Product:** {esc(item)}\n"
                f"💰 **Amount Paid:** ₹{amt}\n"
                f"📌 **Status:** {status_icon} `{status}`\n"
                f"-----------------------------------\n"
            )

        await update.message.reply_text(orders_msg, parse_mode="Markdown", reply_markup=back_kb)

# ================= BUTTON CALLBACK ROUTER =================
async def button_tap(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data

    if data == "close_payment":
        await query.answer("Returned to Main Menu")
        try:
            await query.message.delete()
        except:
            pass

    elif data == "cancel_order":
        await query.answer("Order Cancelled")
        menu_kb = InlineKeyboardMarkup([[InlineKeyboardButton("🏠 Main Menu", callback_data="close_payment", api_kwargs={"style": "primary"})]])
        cancel_text = "❌ **Order cancelled successfully.** Please press main menu to back to the menu."
        try:
            await query.message.delete()
        except:
            pass
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=cancel_text,
            parse_mode="Markdown",
            reply_markup=menu_kb
        )

    elif data.startswith("copykey_"):
        k_code = data.split("_", 1)[1]
        await query.answer(f"Key: {k_code}", show_alert=True)

    elif data == "prompt_upload_ss":
        await query.answer()
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Main Menu", callback_data="close_payment", api_kwargs={"style": "primary"})]])
        await query.message.reply_text("📸 **Please share the payment screenshot in the chat now:**", parse_mode="Markdown", reply_markup=kb)

    elif data == "prompt_coupon":
        await query.answer()
        await query.message.reply_text("🏷️ **Please enter your discount coupon code in chat:**", parse_mode="Markdown")
        return AWAITING_COUPON

    elif data == "show_updated_payment":
        await query.answer()
        item_name = context.user_data.get('last_item', 'Product')
        amount = context.user_data.get('discounted_amount', context.user_data.get('last_amount', 0))
        discount = context.user_data.get('discount_saved', 0)
        await send_payment_qr(query.message.chat_id, context, item_name, amount, query.message, discount_applied=discount)

    elif data.startswith("pay_"):
        await query.answer()
        _, rest = data.split("_", 1)
        item_name, amount = rest.rsplit("_", 1)
        context.user_data['last_item'] = item_name
        context.user_data['last_amount'] = int(amount)
        context.user_data['discounted_amount'] = int(amount)
        context.user_data['discount_saved'] = 0
        await send_payment_qr(query.message.chat_id, context, item_name, int(amount), query.message)

    # BINANCE USDT PAYMENT LINK REQUEST
    elif data == "req_binance_pay":
        await query.answer()
        user = query.from_user
        item_name = context.user_data.get('last_item', 'Product')
        amount = context.user_data.get('discounted_amount', context.user_data.get('last_amount', 0))
        usd_amount = max(1, amount // 100)

        await query.message.reply_text("please wait for 10 min while we are generating the binance payment link for you")

        admin_btn = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("🔗 Generate & Send PAYMENT LINK", callback_data=f"genbinlink_{user.id}", api_kwargs={"style": "primary"}),
                InlineKeyboardButton("❌ REJECT ORDER", callback_data=f"binrej_{user.id}", api_kwargs={"style": "danger"})
            ]
        ])

        username_str = f"(@{esc(user.username)})" if user.username else ""
        full_name = esc(user.first_name)
        if user.last_name:
            full_name += f" {esc(user.last_name)}"

        admin_notice = (
            f"⚡ **Binance USDT Payment Request!**\n\n"
            f"👤 **User:** {full_name} {username_str}\n"
            f"🆔 **User ID:** `{user.id}`\n"
            f"📦 **Product:** {esc(item_name)}\n"
            f"💰 **Amount:** {amount} INR (~${usd_amount} USDT)"
        )

        await context.bot.send_message(chat_id=ADMIN_ID, text=admin_notice, parse_mode="Markdown", reply_markup=admin_btn)

    elif data.startswith("genbinlink_"):
        await query.answer()
        target_uid = data.split("_")[1]
        context.user_data['target_binance_uid'] = target_uid
        await query.message.reply_text("plz paste your generate link here in the chat")
        return AWAITING_BINANCE_LINK

    elif data.startswith("binrej_"):
        await query.answer("Order Rejected")
        target_uid = data.split("_")[1]

        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Main Menu", callback_data="close_payment", api_kwargs={"style": "primary"})]])
        rejection_text = "sorry we couldn't process your payment right now plz tryagain later"

        await context.bot.send_message(chat_id=int(target_uid), text=rejection_text, reply_markup=kb)
        await query.edit_message_text(f"{query.message.text}\n\n🔴 **REJECTED BY ADMIN**")

    # ADMIN PAYMENT METHOD EDIT CALLBACKS
    elif data == "admin_edit_upi":
        await query.answer()
        await query.message.reply_text("plz enter YOUR NEW UPI ID IN THE CHAT")
        return AWAITING_NEW_UPI

    elif data == "admin_change_qr":
        await query.answer()
        await query.message.reply_text("PLEASE UPLOAD YOUR NEW QR IN THE CHAT")
        return AWAITING_NEW_QR

    # ADMIN PRODUCT CATEGORY SELECTION
    elif data.startswith("admcat_"):
        await query.answer()
        category = data.split("_", 1)[1]
        products = get_products_by_category(category)

        msg = f"📂 **Category:** `{category}`\n\n**Current Products & Prices:**\n"
        for _, btn_label, _, price in products:
            msg += f"• {btn_label}\n"

        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✏️ Edit Prices", callback_data=f"admeditp_{category}", api_kwargs={"style": "primary"}),
                InlineKeyboardButton("➕ Add Product", callback_data=f"admaddp_{category}", api_kwargs={"style": "primary"})
            ]
        ])
        await query.message.reply_text(msg, parse_mode="Markdown", reply_markup=kb)

    elif data.startswith("admaddp_"):
        await query.answer()
        category = data.split("_", 1)[1]
        context.user_data['target_category'] = category
        await query.message.reply_text(
            f"➕ **Add Product in `{category}`**\n\n"
            f"Please enter your product with price in the chat now:\n"
            f"*(Example: `1 DAY KEY | 150 INR`)*",
            parse_mode="Markdown"
        )
        return AWAITING_PRODUCT_ADD

    elif data.startswith("admeditp_"):
        await query.answer()
        category = data.split("_", 1)[1]
        products = get_products_by_category(category)

        kb = []
        for p_id, btn_label, _, _ in products:
            kb.append([InlineKeyboardButton(f"✏️ {btn_label}", callback_data=f"selpedit_{p_id}", api_kwargs={"style": "primary"})])

        await query.message.reply_text("Select product to edit price:", reply_markup=InlineKeyboardMarkup(kb))

    elif data.startswith("selpedit_"):
        await query.answer()
        p_id = data.split("_")[1]
        context.user_data['target_pid'] = p_id
        await query.message.reply_text("✏️ **Please enter the new price (INR) for this product:**", parse_mode="Markdown")
        return AWAITING_PRICE_EDIT

    # TYPE AND SEND MANUAL MESSAGE TO CUSTOMER
    elif data.startswith("typesend_"):
        await query.answer()
        _, order_id, user_id = data.split("_")
        context.user_data['typesend_order_id'] = order_id
        context.user_data['typesend_user_id'] = int(user_id)
        await query.message.reply_text(
            f"✍️ **Type & Send Message for Order #{order_id}**\n\nJo bhi aap abhi likh kar bhejenge, wo direct customer (`{user_id}`) ke paas send ho jayega:",
            parse_mode="Markdown"
        )
        return AWAITING_MANUAL_SEND

    # APPROVE BUTTON ACTION (16-CHAR RANDOM KEY + DURATION FORMAT + TAP TO COPY)
    elif data.startswith("appr_"):
        _, order_id, user_id = data.split("_")

        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("SELECT item FROM orders WHERE order_id=?", (order_id,))
        ord_row = c.fetchone()
        item_name = ord_row[0] if ord_row else "1 day"

        key_code = generate_random_key(16)
        duration_heading = get_duration_heading(item_name)

        c.execute("INSERT OR IGNORE INTO keys (key_code, status) VALUES (?, 'SOLD')", (key_code,))
        c.execute("UPDATE orders SET status='APPROVED' WHERE order_id=?", (order_id,))
        conn.commit()
        conn.close()

        await query.answer(text="Order Approved & Random Key Sent!", show_alert=True)

        delivery_msg = (
            f"{duration_heading} 🔑\n"
            f"`{key_code}`\n\n"
            f"Thanks For Shopping ❤️\n"
            f"Vitor Fault"
        )
        delivery_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📋 Tap Keys to copy", callback_data=f"copykey_{key_code}", api_kwargs={"style": "primary"})]
        ])
        await context.bot.send_message(chat_id=int(user_id), text=delivery_msg, parse_mode="Markdown", reply_markup=delivery_kb)

        if query.message.caption is not None:
            updated_caption = f"{query.message.caption}\n\n🟢 **ORDER STATE: COMPLETED & DELIVERED**"
            await query.edit_message_caption(caption=updated_caption, reply_markup=None, parse_mode="Markdown")
        else:
            await query.edit_message_text(f"{query.message.text}\n\n🟢 **ORDER STATE: COMPLETED & DELIVERED**", parse_mode="Markdown")

    # REJECT BUTTON ACTION
    elif data.startswith("rejc_"):
        _, order_id, user_id = data.split("_")
        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("UPDATE orders SET status='REJECTED' WHERE order_id=?", (order_id,))
        conn.commit()
        conn.close()

        await query.answer(text="Order Rejected", show_alert=True)

        rejection_msg = "❌ **Your payment got rejected.** For information please do the right payment on given QR."
        await context.bot.send_message(chat_id=int(user_id), text=rejection_msg, parse_mode="Markdown")

        if query.message.caption is not None:
            updated_caption = f"{query.message.caption}\n\n🔴 **ORDER STATE: REJECTED & DISMISSED**"
            await query.edit_message_caption(caption=updated_caption, reply_markup=None, parse_mode="Markdown")
        else:
            await query.edit_message_text(f"{query.message.text}\n\n🔴 **ORDER STATE: REJECTED & DISMISSED**", parse_mode="Markdown")

    # Admin Management Callbacks
    elif data == "admin_add_key":
        await query.answer()
        await query.message.reply_text("➕ **Send the new key code in chat to add:**", parse_mode="Markdown")
        return AWAITING_KEY_ADD

    elif data == "admin_rem_key":
        await query.answer()
        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("SELECT id, key_code FROM keys WHERE status='AVAILABLE' LIMIT 10")
        rows = c.fetchall()
        conn.close()

        if not rows:
            await query.message.reply_text("No keys available in stock.")
            return

        kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"❌ Delete {r[1]}", callback_data=f"delkey_{r[0]}", api_kwargs={"style": "danger"})] for r in rows])
        await query.message.reply_text("Tap key to remove:", reply_markup=kb)

    elif data.startswith("delkey_"):
        await query.answer()
        key_id = data.split("_")[1]
        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("DELETE FROM keys WHERE id=?", (key_id,))
        conn.commit()
        conn.close()
        await query.edit_message_text("✅ **Your key is successfully removed!**", parse_mode="Markdown")

    elif data == "admin_add_coupon":
        await query.answer()
        await query.message.reply_text("➕ Send coupon format in chat: `CODE:DISCOUNT` (e.g. `OFF100:100`)", parse_mode="Markdown")
        return AWAITING_COUPON_ADD

    elif data == "admin_rem_coupon":
        await query.answer()
        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("SELECT code FROM coupons")
        rows = c.fetchall()
        conn.close()

        kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"❌ Remove {r[0]}", callback_data=f"delcoup_{r[0]}", api_kwargs={"style": "danger"})] for r in rows])
        await query.message.reply_text("Tap coupon code to delete:", reply_markup=kb)

    elif data.startswith("delcoup_"):
        await query.answer()
        code = data.split("_")[1]
        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("DELETE FROM coupons WHERE code=?", (code,))
        conn.commit()
        conn.close()
        await query.edit_message_text(f"✅ **Coupon '{code}' removed successfully!**", parse_mode="Markdown")

    elif data == "admin_block_prompt":
        await query.answer()
        await query.message.reply_text("🚫 **Enter User ID or Username in chat to block:**", parse_mode="Markdown")
        return AWAITING_BLOCK_USER

# ================= CONVERSATION INPUT PROCESSORS =================
async def process_admin_manual_send(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg_text = update.message.text
    target_uid = context.user_data.get('typesend_user_id')
    order_id = context.user_data.get('typesend_order_id')

    if target_uid:
        await context.bot.send_message(chat_id=int(target_uid), text=msg_text)
        await update.message.reply_text(f"✅ Message sent to customer for Order #{order_id}!")
    else:
        await update.message.reply_text("⚠️ Customer info missing. Please tap Type and Send again.")

    return ConversationHandler.END

async def process_user_coupon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip().upper()
    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("SELECT discount FROM coupons WHERE code=?", (code,))
    row = c.fetchone()
    conn.close()

    if row:
        discount = row[0]
        orig_amount = context.user_data.get('last_amount', 0)
        new_amount = max(0, orig_amount - discount)
        context.user_data['discounted_amount'] = new_amount
        context.user_data['discount_saved'] = discount

        kb = InlineKeyboardMarkup([[InlineKeyboardButton("💳 Proceed to Updated Payment Portal", callback_data="show_updated_payment", api_kwargs={"style": "primary"})]])
        await update.message.reply_text(f"🎉 **Congratulations!** You got **Flat ₹{discount} Discount!**", parse_mode="Markdown", reply_markup=kb)
    else:
        await update.message.reply_text("❌ **Invalid Coupon Code.** Please try again.")
    return ConversationHandler.END

async def process_admin_add_product(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw_text = update.message.text.strip()
    category = context.user_data.get('target_category')

    try:
        if "|" in raw_text:
            parts = [p.strip() for p in raw_text.split("|")]
            prod_name = parts[0]
            price_digits = ''.join(filter(str.isdigit, parts[1]))
            price = int(price_digits)
        else:
            await update.message.reply_text("❌ Invalid format. Please use format like: `1 DAY KEY | 150 INR`", parse_mode="Markdown")
            return ConversationHandler.END

        usd_price = max(1, price // 100)
        btn_label = f"{prod_name.upper()} | {price} INR | {usd_price}$"

        clean_cat_name = category.replace("💎 ", "").replace("🤖 ", "").replace("📱 ", "").replace("🛠️ ", "").replace("📦 ", "").replace("✍️ ", "").replace("🔑 ", "").replace("🌐 ", "").strip()
        item_name = f"{clean_cat_name} {prod_name}"

        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute(
            "INSERT INTO products (category, btn_label, item_name, price) VALUES (?, ?, ?, ?)",
            (category, btn_label, item_name, price)
        )
        conn.commit()
        conn.close()

        await update.message.reply_text(f"✅ **Successfully Added!**\n\n**Category:** {category}\n**Product:** {btn_label}", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text("❌ Failed to add product. Make sure to use format: `1 DAY KEY | 150 INR`", parse_mode="Markdown")

    return ConversationHandler.END

async def process_admin_edit_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw_text = update.message.text.strip()
    p_id = context.user_data.get('target_pid')

    try:
        new_price = int(''.join(filter(str.isdigit, raw_text)))
        usd_price = max(1, new_price // 100)

        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("SELECT btn_label, item_name FROM products WHERE id=?", (p_id,))
        row = c.fetchone()

        if row:
            old_label, item_name = row
            duration_part = old_label.split("|")[0].strip()
            new_label = f"{duration_part} | {new_price} INR | {usd_price}$"

            c.execute("UPDATE products SET btn_label=?, price=? WHERE id=?", (new_label, new_price, p_id))
            conn.commit()
            await update.message.reply_text(f"✅ **Price Updated Successfully!**\n\n**New Label:** {new_label}", parse_mode="Markdown")
        conn.close()
    except Exception as e:
        await update.message.reply_text("❌ Invalid price entered. Please enter numbers only.")

    return ConversationHandler.END

async def process_admin_add_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    key_code = update.message.text.strip().upper()
    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    try:
        c.execute("INSERT INTO keys (key_code) VALUES (?)", (key_code,))
        conn.commit()
        await update.message.reply_text("✅ **Your key is added successfully!**", parse_mode="Markdown")
    except:
        await update.message.reply_text("⚠️ Key already exists.")
    finally:
        conn.close()
    return ConversationHandler.END

async def process_admin_add_coupon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        code, disc = update.message.text.strip().split(":")
        conn = sqlite3.connect("shop_data.db")
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO coupons VALUES (?, ?)", (code.upper(), int(disc)))
        conn.commit()
        conn.close()
        await update.message.reply_text(f"✅ **Coupon '{code.upper()}' added!**", parse_mode="Markdown")
    except:
        await update.message.reply_text("❌ Invalid format. Use `CODE:AMOUNT`.")
    return ConversationHandler.END

async def process_admin_block_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    target = update.message.text.strip()
    conn = sqlite3.connect("shop_data.db")
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO blocked_users VALUES (?)", (target,))
    conn.commit()
    conn.close()
    await update.message.reply_text(f"🚫 **User '{target}' blocked!**", parse_mode="Markdown")
    return ConversationHandler.END

async def process_admin_edit_upi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    new_upi = update.message.text.strip()
    set_current_upi(new_upi)
    await update.message.reply_text(f"✅ **UPI ID Updated Successfully!**\n\nNew UPI ID: `{new_upi}`", parse_mode="Markdown")
    return ConversationHandler.END

async def process_admin_change_qr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo and not update.message.document:
        await update.message.reply_text("❌ Please upload an image/photo of the new QR code.")
        return AWAITING_NEW_QR

    if update.message.photo:
        file_obj = await update.message.photo[-1].get_file()
    else:
        file_obj = await update.message.document.get_file()

    await file_obj.download_to_drive(CUSTOM_QR_PATH)
    await update.message.reply_text("✅ **New QR Code uploaded and set successfully!**", parse_mode="Markdown")
    return ConversationHandler.END

async def process_admin_binance_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    link = update.message.text.strip()
    target_uid = context.user_data.get('target_binance_uid')

    if target_uid:
        msg = (
            f"🔗 **Your Binance Payment Link is Ready!**\n\n"
            f"Please complete your payment through the link below:\n{link}"
        )

        await context.bot.send_message(chat_id=int(target_uid), text=msg, parse_mode="Markdown", reply_markup=get_single_cancel_button())
        await update.message.reply_text("✅ Payment link sent to user successfully!")

    return ConversationHandler.END

# ================= QR PAYMENT SCREEN =================
async def send_payment_qr(chat_id, context, item_name, amount, message_obj=None, discount_applied=0):
    upi_id = get_current_upi()

    if os.path.exists(CUSTOM_QR_PATH):
        with open(CUSTOM_QR_PATH, 'rb') as f:
            bio = BytesIO(f.read())
            bio.name = 'qr.png'
    else:
        upi_url = f"upi://pay?pa={upi_id}&pn=StoreAdmin&am={amount}&cu=INR"
        qr = qrcode.make(upi_url)
        bio = BytesIO()
        bio.name = 'qr.png'
        qr.save(bio, 'PNG')

    bio.seek(0)

    caption_text = f"📌 **UPI ID:** `{upi_id}`\n*(Tap UPI ID to copy)*\n\n"
    if discount_applied > 0:
        caption_text += f"🎉 **Coupon Discount Applied:** Saved ₹{discount_applied}!\n\n"

    caption_text += (
        f"👉 **How to Pay:**\n"
        f"1. Scan the QR Code attached above or copy the UPI ID.\n"
        f"2. Complete the transfer of exactly **{amount} INR**.\n"
        f"3. Take a clear screenshot of the successful transaction confirmation screen.\n\n"
        f"⚠️ **Crucial:** Once completed, send the payment screenshot in this chat."
    )

    if message_obj:
        try:
            await message_obj.delete()
        except:
            pass

    await context.bot.send_photo(
        chat_id=chat_id,
        photo=bio,
        caption=caption_text,
        parse_mode="Markdown",
        reply_markup=get_payment_buttons()
    )

# ================= POST INIT (SET MENU COMMANDS) =================
async def post_init(application: Application):
    commands = [
        BotCommand("start", "Start the store bot and open main menu"),
        BotCommand("setup_process", "Setup Process"),
        BotCommand("customer_proof", "Customer Proof"),
    ]
    await application.bot.set_my_commands(commands)

# ================= MAIN FUNCTION =================
def main():
    app = Application.builder().token(TOKEN).post_init(post_init).build()

    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_tap)],
        states={
            AWAITING_COUPON: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_user_coupon)],
            AWAITING_KEY_ADD: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_admin_add_key)],
            AWAITING_COUPON_ADD: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_admin_add_coupon)],
            AWAITING_BLOCK_USER: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_admin_block_user)],
            AWAITING_PRODUCT_ADD: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_admin_add_product)],
            AWAITING_PRICE_EDIT: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_admin_edit_price)],
            AWAITING_NEW_UPI: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_admin_edit_upi)],
            AWAITING_NEW_QR: [MessageHandler((filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND, process_admin_change_qr)],
            AWAITING_BINANCE_LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_admin_binance_link)],
            AWAITING_MANUAL_SEND: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_admin_manual_send)],
        },
        fallbacks=[],
        per_message=False
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("setup_process", setup_process_cmd))
    app.add_handler(CommandHandler("customer_proof", customer_proof_cmd))
    app.add_handler(conv_handler)
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Bot is up and running...")
    app.run_polling()

if __name__ == "__main__":
    main()