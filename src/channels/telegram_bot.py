"""Telegram channel. Run from the repo root:  python -m src.channels.telegram_bot

Add --web to also start the web app (chat + owner panel) in the same process, so orders
placed from Telegram appear live in the panel. Don't run two separate processes at once:
they would share one database file but not one in-memory shop.

Needs TELEGRAM_BOT_TOKEN in .env (create a bot with @BotFather).
Optional OWNER_CHAT_ID: only that chat can use /pedidos (send /id to the bot to find yours).
"""

import asyncio
import os
import re
import sys

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from src.agent.loop import GREETING, handle_message, handle_photo

load_dotenv()


def clean(text: str) -> str:
    """Telegram shows plain text, so turn Markdown from the model into simple text."""
    text = text.replace("**", "")
    return re.sub(r"(?m)^(\s*)[*-] ", r"\1• ", text)


def is_owner(chat_id) -> bool:
    return str(chat_id) == os.getenv("OWNER_CHAT_ID", "").strip()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(GREETING)


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Tu chat id es {update.effective_chat.id}. Para ser la dueña, ponlo en .env "
        "como OWNER_CHAT_ID=... y reinicia el bot.")


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = update.message.text or ""

    # The order list has customers' names: only the owner may see it
    if text.strip().lower() in ("/pedidos", "pedidos") and not is_owner(chat_id):
        await update.message.reply_text("Ese comando es solo para la dueña de la florería.")
        return

    await context.bot.send_chat_action(chat_id, ChatAction.TYPING)
    try:
        # handle_message blocks (Gemini can take seconds), so keep it off the event loop
        reply = await asyncio.to_thread(handle_message, f"tg-{chat_id}", text)
    except Exception as error:  # noqa: BLE001
        print(f"[telegram] {error}")
        reply = "Ay, tuve un problema técnico. ¿Me lo repites, por favor?"
    await update.message.reply_text(clean(reply))


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await context.bot.send_chat_action(chat_id, ChatAction.TYPING)
    try:
        photo_file = await update.message.photo[-1].get_file()  # largest size
        image = bytes(await photo_file.download_as_bytearray())
        caption = update.message.caption or ""
        reply = await asyncio.to_thread(handle_photo, f"tg-{chat_id}", image, "image/jpeg", caption)
    except Exception as error:  # noqa: BLE001
        print(f"[telegram] {error}")
        reply = "No pude abrir la foto 😅 ¿Me cuentas qué flores quieres y tu presupuesto?"
    await update.message.reply_text(clean(reply))


def build_app(token: str) -> Application:
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", my_id))
    app.add_handler(CommandHandler("pedidos", on_text))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    return app


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("Falta TELEGRAM_BOT_TOKEN en el archivo .env (créalo con @BotFather).")
    if "--web" in sys.argv:
        from src.channels.web_chat import demo
        demo.launch(prevent_thread_lock=True)
    print("Bot de Telegram corriendo. Ctrl+C para detenerlo.")
    try:
        build_app(token).run_polling()
    except KeyboardInterrupt:
        print("Bot detenido.")


if __name__ == "__main__":
    main()
