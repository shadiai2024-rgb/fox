import base64
import hashlib
import hmac
import os
import time
from collections import deque
from html import escape
from http.server import BaseHTTPRequestHandler
from io import BytesIO
from threading import Lock
from urllib.parse import parse_qs, urlencode, urlsplit

from registration import DatabaseUnavailable, CHOICES, database

HEADINGS = ["نام و نام خانوادگی", "شماره موبایل", "دوره", "سطح تجربه", "موضوع پشتیبانی", "تاریخ ثبت (UTC)"]
failures = deque()
lock = Lock()


class AdminHandler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-"):
        # Filters may contain personal information.
        pass

    def reply(self, status, data=b"", mime="text/plain; charset=utf-8", headers=()):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def authorized(self):
        password = os.getenv("ADMIN_PASSWORD")
        if not password:
            self.reply(503, b"Admin access is not configured.")
            return False
        header = self.headers.get("Authorization", "")
        raw = b""
        if header.startswith("Basic "):
            try:
                raw = base64.b64decode(header[6:], validate=True)
            except ValueError:
                pass
        now = time.monotonic()
        with lock:
            while failures and failures[0] <= now - 60:
                failures.popleft()
            if len(failures) >= 10:
                self.reply(429, headers=[("Retry-After", "60")])
                return False
            if hmac.compare_digest(hashlib.sha256(raw).digest(),
                                   hashlib.sha256(("admin:" + password).encode()).digest()):
                return True
            if header:
                failures.append(now)
        self.reply(401, headers=[("WWW-Authenticate", 'Basic realm="Academy", charset="UTF-8"')])
        return False

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ("/", "/health"):
            self.reply(200, b"OK")
            return
        if url.path not in ("/admin", "/admin/", "/admin/export"):
            self.reply(404)
            return
        if not self.authorized():
            return
        params = parse_qs(url.query)
        filters = {k: params[k][0] for k in ("course", "level", "topic") if params.get(k)}
        where = "phone IS NOT NULL AND registered IS NOT NULL" + "".join(f" AND {key}=?" for key in filters)
        try:
            with database() as execute:
                rows = execute("SELECT full_name,phone,course,level,topic,registered FROM members WHERE "
                                  + where + " ORDER BY registered DESC,chat", tuple(filters.values())).fetchall()
        except DatabaseUnavailable:
            self.reply(503, b"Database unavailable.")
            return
        if url.path == "/admin/export":
            from openpyxl import Workbook
            book = Workbook()
            sheet = book.active
            sheet.title = "ثبت‌نام"
            sheet.sheet_view.rightToLeft = True
            sheet.append(HEADINGS)
            for row in rows:
                sheet.append(tuple(row))
            output = BytesIO()
            book.save(output)
            self.reply(200, output.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       [("Content-Disposition", 'attachment; filename="registrations.xlsx"')])
            return
        form = ""
        for field, group, title in (("course","courses","دوره"), ("level","levels","سطح تجربه"), ("topic","support","موضوع پشتیبانی")):
            form += f'<label>{title} <select name="{field}"><option value="">همه</option>'
            for value in CHOICES[group]:
                selected = " selected" if filters.get(field) == value else ""
                form += f'<option{selected}>{escape(value)}</option>'
            form += "</select></label> "
        table = "<tr>" + "".join(f"<th>{h}</th>" for h in HEADINGS) + "</tr>"
        for row in rows:
            table += "<tr>" + "".join(f"<td>{escape(v or '—')}</td>" for v in row) + "</tr>"
        html = f"""<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1"><title>ثبت‌نام‌های آکادمی</title>
        <style>body{{font:16px Tahoma,sans-serif;margin:4%;color:#163d34}}td,th{{padding:10px;border-bottom:1px solid #ccc}}
        select,button{{font:inherit;margin:5px}}a{{margin:8px}}</style><h1>ثبت‌نام‌های آکادمی</h1>
        <form>{form}<button>اعمال فیلتر</button></form><p>{len(rows)} نتیجه</p>
        <a href="/admin/export?{escape(urlencode(filters))}">اکسل نتایج</a>
        <a href="/admin/export">اکسل همه</a><table>{table}</table></html>"""
        self.reply(200, html.encode(), "text/html; charset=utf-8")
