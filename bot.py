import asyncio
import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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


def send_message(token, chat_id, message):
    telegram_request(token, "sendMessage", {"chat_id": chat_id, "text": message})


async def welcome_users(token):
    offset = 0
    while True:
        try:
            updates = await asyncio.to_thread(
                telegram_request, token, "getUpdates",
                {"offset": offset, "timeout": 25, "allowed_updates": ["message"]},
                35,
            )
            for update in updates:
                message = update.get("message", {})
                chat = message.get("chat", {})
                words = message.get("text", "").split()
                if chat.get("type") == "private" and words and words[0].split("@", 1)[0] == "/start":
                    await asyncio.to_thread(
                        send_message, token, chat["id"],
                        "به آکادمی احسان توکلی خوش آمدید! 🌟",
                    )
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
