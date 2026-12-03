import asyncio
import json
import logging
import os
import re
from datetime import datetime, timezone
from decimal import Decimal
from urllib.request import Request, urlopen

from websockets.asyncio.client import connect

FEED = "wss://api4.broker-radar.com/ws/rates"
LABELS = {"fx": "💵 دلار آزاد", "gold": "🟡 هر گرم طلای ۱۸ عیار"}
TO_PERSIAN = str.maketrans("0123456789,.", "۰۱۲۳۴۵۶۷۸۹٬٫")


def update_quotes(frame, quotes, gold_symbol):
    if frame.get("kind") not in {"snapshot", "change"}:
        return set()
    if frame["kind"] == "snapshot":
        quotes.clear()
    changed = set()
    for family in LABELS:
        for row in frame.get(family, []):
            symbol = row.get("symbol")
            if not symbol:
                continue
            key = family, symbol
            quote = quotes.setdefault(key, {})
            for field in ("symbol", "name_fa"):
                if field in row:
                    quote[field] = row[field]
            if isinstance(row.get("sell"), dict):
                quote.setdefault("sell", {}).update(row["sell"])
            name = quote.get("name_fa", "").translate(
                str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
            )
            if family == "fx":
                matches = symbol == "usd"
            elif gold_symbol:
                matches = symbol == gold_symbol
            else:
                matches = bool(re.search(r"(?<!\d)18\s*عیار", name))
            if matches and ("sell" in row or frame["kind"] == "snapshot"):
                changed.add(key)
    return changed


def number(value):
    return f"{value:,.0f}".translate(TO_PERSIAN)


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


async def monitor(feed_key, threshold, gold_symbol, deliver):
    baseline = {}
    delay = 2
    while True:
        try:
            async with connect(FEED, additional_headers={"X-API-Key": feed_key}) as socket:
                quotes = {}
                async for raw in socket:
                    frame = json.loads(raw)
                    if frame.get("success") is False or frame.get("partial") is True:
                        continue
                    timestamp = datetime.fromisoformat(frame["timestamp"]) if frame.get("timestamp") else None
                    if timestamp is None or timestamp.tzinfo is None:
                        continue
                    age = (datetime.now(timezone.utc) - timestamp).total_seconds()
                    if not -30 <= age <= 240:
                        continue
                    if frame.get("kind") == "change" and not quotes:
                        continue
                    changed = update_quotes(frame, quotes, gold_symbol)
                    if frame.get("kind") == "snapshot":
                        delay = 2
                        if not any(family == "gold" for family, _ in changed):
                            logging.warning("No 18K gold match in snapshot. Check GOLD_SYMBOL.")
                    for key in sorted(changed):
                        band = quotes[key].get("sell", {})
                        if band.get("low") is None or band.get("high") is None:
                            continue
                        low, high = map(lambda value: Decimal(str(value)), (band["low"], band["high"]))
                        if not low.is_finite() or not high.is_finite() or not 0 < low <= high:
                            continue
                        midpoint = (low + high) / 2
                        if key not in baseline:
                            baseline[key] = midpoint
                            continue
                        change = (midpoint / baseline[key] - 1) * 100
                        if abs(change) < threshold:
                            continue
                        arrow = "🔺" if change > 0 else "🔻"
                        percent = f"{abs(change):.2f}".translate(TO_PERSIAN)
                        message = (
                            f"{LABELS[key[0]]}\n"
                            f"بازهٔ فروش: {number(low)} تا {number(high)} تومان\n"
                            f"{arrow} تغییر میانهٔ بازه: {percent}٪\n"
                            "منبع: بروکر رادار"
                        )
                        try:
                            await deliver(message)
                        except Exception as error:
                            logging.warning("Telegram delivery failed (%s).", type(error).__name__)
                            break
                        baseline[key] = midpoint
                    else:
                        continue
                    break
        except Exception as error:
            logging.warning("Feed disconnected (%s).", type(error).__name__)
        await asyncio.sleep(delay)
        delay = min(delay * 2, 60)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    dry_run = os.getenv("DRY_RUN") == "1"
    names = ["BROKER_RADAR_KEY"]
    if not dry_run:
        names.extend(("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"))
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise SystemExit("Set " + ", ".join(missing))
    threshold = Decimal(os.getenv("ALERT_PERCENT", "1"))
    if not threshold.is_finite() or threshold <= 0:
        raise SystemExit("ALERT_PERCENT must be positive.")
    async def deliver(message):
        if dry_run:
            print(message, flush=True)
            return
        await asyncio.to_thread(
            send_message,
            os.environ["TELEGRAM_BOT_TOKEN"],
            os.environ["TELEGRAM_CHAT_ID"],
            message,
        )

    async def run():
        prices = monitor(os.environ["BROKER_RADAR_KEY"], threshold, os.getenv("GOLD_SYMBOL"), deliver)
        if dry_run:
            await prices
        else:
            await asyncio.gather(prices, welcome_users(os.environ["TELEGRAM_BOT_TOKEN"]))

    asyncio.run(run())


if __name__ == "__main__":
    main()
