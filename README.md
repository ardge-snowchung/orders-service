# orders-service

HTTP backend for orders. Implements the `orders-contract` schema (snake_case wire
format). `POST /orders` validates the request, computes the subtotal/total, and
persists the order to SQLite.

Env:
- `SERVICE_PORT` (default 8080)
- `DB_PATH` (default ./orders.db)

Run:
```
python3 server.py
```

Test:
```
python3 test_server.py
```
