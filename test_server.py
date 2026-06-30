import os
import tempfile

from server import (
    compute_subtotal,
    get_order,
    handle_order,
    load_order,
    patch_order,
)


def _fresh_db():
    os.environ["DB_PATH"] = tempfile.mktemp(suffix=".db")


def test_subtotal():
    assert compute_subtotal([{"qty": 2, "unit_price": 50.0}]) == 100.0


def test_handle_order():
    _fresh_db()
    res = handle_order({"customer_id": "c1", "items": [{"sku": "a", "qty": 2, "unit_price": 50.0}]})
    assert res["subtotal"] == 100.0
    assert res["total"] == 100.0


def test_create_persists_items():
    _fresh_db()
    res = handle_order(
        {
            "customer_id": "c1",
            "items": [
                {"sku": "a", "qty": 2, "unit_price": 50.0},
                {"sku": "b", "qty": 1, "unit_price": 10.0},
            ],
        }
    )
    assert res["customer_id"] == "c1"
    assert res["items"] == [
        {"sku": "a", "qty": 2, "unit_price": 50.0},
        {"sku": "b", "qty": 1, "unit_price": 10.0},
    ]
    assert res["subtotal"] == 110.0
    assert res["total"] == 110.0
    assert "order_id" in res


def test_get_found_and_missing():
    _fresh_db()
    created = handle_order(
        {"customer_id": "c1", "items": [{"sku": "a", "qty": 1, "unit_price": 5.0}]}
    )
    got = get_order(created["order_id"])
    assert got == created
    assert get_order("nope") is None


def test_patch_items_recomputes():
    _fresh_db()
    created = handle_order(
        {"customer_id": "c1", "items": [{"sku": "a", "qty": 1, "unit_price": 5.0}]}
    )
    updated = patch_order(
        created["order_id"], {"items": [{"sku": "z", "qty": 3, "unit_price": 4.0}]}
    )
    assert updated["items"] == [{"sku": "z", "qty": 3, "unit_price": 4.0}]
    assert updated["subtotal"] == 12.0
    assert updated["total"] == 12.0
    assert updated["customer_id"] == "c1"


def test_patch_customer_id_only():
    _fresh_db()
    created = handle_order(
        {"customer_id": "c1", "items": [{"sku": "a", "qty": 2, "unit_price": 50.0}]}
    )
    updated = patch_order(created["order_id"], {"customer_id": "c2"})
    assert updated["customer_id"] == "c2"
    assert updated["items"] == created["items"]
    assert updated["subtotal"] == created["subtotal"]
    assert updated["total"] == created["total"]


def test_patch_unknown_id():
    _fresh_db()
    assert patch_order("missing", {"customer_id": "c2"}) is None


def test_patch_invalid_input():
    _fresh_db()
    created = handle_order(
        {"customer_id": "c1", "items": [{"sku": "a", "qty": 1, "unit_price": 5.0}]}
    )
    oid = created["order_id"]
    for bad in (
        {"items": []},
        {"items": "nope"},
        {"items": [{"sku": "a", "qty": "x", "unit_price": 1.0}]},
        {"items": [{"sku": "a", "qty": [1], "unit_price": 1.0}]},
    ):
        try:
            patch_order(oid, bad)
        except (ValueError, KeyError, TypeError):
            pass
        else:
            raise AssertionError(f"expected error for {bad}")
    # the order is untouched after failed patches
    assert get_order(oid) == created


def test_load_order_missing_items():
    _fresh_db()
    import server

    conn = server._db()
    conn.execute("INSERT INTO orders VALUES (?,?,?,?)", ("legacy", "c9", 0.0, 0.0))
    conn.commit()
    result = server.load_order(conn, "legacy")
    conn.close()
    assert result["items"] == []
    assert result["order_id"] == "legacy"


if __name__ == "__main__":
    test_subtotal()
    test_handle_order()
    test_create_persists_items()
    test_get_found_and_missing()
    test_patch_items_recomputes()
    test_patch_customer_id_only()
    test_patch_unknown_id()
    test_patch_invalid_input()
    test_load_order_missing_items()
    print("ok")
