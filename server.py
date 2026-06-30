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
    conn.execute(
        "CREATE TABLE IF NOT EXISTS order_items "
        "(order_id TEXT, sku TEXT, qty INTEGER, unit_price REAL)"
    )
    return conn


def compute_subtotal(items):
    return round(sum(int(i["qty"]) * float(i["unit_price"]) for i in items), 2)


def _validate_items(items):
    if not isinstance(items, list) or not items:
        raise ValueError("items must be a non-empty list")
    for i in items:
        if not isinstance(i, dict):
            raise ValueError("each item must be an object")
        int(i["qty"])
        float(i["unit_price"])


def _save_items(conn, order_id, items):
    """Replace the order's items: delete existing rows, then insert each item."""
    conn.execute("DELETE FROM order_items WHERE order_id=?", (order_id,))
    for i in items:
        conn.execute(
            "INSERT INTO order_items VALUES (?,?,?,?)",
            (order_id, i["sku"], int(i["qty"]), float(i["unit_price"])),
        )


def load_order(conn, order_id):
    """Return the full-order dict for order_id, or None if no order row exists."""
    row = conn.execute(
        "SELECT id, customer_id, subtotal, total FROM orders WHERE id=?", (order_id,)
    ).fetchone()
    if row is None:
        return None
    item_rows = conn.execute(
        "SELECT sku, qty, unit_price FROM order_items WHERE order_id=?", (order_id,)
    ).fetchall()
    items = [{"sku": r[0], "qty": r[1], "unit_price": r[2]} for r in item_rows]
    return {
        "order_id": row[0],
        "customer_id": row[1],
        "items": items,
        "subtotal": row[2],
        "total": row[3],
    }


def handle_order(payload):
    customer_id = payload.get("customer_id")
    if not customer_id:
        raise ValueError("customer_id is required")
    items = payload.get("items")
    _validate_items(items)
    subtotal = compute_subtotal(items)
    total = subtotal  # baseline: no discounts
    order_id = uuid.uuid4().hex[:12]
    conn = _db()
    conn.execute("INSERT INTO orders VALUES (?,?,?,?)", (order_id, customer_id, subtotal, total))
    _save_items(conn, order_id, items)
    conn.commit()
    result = load_order(conn, order_id)
    conn.close()
    return result


def patch_order(order_id, payload):
    """Apply a partial update to an order. Raises ValueError on bad input.

    Returns the full updated order, or None if the order does not exist.
    """
    conn = _db()
    existing = load_order(conn, order_id)
    if existing is None:
        conn.close()
        return None

    if "customer_id" in payload:
        customer_id = payload.get("customer_id")
        if not customer_id:
            conn.close()
            raise ValueError("customer_id is required")
        conn.execute("UPDATE orders SET customer_id=? WHERE id=?", (customer_id, order_id))

    if "items" in payload:
        items = payload.get("items")
        try:
            _validate_items(items)
        except (ValueError, KeyError, TypeError):
            conn.close()
            raise
        subtotal = compute_subtotal(items)
        total = subtotal
        _save_items(conn, order_id, items)
        conn.execute(
            "UPDATE orders SET subtotal=?, total=? WHERE id=?", (subtotal, total, order_id)
        )

    conn.commit()
    result = load_order(conn, order_id)
    conn.close()
    return result


def get_order(order_id):
    conn = _db()
    result = load_order(conn, order_id)
    conn.close()
    return result


def _parse_order_id(path):
    """Return the {id} from /orders/{id}, or None if path is not that shape."""
    prefix = "/orders/"
    if not path.startswith(prefix):
        return None
    order_id = path[len(prefix):]
    if not order_id or "/" in order_id:
        return None
    return order_id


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

    def do_GET(self):
        order_id = _parse_order_id(self.path)
        if order_id is None:
            self.send_error(404)
            return
        result = get_order(order_id)
        if result is None:
            self.send_error(404)
            return
        self._json(200, result)

    def do_PATCH(self):
        order_id = _parse_order_id(self.path)
        if order_id is None:
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            result = patch_order(order_id, json.loads(raw or b"{}"))
        except (ValueError, KeyError, json.JSONDecodeError, TypeError) as e:
            self._json(400, {"error": str(e)})
            return
        if result is None:
            self.send_error(404)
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
