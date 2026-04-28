# CodeX Network Telegram Bot v2.0

A powerful Telegram bot with **AI Chat**, **AI Image Generation**, and an **API Key system** — zero content filtering, full power mode.

---

## Features

| Feature | Description |
|---------|-------------|
| **AI Chat** | Ask anything — no restrictions, any language, conversation memory |
| **AI Image Generation** | Generate any image from text — no content filters |
| **API Key System** | Generate keys from the bot, use them in your own apps |
| **External REST API** | `/api/chat` and `/api/image` for external integration |
| **Conversation Memory** | Bot remembers last 20 messages per user |
| **User Stats** | Track chats, images, API usage |
| **Admin Dashboard** | Bot owner stats panel via `/admin` |
| **Auto-Retry** | Resilient HTTP with automatic retries and fallback |
| **Inline Buttons** | Full keyboard navigation |

## Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Main menu with all buttons |
| `/chat` | Switch to AI Chat mode |
| `/image` | Switch to AI Image mode |
| `/genkey` | Generate a new API key |
| `/mykeys` | View and manage your API keys |
| `/stats` | Your usage statistics |
| `/clear` | Clear chat history / memory |
| `/help` | Full usage guide |
| `/admin` | Admin dashboard (owner only) |

---

## Step-by-Step Deployment on Render

### Step 1: Create a Telegram Bot

1. Open Telegram and search for **@BotFather**
2. Send `/newbot`
3. Choose a name (e.g., `CodeX Network Bot`)
4. Choose a username (e.g., `codex_network_bot`)
5. **Copy the bot token** — you'll need it next

### Step 2: Fork / Clone This Repo

Make sure this repo is in your GitHub account.

### Step 3: Deploy on Render

1. Go to [**render.com**](https://render.com) and sign up / log in
2. Click **New** → **Web Service**
3. Connect your GitHub account and select this repo (`Calling-`)
4. Configure the service:
   - **Name**: `codex-network-bot` (or anything you like)
   - **Runtime**: `Python`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python bot.py`
   - **Plan**: Free

5. Add **Environment Variables**:

   | Key | Value |
   |-----|-------|
   | `BOT_TOKEN` | Your Telegram bot token from BotFather |
   | `WEBHOOK_URL` | `https://YOUR-APP-NAME.onrender.com` |
   | `PORT` | `5000` |
   | `ADMIN_IDS` | Your Telegram user ID (for admin panel) |

6. Click **Deploy Web Service**

### Step 4: Set the Webhook URL

After Render deploys, copy your app URL (e.g., `https://codex-network-bot.onrender.com`).

Go back to Render → Environment → set `WEBHOOK_URL` to your app URL, then redeploy.

### Step 5: Test Your Bot

1. Open your bot in Telegram
2. Send `/start`
3. Try AI Chat, Image Generation, and API Keys

---

## Using the External API

### Generate a Key

Send `/genkey` to the bot — you'll receive a key like `cx-abc123...`.

### Chat API

```bash
curl -X POST https://YOUR-APP.onrender.com/api/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: cx-YOUR-KEY-HERE" \
  -d '{"question": "What is machine learning?"}'
```

With conversation history:
```bash
curl -X POST https://YOUR-APP.onrender.com/api/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: cx-YOUR-KEY-HERE" \
  -d '{
    "question": "Tell me more",
    "history": [
      {"role": "user", "content": "What is AI?"},
      {"role": "assistant", "content": "AI is..."}
    ]
  }'
```

### Image API

```bash
curl -X POST https://YOUR-APP.onrender.com/api/image \
  -H "Content-Type: application/json" \
  -H "X-API-Key: cx-YOUR-KEY-HERE" \
  -d '{"prompt": "cyberpunk city at night, neon lights, 4k"}'
```

### Legacy Image Endpoint (no key required)

```bash
curl -X POST https://YOUR-APP.onrender.com/img \
  -H "Content-Type: application/json" \
  -d '{"prompt": "cyberpunk city at night"}'
```

### Public Stats

```bash
curl https://YOUR-APP.onrender.com/api/stats
```

---

## Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Set your bot token
export BOT_TOKEN="your-token-here"

# Optional: set admin ID
export ADMIN_IDS="your-telegram-user-id"

# Run (polling mode — no WEBHOOK_URL needed locally)
python bot.py
```

Flask API runs at `http://localhost:5000`, bot uses polling mode.

---

## Project Structure

```
Calling-/
  bot.py             # Main bot + Flask API (all-in-one, v2.0)
  requirements.txt   # Python dependencies
  render.yaml        # Render deployment config
  Procfile           # Process file for Render
  README.md          # This file
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | Yes | Telegram bot token from @BotFather |
| `WEBHOOK_URL` | Production | Your Render app URL |
| `PORT` | No | Server port (default: `5000`) |
| `DB_PATH` | No | SQLite path (default: `data.db`) |
| `ADMIN_IDS` | No | Comma-separated Telegram user IDs for admin access |
| `MAX_KEYS_PER_USER` | No | Max API keys per user (default: `10`) |
| `MAX_HISTORY` | No | Chat history length (default: `20`) |

---

**CodeX Network v2.0 — Full Power, Zero Restrictions**
