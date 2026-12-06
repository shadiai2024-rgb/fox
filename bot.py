from registration import DatabaseUnavailable, BACK, CHOICES, database, keyboard, respond
from admin import AdminHandler

import asyncio
import json
import logging
import os
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen


def telegram_request(token, method, fields, timeout=15):
    payload = json.dumps(fields).encode()
    request = Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=timeout) as response:
        body = json.load(response)
    if not body.get("ok"):
        raise RuntimeError("Telegram rejected the request")
    return body.get("result")


WELCOME = "به آکادمی احسان توکلی خوش آمدید! 🌟"
CONTENT_DIR = Path(__file__).with_name("content")
SECTION_ORDER = ("courses", "resources", "about", "support")


def load_sections():
    sections = {}
    for key in SECTION_ORDER:
        text = (CONTENT_DIR / f"{key}.txt").read_text(encoding="utf-8").strip()
        title, _, description = text.partition("\n")
        if not title.strip() or not description.strip():
            raise ValueError(f"{key}.txt needs a title and body")
        sections[key] = (title.strip(), description.strip())
    return sections


SECTIONS = load_sections()
CALLBACK_TEXT = {
    "home": BACK,
    **{key: title for key, (title, _) in SECTIONS.items()},
    **{f"{group}:{index}": label
       for group, labels in CHOICES.items() for index, label in enumerate(labels)},
}



def handle_update(token, update):
    callback = update.get("callback_query", {})
    message = callback.get("message") or update.get("message", {})
    chat = message.get("chat", {})
    if chat.get("type") != "private":
        return
    text = message.get("text", "").strip()
    if callback:
        telegram_request(token, "answerCallbackQuery", {"callback_query_id": callback["id"]})
        text = CALLBACK_TEXT.get(callback.get("data"))
        if text is None:
            return

    command = text.split("@", 1)[0].split(" ", 1)[0]
    if command in {"/start", "/menu"}:
        # Clear reply keyboards left behind by earlier versions of the bot.
        telegram_request(token, "sendMessage", {
            "chat_id": chat["id"], "text": WELCOME,
            "reply_markup": {"remove_keyboard": True},
        })
    if command in {"/start", "/menu"} or text == BACK:
        reply = {"text": "یک بخش رو انتخاب کن.",
                 "reply_markup": keyboard(((key, title) for key, (title, _) in SECTIONS.items()), back=False)}
    else:
        try:
            with database() as execute:
                reply = respond(execute, chat["id"], text, message.get("contact"), SECTIONS)
        except DatabaseUnavailable:
            logging.error("Registration database unavailable")
            reply = {"text": "ثبت‌نام موقتاً در دسترس نیست. لطفاً کمی بعد دوباره امتحان کن."}
    if reply.pop("registered", False):
        telegram_request(token, "sendMessage", {
            "chat_id": chat["id"], "text": "شماره‌ات ثبت شد. ✅",
            "reply_markup": {"remove_keyboard": True},
        })
    telegram_request(token, "sendMessage", {"chat_id": chat["id"], **reply})


async def welcome_users(token):
    try:
        await asyncio.to_thread(telegram_request, token, "setMyCommands", {
            "commands": [
                {"command": "start", "description": "شروع و خوش‌آمدگویی"},
                {"command": "menu", "description": "باز کردن منوی آکادمی"},
            ],
        })
    except Exception as error:
        logging.warning("Telegram command registration failed (%s).", type(error).__name__)
    offset = 0
    while True:
        try:
            updates = await asyncio.to_thread(
                telegram_request, token, "getUpdates",
                {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query"]},
                35,
            )
            for update in updates:
                try:
                    await asyncio.to_thread(handle_update, token, update)
                except Exception as error:
                    logging.warning("Telegram menu update failed (%s).", type(error).__name__)
                offset = update["update_id"] + 1
        except Exception as error:
            logging.warning("Telegram command polling failed (%s).", type(error).__name__)
            await asyncio.sleep(5)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("Set BOT_TOKEN.")
    with ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "10000"))), AdminHandler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        logging.info("Telegram welcome bot started.")
        asyncio.run(welcome_users(token))
