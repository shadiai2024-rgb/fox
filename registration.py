import json
import os
import re
import sqlite3
from pathlib import Path

CHOICES = json.loads((Path(__file__).parent / "content/choices.json").read_text(encoding="utf-8"))
BACK = "↩️ منوی اصلی"


def database():
    path = os.getenv("REGISTRATION_DB", "/var/data/fox.sqlite3")
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS members (
        chat INTEGER PRIMARY KEY, phone TEXT, pending TEXT, course TEXT,
        level TEXT, topic TEXT, registered TEXT)""")
    return db


def keyboard(labels):
    return {"keyboard": [[{"text": label}] for label in labels + [BACK]], "resize_keyboard": True}


def respond(db, chat, text, contact, sections):
    targets = {title: key for key, (title, _) in sections.items()}
    for key in ("courses", "support", "levels"):
        targets.update(dict.fromkeys(CHOICES[key], key))
    key = targets.get(text)
    member = db.execute("SELECT * FROM members WHERE chat=?", (chat,)).fetchone()
    pending = member["pending"] if member else None
    if not member or not member["phone"]:
        if key or not pending:
            destination = key if key in sections else "courses"
            db.execute("""INSERT INTO members(chat,pending) VALUES(?,?)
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
            return {"text": "برای ثبت‌نام، شماره موبایل خود را وارد کنید یا دکمهٔ زیر را بزنید. شماره در آکادمی ذخیره می‌شود.\nنمونهٔ قالب: 09xxxxxxxxx یا شماره با کد کشور",
                    "reply_markup": {"keyboard": [[{"text": "📱 اشتراک شماره من", "request_contact": True}], [BACK]], "resize_keyboard": True}}
        db.execute("UPDATE members SET phone=?,registered=CURRENT_TIMESTAMP,pending=NULL WHERE chat=?", (phone, chat))
        key, text = pending, ""
    if key == "courses" and text in CHOICES["courses"]:
        db.execute("UPDATE members SET course=?,pending='level' WHERE chat=?", (text, chat))
        return {"text": f"{text}\nسطح تجربه‌ات در معامله‌گری چقدره؟", "reply_markup": keyboard(CHOICES["levels"])}
    if key == "levels" and pending == "level":
        db.execute("UPDATE members SET level=?,pending=NULL WHERE chat=?", (text, chat))
        return {"text": "علاقه‌مندی به دوره و سطح تجربه‌ات ثبت شد.", "reply_markup": keyboard(CHOICES["courses"])}
    if key == "support" and text in CHOICES["support"]:
        db.execute("UPDATE members SET topic=? WHERE chat=?", (text, chat))
        return {"text": f"{text}\n\n{sections['support'][1]}", "reply_markup": keyboard(CHOICES["support"])}
    if key in ("courses", "support"):
        return {"text": "کدام دوره مدنظرت است؟" if key == "courses" else "دربارهٔ چه موضوعی سؤال داری؟", "reply_markup": keyboard(CHOICES[key])}
    if key in sections:
        return {"text": sections[key][1], "reply_markup": keyboard([])}
    return {"text": "از منوی اصلی یک بخش را انتخاب کن.", "reply_markup": keyboard([])}
