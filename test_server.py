import os
import tempfile

from server import compute_subtotal, handle_order


def test_subtotal():
    assert compute_subtotal([{"qty": 2, "unit_price": 50.0}]) == 100.0


def test_handle_order():
    os.environ["DB_PATH"] = tempfile.mktemp(suffix=".db")
    res = handle_order({"customer_id": "c1", "items": [{"sku": "a", "qty": 2, "unit_price": 50.0}]})
    assert res["subtotal"] == 100.0
    assert res["total"] == 100.0


if __name__ == "__main__":
    test_subtotal()
    test_handle_order()
    print("ok")
