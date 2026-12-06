from contextlib import contextmanager, closing

import json
import os
import re
import sqlite3
from pathlib import Path

CHOICES = json.loads((Path(__file__).parent / "content/choices.json").read_text(encoding="utf-8"))
BACK = "↩️ منوی اصلی"


class DatabaseUnavailable(RuntimeError):
    pass


@contextmanager
def database():
    url = os.getenv("DATABASE_URL")
    driver = sqlite3
    if url:
        try:
            import psycopg as driver
        except ImportError as error:
            raise DatabaseUnavailable("Install requirements.txt before starting.") from error
    try:
        if url:
            connection = driver.connect(url, connect_timeout=10)
        else:
            connection = sqlite3.connect(os.getenv("REGISTRATION_DB", "/var/data/fox.sqlite3"), timeout=10)
        with closing(connection) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS members (
                chat BIGINT PRIMARY KEY, phone TEXT, pending TEXT, course TEXT,
                level TEXT, topic TEXT, registered TEXT)""")

            def execute(sql, params=()):
                return db.execute(sql.replace("?", "%s") if url else sql, params)

            yield execute
    except driver.Error as error:
        raise DatabaseUnavailable(type(error).__name__) from error


def keyboard(options, *, back=True):
    rows = [[{"text": label, "callback_data": key}] for key, label in options]
    if back:
        rows.append([{"text": BACK, "callback_data": "home"}])
    return {"inline_keyboard": rows}


def section_keyboard(group):
    return keyboard((f"{group}:{index}", label) for index, label in enumerate(CHOICES[group]))


def respond(execute, chat, text, contact, sections):
    targets = {title: key for key, (title, _) in sections.items()}
    for key in ("courses", "support", "levels"):
        targets.update(dict.fromkeys(CHOICES[key], key))
    key = targets.get(text)
    registered = False
    member = execute("SELECT phone,pending FROM members WHERE chat=?", (chat,)).fetchone()
    pending = member[1] if member else None
    if not member or not member[0]:
        if key or not pending:
            destination = key if key in sections else "courses"
            execute("""INSERT INTO members(chat,pending) VALUES(?,?)
                ON CONFLICT(chat) DO UPDATE SET pending=excluded.pending""", (chat, destination))
            phone = None
        else:
            number = contact.get("phone_number", "") if contact else text
            number = re.sub(r"[\s()-]", "", number)
            number = "".join(str(int(c)) if c.isdecimal() else c for c in number)
            if re.fullmatch(r"09[0-9]{9}", number):
                number = "+98" + number[1:]
            elif contact and number.isascii() and number.isdigit():
                number = "+" + number
            phone = number if re.fullmatch(r"\+[1-9][0-9]{7,14}", number) else None
            if contact and contact.get("user_id") != chat:
                phone = None
        if not phone:
            return {"text": "برای ثبت‌نام، روی «📱 ارسال شماره من» بزنید یا شماره‌تان را در همین چت تایپ کنید. شماره در آکادمی ذخیره می‌شود.\nنمونهٔ قالب: 09xxxxxxxxx یا شماره با کد کشور",
                    "reply_markup": {"keyboard": [[{"text": "📱 ارسال شماره من", "request_contact": True}]],
                                     "resize_keyboard": True, "one_time_keyboard": True}}
        execute("UPDATE members SET phone=?,registered=CAST(CURRENT_TIMESTAMP AS TEXT),pending=NULL WHERE chat=?", (phone, chat))
        key, text = pending, ""
        registered = True
    if key == "courses" and text in CHOICES["courses"]:
        execute("UPDATE members SET course=?,pending='level' WHERE chat=?", (text, chat))
        return {"text": f"{text}\nسطح تجربه‌ات در معامله‌گری چقدره؟", "reply_markup": section_keyboard("levels")}
    if key == "levels" and pending == "level":
        execute("UPDATE members SET level=?,pending=NULL WHERE chat=?", (text, chat))
        return {"text": "علاقه‌مندی به دوره و سطح تجربه‌ات ثبت شد.", "reply_markup": section_keyboard("courses")}
    if key == "support" and text in CHOICES["support"]:
        execute("UPDATE members SET topic=? WHERE chat=?", (text, chat))
        return {"text": f"{text}\n\n{sections['support'][1]}", "reply_markup": section_keyboard("support")}
    if key in ("courses", "support"):
        return {"registered": registered, "text": "کدام دوره مدنظرت است؟" if key == "courses" else "دربارهٔ چه موضوعی سؤال داری؟", "reply_markup": section_keyboard(key)}
    if key in sections:
        return {"registered": registered, "text": sections[key][1], "reply_markup": keyboard([])}
    return {"text": "از منوی اصلی یک بخش را انتخاب کن.", "reply_markup": keyboard([])}
