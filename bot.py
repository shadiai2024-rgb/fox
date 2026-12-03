import asyncio
import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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



def menu_page(page):
    if page == "home":
        buttons = [
            {"text": title, "callback_data": key}
            for key, (title, _) in SECTIONS.items()
        ]
        return {
            "text": f"{WELCOME}\n\nیک بخش رو انتخاب کن.",
            "reply_markup": {"inline_keyboard": [buttons[:2], buttons[2:]]},
        }

    title, description = SECTIONS[page]
    return {
        "text": f"{title}\n\n{description}",
        "reply_markup": {
            "inline_keyboard": [[{"text": "↩️ منوی اصلی", "callback_data": "home"}]]
        },
    }


def handle_update(token, update):
    callback = update.get("callback_query")
    if callback:
        telegram_request(token, "answerCallbackQuery", {"callback_query_id": callback["id"]})
        page = callback.get("data")
        message = callback.get("message", {})
        chat = message.get("chat", {})
        if chat.get("type") == "private" and (page == "home" or page in SECTIONS):
            telegram_request(token, "editMessageText", {
                "chat_id": chat["id"],
                "message_id": message["message_id"],
                **menu_page(page),
            })
        return

    message = update.get("message", {})
    chat = message.get("chat", {})
    if chat.get("type") != "private":
        return

    text = message.get("text", "").strip()
    words = text.split()
    if words and words[0].split("@", 1)[0] in {"/start", "/menu"}:
        buttons = [{"text": title} for title, _ in SECTIONS.values()]
        telegram_request(token, "sendMessage", {
            "chat_id": chat["id"],
            "text": f"{WELCOME}\n\nیک بخش رو انتخاب کن.",
            "reply_markup": {
                "keyboard": [buttons[:2], buttons[2:]],
                "resize_keyboard": True,
                "is_persistent": True,
            },
        })
        return

    for title, description in SECTIONS.values():
        if text == title:
            telegram_request(token, "sendMessage", {
                "chat_id": chat["id"],
                "text": f"{title}\n\n{description}",
            })
            return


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


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in {"/", "/health"}:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"OK")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("Set BOT_TOKEN.")
    with ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "10000"))), HealthHandler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        logging.info("Telegram welcome bot started.")
        asyncio.run(welcome_users(token))
