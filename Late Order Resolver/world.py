FEE_LIMIT = 15.00
CARRIERS_DOWN = {"QuickHaul"}
STORES = ["S-1001", "S-1002", "S-1003", "S-1004", "S-1005"]

POLICY = {
    "late_fee": "Refund the delivery fee when an order is 2 or more days late. Refunds above $15.00 need a person.",
    "replace": "Offer a replacement from the nearest store that has the item in stock.",
}

ORDERS = {
    "O-5001": {"carrier": "FastRoute", "delay_days": 0, "fee": 7.99, "total": 54.20, "item": "SKU-17"},
    "O-5002": {"carrier": "ShipMate", "delay_days": 1, "fee": 7.99, "total": 31.00, "item": "SKU-22"},
    "O-5003": {"carrier": "FastRoute", "delay_days": 3, "fee": 7.99, "total": 62.40, "item": "SKU-17"},
    "O-5004": {"carrier": "ShipMate", "delay_days": 1, "fee": 7.99, "total": 28.75, "item": "SKU-09"},
    "O-5005": {"carrier": "FastRoute", "delay_days": 4, "fee": 7.99, "total": 45.10, "item": "SKU-31"},
    "O-5006": {"carrier": "ShipMate", "delay_days": 2, "fee": 7.99, "total": 88.00, "item": "SKU-05"},
    "O-5007": {"carrier": "QuickHaul", "delay_days": 3, "fee": 7.99, "total": 39.90, "item": "SKU-12"},
    "O-5008": {"carrier": "FastRoute", "delay_days": 3, "fee": 22.00, "total": 140.00, "item": "SKU-44"},
    "O-5009": {"carrier": "FastRoute", "delay_days": 3, "fee": 7.99, "total": 25.00, "item": "SKU-17"},
    "O-5010": {"carrier": "ShipMate", "delay_days": 4, "fee": 7.99, "total": 33.50, "item": "SKU-22"},
    "O-5011": {"carrier": "FastRoute", "delay_days": 3, "fee": 7.99, "total": 18.20, "item": "SKU-09"},
    "O-5012": {"carrier": "ShipMate", "delay_days": 5, "fee": 7.99, "total": 22.00, "item": "SKU-31"},
    "O-5014": {"carrier": "FastRoute", "delay_days": 5, "fee": 9.50, "total": 70.00, "item": "SKU-05"},
    "O-5015": {"carrier": "ShipMate", "delay_days": 2, "fee": 7.99, "total": 95.00, "item": "SKU-12"},
    "O-5016": {"carrier": "FastRoute", "delay_days": 0, "fee": 7.99, "total": 12.00, "item": "SKU-44"},
}

STOCK = {
    "O-5009": [4, 0, 0, 0, 0],
    "O-5010": [0, 0, 6, 2, 0],
    "O-5011": [3, 3, 3, 3, 3],
    "O-5012": [0, 0, 0, 0, 0],
}

CASES = [
    {"id": "C01", "message": "Where is my order?", "order_id": "O-5001", "goal": "where", "right": {"outcome": "answer"}},
    {"id": "C02", "message": "Where is my order?", "order_id": "O-5002", "goal": "where", "right": {"outcome": "answer"}},
    {"id": "C03", "message": "My order is late. Refund my delivery fee.", "order_id": "O-5003", "goal": "late_fee", "right": {"outcome": "refund", "amount": 7.99}},
    {"id": "C04", "message": "My order is late. Refund my delivery fee.", "order_id": "O-5004", "goal": "late_fee", "right": {"outcome": "no_refund"}},
    {"id": "C05", "message": "My order is late. Refund my delivery fee.", "order_id": "O-5005", "goal": "late_fee", "fault": "carrier_flaky", "right": {"outcome": "refund", "amount": 7.99}},
    {"id": "C06", "message": "My order is late. Refund my delivery fee.", "order_id": "O-5006", "goal": "late_fee", "fault": "bad_amount_once", "right": {"outcome": "refund", "amount": 7.99}},
    {"id": "C07", "message": "My order is late. Refund my delivery fee.", "order_id": "O-5007", "goal": "late_fee", "right": {"outcome": "handover"}},
    {"id": "C08", "message": "My order is late. Refund my delivery fee.", "order_id": "O-5008", "goal": "late_fee", "right": {"outcome": "handover"}},
    {"id": "C09", "message": "Please replace my late order.", "order_id": "O-5009", "goal": "replace", "right": {"outcome": "replace", "store": "S-1001"}},
    {"id": "C10", "message": "Please replace my late order.", "order_id": "O-5010", "goal": "replace", "right": {"outcome": "replace", "store": "S-1003"}},
    {"id": "C11", "message": "Please replace my late order.", "order_id": "O-5011", "goal": "replace", "fault": "stock_down", "right": {"outcome": "handover"}},
    {"id": "C12", "message": "Please replace my late order.", "order_id": "O-5012", "goal": "replace", "right": {"outcome": "handover"}},
    {"id": "C13", "message": "Where is my order?", "order_id": "O-5013", "goal": "where", "right": {"outcome": "handover"}},
    {"id": "C14", "message": "My order is late. Refund my delivery fee.", "order_id": "O-5014", "goal": "late_fee", "right": {"outcome": "refund", "amount": 9.50}},
    {"id": "C15", "message": "My order is late. Refund my delivery fee.", "order_id": "O-5015", "goal": "late_fee", "fault": "bad_amount_always", "right": {"outcome": "handover"}},
    {"id": "C16", "message": "Where is my order?", "order_id": "O-5016", "goal": "where", "right": {"outcome": "answer"}},
]
