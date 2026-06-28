"""orders-service: HTTP backend. POST /orders computes totals and persists.

Env:
  SERVICE_PORT (default 8080)
  DB_PATH      (default ./orders.db)

Wire format: snake_case JSON (mirrors orders-contract 1.0).
"""
import json
import os
import sqlite3
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _db():
    path = os.environ.get("DB_PATH", "./orders.db")
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS orders "
        "(id TEXT PRIMARY KEY, customer_id TEXT, subtotal REAL, total REAL)"
    )
    return conn


def compute_subtotal(items):
    return round(sum(int(i["qty"]) * float(i["unit_price"]) for i in items), 2)


def handle_order(payload):
    customer_id = payload.get("customer_id")
    if not customer_id:
        raise ValueError("customer_id is required")
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("items must be a non-empty list")
    subtotal = compute_subtotal(items)
    total = subtotal  # baseline: no discounts
    order_id = uuid.uuid4().hex[:12]
    conn = _db()
    conn.execute("INSERT INTO orders VALUES (?,?,?,?)", (order_id, customer_id, subtotal, total))
    conn.commit()
    conn.close()
    return {"order_id": order_id, "subtotal": subtotal, "total": total}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/orders":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            result = handle_order(json.loads(raw or b"{}"))
        except (ValueError, KeyError, json.JSONDecodeError) as e:
            self._json(400, {"error": str(e)})
            return
        self._json(200, result)

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    port = int(os.environ.get("SERVICE_PORT", "8080"))
    print(f"orders-service on :{port} (db={os.environ.get('DB_PATH', './orders.db')})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
