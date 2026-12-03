import json

from tools import call_tool


def main():
    with open("config.json", "r", encoding="utf-8") as file:
        config = json.load(file)
    calls = [
        ("order_lookup", {"order_id": "O-5003"}),
        ("order_lookup", {}),
        ("store_stock", {"store_id": "S-1001", "order_id": "O-5003"}),
        ("ticket_create", {"order_id": "O-5008", "kind": "refund", "amount": 22.0}),
        ("carrier_status", {"order_id": "O-5007"}),
    ]
    state = {"quirk": None, "calls": 0, "tickets": []}
    enabled = [tool for tool in config["tools"] if tool != "store_stock"]
    for name, args in calls:
        result = call_tool(name, args, state, enabled)
        print(f"{name} {args} -> {result}")


if __name__ == "__main__":
    main()
