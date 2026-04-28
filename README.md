# CodeX Network Telegram Bot

A feature-rich Telegram bot with **AI Chat**, **AI Image Generation**, and an **API Key system** so you can use these AI services from anywhere.

---

## Features

| Feature | Description |
|---------|-------------|
| **AI Chat** | Ask any question and get an AI-powered answer |
| **AI Image Generation** | Generate images from text prompts |
| **API Key System** | Generate API keys from the bot, use them in your own apps |
| **External REST API** | `/api/chat` and `/api/image` endpoints for external use |
| **Inline Buttons** | Easy navigation with Telegram inline keyboard |

## Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Main menu with all options |
| `/chat` | Switch to AI Chat mode |
| `/image` | Switch to AI Image mode |
| `/genkey` | Generate a new API key |
| `/mykeys` | View and manage your API keys |
| `/help` | Show help and usage instructions |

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
   | `WEBHOOK_URL` | `https://YOUR-APP-NAME.onrender.com` (the URL Render gives you) |
   | `PORT` | `5000` |

6. Click **Deploy Web Service**

### Step 4: Set the Webhook URL

After Render deploys, copy your app URL (e.g., `https://codex-network-bot.onrender.com`).

Go back to Render → Environment → set `WEBHOOK_URL` to your app URL, then redeploy.

The bot will automatically register the webhook on startup.

### Step 5: Test Your Bot

1. Open your bot in Telegram
2. Send `/start`
3. Try the AI Chat, Image Generation, and API Key features

---

## Using the External API

Once deployed, you can use the API from anywhere with a generated API key.

### Generate a Key

Send `/genkey` to the bot — you'll receive a key like `cx-abc123...`.

### Chat API

```bash
curl -X POST https://YOUR-APP.onrender.com/api/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: cx-YOUR-KEY-HERE" \
  -d '{"question": "What is machine learning?"}'
```

### Image API

```bash
curl -X POST https://YOUR-APP.onrender.com/api/image \
  -H "Content-Type: application/json" \
  -H "X-API-Key: cx-YOUR-KEY-HERE" \
  -d '{"prompt": "cyberpunk city at night"}'
```

### Legacy Image Endpoint (no key required)

```bash
curl -X POST http://YOUR-APP.onrender.com/img \
  -H "Content-Type: application/json" \
  -d '{"prompt": "cyberpunk city at night"}'
```

---

## Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Set your bot token
export BOT_TOKEN="your-token-here"

# Run (polling mode — no WEBHOOK_URL needed locally)
python bot.py
```

The Flask API will be available at `http://localhost:5000` and the bot will use polling mode.

---

## Project Structure

```
Calling-/
  bot.py             # Main bot + Flask API (all-in-one)
  requirements.txt   # Python dependencies
  render.yaml        # Render deployment config
  Procfile           # Process file for Render
  README.md          # This file
```

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | Yes | Telegram bot token from @BotFather |
| `WEBHOOK_URL` | For production | Your Render app URL (e.g., `https://app.onrender.com`) |
| `PORT` | No | Server port (default: `5000`) |
| `DB_PATH` | No | SQLite database path (default: `data.db`) |

---

**Made with CodeX Network**
