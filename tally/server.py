"""The ledger over HTTP, as JSON.

GET  /health                    {"status": "ok", "version": "..."}
GET  /transactions[?month=&category=]
POST /transactions              {"date", "payee", "amount", "category"?, "note"?} -> 201
GET  /reports/YYYY-MM
Errors are {"error": "..."} with 400, 404, 405 or 409 (the same purchase is already there).
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__
from .dates import DateError, check_month, month_key, parse_date
from .models import Transaction
from .money import MoneyError, parse_amount
from .report import monthly_report
from .rules import Rule, categorize
from .store import load, next_id, save

MAX_BODY = 64 * 1024


def make_handler(path: Path, rules: tuple[Rule, ...]) -> type[BaseHTTPRequestHandler]:
    # Two requests must not both read the ledger, pick the same id and write.
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        server_version = "tally"

        def log_message(self, *_args) -> None:
            pass

        def reply(self, status: int, body) -> None:
            data = json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            url = urlparse(self.path)
            query = parse_qs(url.query)
            try:
                if url.path == "/health":
                    return self.reply(200, {"status": "ok", "version": __version__})
                if url.path == "/transactions":
                    month = check_month(query["month"][0]) if "month" in query else None
                    category = query.get("category", [None])[0]
                    with lock:
                        ledger = load(path)
                    chosen = [
                        item.to_dict()
                        for item in sorted(ledger, key=lambda item: (item.date, item.id))
                        if (month is None or month_key(item.date) == month)
                        and (category is None or item.category == category)
                    ]
                    return self.reply(200, {"transactions": chosen, "count": len(chosen)})
                if url.path.startswith("/reports/"):
                    month = check_month(url.path.removeprefix("/reports/"))
                    with lock:
                        ledger = load(path)
                    return self.reply(200, monthly_report(ledger, month))
            except DateError as error:
                return self.reply(400, {"error": str(error)})
            self.reply(404, {"error": f"no such path: {url.path}"})

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/transactions":
                return self.reply(404, {"error": f"no such path: {urlparse(self.path).path}"})
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self.reply(400, {"error": "the body is too large"})
            try:
                body = json.loads(self.rfile.read(length) or b"null")
            except (json.JSONDecodeError, UnicodeDecodeError):
                return self.reply(400, {"error": "the body is not JSON"})
            if not isinstance(body, dict):
                return self.reply(400, {"error": "the body must be an object"})
            missing = [name for name in ("date", "payee", "amount") if not str(body.get(name) or "").strip()]
            if missing:
                return self.reply(400, {"error": "missing field: " + ", ".join(missing)})
            try:
                when = parse_date(str(body["date"]))
                amount = parse_amount(str(body["amount"]))
            except (DateError, MoneyError) as error:
                return self.reply(400, {"error": str(error)})
            payee = str(body["payee"]).strip()
            with lock:
                ledger = load(path)
                item = Transaction(
                    id=next_id(ledger),
                    date=when,
                    payee=payee,
                    amount_cents=amount,
                    category=str(body.get("category") or categorize(payee, rules)),
                    note=str(body.get("note") or ""),
                )
                if any(old.key() == item.key() for old in ledger):
                    return self.reply(409, {"error": "this transaction is already in the ledger"})
                save(path, [*ledger, item])
            self.reply(201, item.to_dict())

        def refuse(self) -> None:
            self.reply(405, {"error": f"{self.command} is not allowed"})

        do_PUT = do_DELETE = do_PATCH = refuse

    return Handler


def serve(path: Path, rules: tuple[Rule, ...], port: int) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(path, rules))
    print(f"tally is listening on http://127.0.0.1:{server.server_address[1]}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
