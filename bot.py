"""
CodeX Network Telegram Bot
AI Chat + Image Generation + API Key System
Deployable on Render with webhook support.
"""

import os
import uuid
import json
import re
import logging
import sqlite3
import threading
from datetime import datetime

import requests
from flask import Flask, request, jsonify
from user_agent import generate_user_agent
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    BotCommand,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "")  # e.g. https://your-app.onrender.com
PORT = int(os.environ.get("PORT", 5000))
DB_PATH = os.environ.get("DB_PATH", "data.db")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Database helpers (SQLite, thread-safe)
# ---------------------------------------------------------------------------
_db_lock = threading.Lock()


def _get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS api_keys (
            key       TEXT PRIMARY KEY,
            user_id   INTEGER NOT NULL,
            username  TEXT,
            created   TEXT NOT NULL,
            requests  INTEGER DEFAULT 0
        )
        """
    )
    conn.commit()
    return conn


def db_create_key(user_id: int, username: str | None) -> str:
    key = "cx-" + uuid.uuid4().hex
    with _db_lock:
        conn = _get_db()
        conn.execute(
            "INSERT INTO api_keys (key, user_id, username, created) VALUES (?, ?, ?, ?)",
            (key, user_id, username or "", datetime.utcnow().isoformat()),
        )
        conn.commit()
        conn.close()
    return key


def db_validate_key(key: str) -> bool:
    with _db_lock:
        conn = _get_db()
        row = conn.execute("SELECT key FROM api_keys WHERE key = ?", (key,)).fetchone()
        if row:
            conn.execute(
                "UPDATE api_keys SET requests = requests + 1 WHERE key = ?", (key,)
            )
            conn.commit()
        conn.close()
    return row is not None


def db_get_user_keys(user_id: int) -> list[dict]:
    with _db_lock:
        conn = _get_db()
        rows = conn.execute(
            "SELECT key, created, requests FROM api_keys WHERE user_id = ? ORDER BY created DESC",
            (user_id,),
        ).fetchall()
        conn.close()
    return [{"key": r[0], "created": r[1], "requests": r[2]} for r in rows]


def db_delete_key(key: str, user_id: int) -> bool:
    with _db_lock:
        conn = _get_db()
        cur = conn.execute(
            "DELETE FROM api_keys WHERE key = ? AND user_id = ?", (key, user_id)
        )
        conn.commit()
        deleted = cur.rowcount > 0
        conn.close()
    return deleted


# ---------------------------------------------------------------------------
# AI backends (from gen.py + gpt.py)
# ---------------------------------------------------------------------------
IMAGE_BASE = "https://www.free-ai-online.com/"
CHAT_API = "https://chatbot-ji1z.onrender.com/chatbot-ji1z"


def _fetch_nonce(session):
    r = session.get(IMAGE_BASE, headers={"User-Agent": generate_user_agent()})
    r.raise_for_status()
    for pattern in [
        r'var\s+mwai_nonce\s*=\s*["\']([a-f0-9]+)["\']',
        r'"nonce":"([a-f0-9]+)"',
        r'<meta\s+name=["\']wp-nonce["\']\s+content=["\']([a-f0-9]+)["\']',
        r'<meta\s+name=["\']nonce["\']\s+content=["\']([a-f0-9]+)["\']',
        r'x-wp-nonce:\s*["\']?([a-f0-9]+)["\']?',
    ]:
        m = re.search(pattern, r.text, re.I)
        if m:
            return m.group(1)
    return None


def generate_image(prompt: str) -> dict:
    s = requests.Session()
    nonce = _fetch_nonce(s)
    if not nonce:
        return {"success": False, "error": "Could not fetch nonce"}

    payload = {
        "botId": "AI IMAGE",
        "customId": None,
        "session": "69d532dce3118",
        "chatId": "3tz0gw4axx3",
        "contextId": 766,
        "messages": [
            {
                "id": "ejv7c2t6x2v",
                "role": "assistant",
                "content": "Hello! What image do you want?",
                "who": "AI: ",
            }
        ],
        "newMessage": prompt,
        "newFileId": None,
        "newFileIds": None,
        "stream": True,
    }
    headers = {
        "User-Agent": generate_user_agent(),
        "Accept": "text/event-stream",
        "Content-Type": "application/json",
        "x-wp-nonce": nonce,
        "origin": IMAGE_BASE,
        "referer": "https://www.free-ai-online.com/free-square-ai-image-generator/",
    }
    r = s.post(
        IMAGE_BASE + "wp-json/mwai-ui/v1/chats/submit",
        data=json.dumps(payload),
        headers=headers,
        stream=True,
    )
    image_url = None
    for line in r.iter_lines(decode_unicode=True):
        if line and line.startswith("data:"):
            try:
                d = json.loads(line[6:])
                if d.get("type") == "end":
                    e = json.loads(d.get("data", "{}"))
                    imgs = e.get("images", [])
                    if imgs:
                        image_url = imgs[0]
            except Exception:
                pass
    return {"success": bool(image_url), "image_url": image_url}


def chat_completion(question: str) -> str:
    payload = {
        "messages": [
            {"role": "assistant", "content": "Hello! How can I help you today?"},
            {"role": "user", "content": "Please respond in English. " + question},
        ]
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
        "Location": "https://seoschmiede.at/en/aitools/chatgpt-tool/",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    try:
        r = requests.post(CHAT_API, json=payload, headers=headers, timeout=60)
        if r.status_code == 200:
            return r.json()["choices"][0]["message"]["content"]
        return f"API returned status {r.status_code}"
    except Exception as exc:
        return f"Error: {exc}"


# ===================================================================
# Flask app  (external API + Telegram webhook)
# ===================================================================
flask_app = Flask(__name__)


@flask_app.route("/")
def index():
    return jsonify(
        {
            "status": "running",
            "bot": "CodeX Network",
            "endpoints": ["/api/chat", "/api/image", "/api/keys"],
        }
    )


@flask_app.route("/health")
def health():
    return "ok"


def _require_api_key():
    key = request.headers.get("X-API-Key") or request.args.get("api_key")
    if not key or not db_validate_key(key):
        return jsonify({"error": "Invalid or missing API key. Generate one via the Telegram bot."}), 401
    return None


@flask_app.route("/api/chat", methods=["POST"])
def api_chat():
    err = _require_api_key()
    if err:
        return err
    data = request.json or {}
    question = data.get("question") or data.get("prompt") or data.get("q", "")
    if not question:
        return jsonify({"error": "Provide 'question' in JSON body"}), 400
    answer = chat_completion(question)
    return jsonify({"success": True, "answer": answer})


@flask_app.route("/api/image", methods=["POST"])
def api_image():
    err = _require_api_key()
    if err:
        return err
    data = request.json or {}
    prompt = data.get("prompt", "")
    if not prompt:
        return jsonify({"error": "Provide 'prompt' in JSON body"}), 400
    result = generate_image(prompt)
    return jsonify(result)


# Legacy endpoint compatible with gen.py curl command
@flask_app.route("/img", methods=["GET", "POST"])
def img_compat():
    if request.method == "GET":
        prompt = request.args.get("prompt", "human")
    else:
        prompt = (request.json or {}).get("prompt", "human")
    return jsonify(generate_image(prompt))


# ===================================================================
# Telegram bot handlers
# ===================================================================
user_mode: dict[int, str] = {}   # user_id -> "chat" | "image"


async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [
            InlineKeyboardButton("💬 AI Chat", callback_data="mode_chat"),
            InlineKeyboardButton("🎨 AI Image", callback_data="mode_image"),
        ],
        [
            InlineKeyboardButton("🔑 Generate API Key", callback_data="gen_key"),
            InlineKeyboardButton("📋 My API Keys", callback_data="my_keys"),
        ],
        [
            InlineKeyboardButton("❓ Help & Instructions", callback_data="help"),
        ],
    ]
    text = (
        "🤖 <b>Welcome to CodeX Network Bot!</b>\n\n"
        "Choose a feature below:\n\n"
        "💬 <b>AI Chat</b> — Ask any question\n"
        "🎨 <b>AI Image</b> — Generate images from text\n"
        "🔑 <b>API Keys</b> — Generate keys to use our API externally\n"
    )
    await update.message.reply_text(
        text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML"
    )


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await _send_help(update.message.reply_text)


async def _send_help(reply_fn):
    text = (
        "📖 <b>How to Use CodeX Network Bot</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "<b>1. AI Chat</b>\n"
        "   • Tap <b>💬 AI Chat</b> then type your question.\n"
        "   • The bot replies with an AI-generated answer.\n\n"
        "<b>2. AI Image Generation</b>\n"
        "   • Tap <b>🎨 AI Image</b> then describe the image you want.\n"
        "   • Example: <code>cyberpunk city at night</code>\n\n"
        "<b>3. API Keys</b>\n"
        "   • Tap <b>🔑 Generate API Key</b> to get a key.\n"
        "   • Use the key to call our API from anywhere:\n\n"
        "<b>Chat API:</b>\n"
        "<code>curl -X POST {url}/api/chat \\\n"
        '  -H "Content-Type: application/json" \\\n'
        '  -H "X-API-Key: YOUR_KEY" \\\n'
        "  -d '{{\"question\":\"Hello\"}}'</code>\n\n"
        "<b>Image API:</b>\n"
        "<code>curl -X POST {url}/api/image \\\n"
        '  -H "Content-Type: application/json" \\\n'
        '  -H "X-API-Key: YOUR_KEY" \\\n'
        "  -d '{{\"prompt\":\"a cat in space\"}}'</code>\n\n"
        "<b>Commands:</b>\n"
        "/start  — Main menu\n"
        "/chat   — Switch to chat mode\n"
        "/image  — Switch to image mode\n"
        "/genkey — Generate a new API key\n"
        "/mykeys — View your API keys\n"
        "/help   — Show this help\n"
    ).format(url=WEBHOOK_URL or "https://YOUR-APP.onrender.com")
    await reply_fn(text, parse_mode="HTML")


async def cmd_chat(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_mode[uid] = "chat"
    await update.message.reply_text(
        "💬 <b>Chat mode activated!</b>\nType your question and I'll answer.",
        parse_mode="HTML",
    )


async def cmd_image(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_mode[uid] = "image"
    await update.message.reply_text(
        "🎨 <b>Image mode activated!</b>\nDescribe the image you want to generate.",
        parse_mode="HTML",
    )


async def cmd_genkey(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    key = db_create_key(user.id, user.username)
    base = WEBHOOK_URL or "https://YOUR-APP.onrender.com"
    text = (
        "🔑 <b>New API Key Generated!</b>\n\n"
        f"<code>{key}</code>\n\n"
        "Use it with the header <code>X-API-Key</code> or query param <code>api_key</code>.\n\n"
        f"<b>Example — Chat:</b>\n"
        f"<code>curl -X POST {base}/api/chat \\\n"
        f'  -H "Content-Type: application/json" \\\n'
        f'  -H "X-API-Key: {key}" \\\n'
        f"  -d '{{\"question\":\"What is AI?\"}}'</code>\n\n"
        f"<b>Example — Image:</b>\n"
        f"<code>curl -X POST {base}/api/image \\\n"
        f'  -H "Content-Type: application/json" \\\n'
        f'  -H "X-API-Key: {key}" \\\n'
        f"  -d '{{\"prompt\":\"sunset over mountains\"}}'</code>"
    )
    await update.message.reply_text(text, parse_mode="HTML")


async def cmd_mykeys(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    keys = db_get_user_keys(update.effective_user.id)
    if not keys:
        await update.message.reply_text("You have no API keys yet. Use /genkey to create one.")
        return
    lines = ["🔑 <b>Your API Keys:</b>\n"]
    for i, k in enumerate(keys, 1):
        lines.append(f"{i}. <code>{k['key']}</code>\n   Created: {k['created'][:10]} | Requests: {k['requests']}")
    keyboard = [[InlineKeyboardButton("🗑 Delete a key", callback_data="delete_keys")]]
    await update.message.reply_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def button_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    uid = query.from_user.id

    if data == "mode_chat":
        user_mode[uid] = "chat"
        await query.edit_message_text(
            "💬 <b>Chat mode activated!</b>\nSend me your question.",
            parse_mode="HTML",
        )
    elif data == "mode_image":
        user_mode[uid] = "image"
        await query.edit_message_text(
            "🎨 <b>Image mode activated!</b>\nDescribe the image you want.",
            parse_mode="HTML",
        )
    elif data == "gen_key":
        key = db_create_key(uid, query.from_user.username)
        base = WEBHOOK_URL or "https://YOUR-APP.onrender.com"
        await query.edit_message_text(
            f"🔑 <b>API Key Generated!</b>\n\n<code>{key}</code>\n\n"
            f"Chat: <code>POST {base}/api/chat</code>\n"
            f"Image: <code>POST {base}/api/image</code>\n\n"
            f"Pass your key via header <code>X-API-Key</code>.\n"
            f"Use /help for full curl examples.",
            parse_mode="HTML",
        )
    elif data == "my_keys":
        keys = db_get_user_keys(uid)
        if not keys:
            await query.edit_message_text("No API keys yet. Tap 🔑 Generate API Key first.")
            return
        lines = ["🔑 <b>Your API Keys:</b>\n"]
        for i, k in enumerate(keys, 1):
            lines.append(
                f"{i}. <code>{k['key']}</code>\n   Created: {k['created'][:10]} | Requests: {k['requests']}"
            )
        await query.edit_message_text("\n".join(lines), parse_mode="HTML")
    elif data == "help":
        await query.edit_message_text("Loading help...")
        await _send_help(query.message.reply_text)
    elif data == "delete_keys":
        keys = db_get_user_keys(uid)
        if not keys:
            await query.edit_message_text("No keys to delete.")
            return
        keyboard = [
            [InlineKeyboardButton(f"🗑 {k['key'][:16]}...", callback_data=f"delkey_{k['key']}")]
            for k in keys
        ]
        keyboard.append([InlineKeyboardButton("⬅ Back", callback_data="my_keys")])
        await query.edit_message_text(
            "Select a key to delete:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
    elif data.startswith("delkey_"):
        key = data[7:]
        deleted = db_delete_key(key, uid)
        if deleted:
            await query.edit_message_text(f"Deleted key <code>{key[:16]}...</code>", parse_mode="HTML")
        else:
            await query.edit_message_text("Key not found or already deleted.")
    elif data == "back_menu":
        keyboard = [
            [
                InlineKeyboardButton("💬 AI Chat", callback_data="mode_chat"),
                InlineKeyboardButton("🎨 AI Image", callback_data="mode_image"),
            ],
            [
                InlineKeyboardButton("🔑 Generate API Key", callback_data="gen_key"),
                InlineKeyboardButton("📋 My API Keys", callback_data="my_keys"),
            ],
            [InlineKeyboardButton("❓ Help & Instructions", callback_data="help")],
        ]
        await query.edit_message_text(
            "🤖 <b>CodeX Network — Main Menu</b>",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML",
        )


async def message_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text or ""
    mode = user_mode.get(uid, "chat")

    if mode == "image":
        msg = await update.message.reply_text("🎨 Generating image, please wait...")
        result = generate_image(text)
        if result.get("success") and result.get("image_url"):
            await msg.delete()
            keyboard = [
                [
                    InlineKeyboardButton("🎨 Generate Another", callback_data="mode_image"),
                    InlineKeyboardButton("💬 Switch to Chat", callback_data="mode_chat"),
                ]
            ]
            await update.message.reply_photo(
                result["image_url"],
                caption=f"🎨 <b>Prompt:</b> {text}",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        else:
            await msg.edit_text("❌ Image generation failed. Please try a different prompt.")
    else:
        msg = await update.message.reply_text("💭 Thinking...")
        answer = chat_completion(text)
        keyboard = [
            [
                InlineKeyboardButton("💬 Ask Another", callback_data="mode_chat"),
                InlineKeyboardButton("🎨 Switch to Image", callback_data="mode_image"),
            ]
        ]
        await msg.edit_text(
            f"🤖 {answer}",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


# ===================================================================
# Application setup
# ===================================================================
def create_bot_app() -> Application:
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("chat", cmd_chat))
    app.add_handler(CommandHandler("image", cmd_image))
    app.add_handler(CommandHandler("genkey", cmd_genkey))
    app.add_handler(CommandHandler("mykeys", cmd_mykeys))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    return app


bot_app: Application | None = None


async def telegram_webhook():
    data = request.get_json(force=True)
    update = Update.de_json(data, bot_app.bot)
    await bot_app.process_update(update)
    return "ok"


def run():
    global bot_app
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN environment variable is required!")
        return

    bot_app = create_bot_app()

    if WEBHOOK_URL:
        # --- Production: Webhook mode via Flask ---
        import asyncio

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(bot_app.initialize())
        loop.run_until_complete(bot_app.bot.set_webhook(f"{WEBHOOK_URL}/webhook"))
        loop.run_until_complete(
            bot_app.bot.set_my_commands(
                [
                    BotCommand("start", "Main menu"),
                    BotCommand("chat", "AI Chat mode"),
                    BotCommand("image", "AI Image mode"),
                    BotCommand("genkey", "Generate API key"),
                    BotCommand("mykeys", "View your API keys"),
                    BotCommand("help", "Help & instructions"),
                ]
            )
        )

        # Register webhook route
        @flask_app.route("/webhook", methods=["POST"])
        def webhook_route():
            import asyncio as _asyncio

            _asyncio.set_event_loop(loop)
            loop.run_until_complete(telegram_webhook())
            return "ok"

        logger.info("Starting in WEBHOOK mode on port %s", PORT)
        flask_app.run(host="0.0.0.0", port=PORT)
    else:
        # --- Development: Polling mode + Flask in background thread ---
        import asyncio

        def run_flask():
            flask_app.run(host="0.0.0.0", port=PORT, use_reloader=False)

        flask_thread = threading.Thread(target=run_flask, daemon=True)
        flask_thread.start()
        logger.info("Flask API running on port %s (polling mode)", PORT)

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(bot_app.initialize())
        loop.run_until_complete(
            bot_app.bot.set_my_commands(
                [
                    BotCommand("start", "Main menu"),
                    BotCommand("chat", "AI Chat mode"),
                    BotCommand("image", "AI Image mode"),
                    BotCommand("genkey", "Generate API key"),
                    BotCommand("mykeys", "View your API keys"),
                    BotCommand("help", "Help & instructions"),
                ]
            )
        )
        # Use run_polling with a new event loop
        bot_app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    run()
