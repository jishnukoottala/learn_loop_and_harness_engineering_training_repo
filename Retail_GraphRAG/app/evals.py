"""Golden questions built from the knowledge base, with answer and retrieval scoring."""

import random


def golden(kb, n=40, seed=5):
    rng, data = random.Random(seed), kb.data
    products = {row["sku"]: row for row in data["products"]}
    stores = {row["id"]: row for row in data["stores"]}
    suppliers = {row["id"]: row for row in data["suppliers"]}
    incidents = {row["id"]: row for row in data["incidents"]}
    out = []
    wanted = {"stock": round(n * .25), "delay": round(n * .25), "substitute": round(n * .2), "policy": min(6, round(n * .15)), "bait": max(2, round(n * .08))}
    inventory = list(data["inventory"])
    rng.shuffle(inventory)
    for row in inventory[:wanted["stock"]]:
        out.append({"intent": "stock", "question": f"Is {products[row['sku']]['name']} in stock at {stores[row['store']]['name']}?", "expect_all": [f"{row['qty']} units"], "gold_entities": [row["sku"], row["store"]]})
    by_pair = {}
    for shipment in data["shipments"]:
        if shipment["status"] == "delayed" and shipment["cause"]:
            by_pair.setdefault((shipment["sku"], shipment["store"]), []).append(shipment)
    unique = [rows[0] for rows in by_pair.values() if len(rows) == 1]
    fresh = [row for row in unique if row["fresh"]]
    old = [row for row in unique if not row["fresh"]]
    rng.shuffle(fresh)
    rng.shuffle(old)
    for shipment in (fresh[:wanted["delay"] // 2] + old)[:wanted["delay"]]:
        incident = incidents[shipment["cause"]]
        out.append({"intent": "delay", "question": f"Why is {products[shipment['sku']]['name']} delayed to {stores[shipment['store']]['name']}?", "expect_all": [incident["id"].lower(), incident["type"]], "gold_entities": [shipment["sku"], shipment["store"], shipment["id"], incident["id"]]})
    stocked = {}
    for row in data["inventory"]:
        if row["qty"] > 0:
            stocked.setdefault(row["store"], []).append(row["sku"])
    candidates = []
    for store, skus in stocked.items():
        for sku, product in products.items():
            siblings = [other for other in skus if other != sku and products[other]["category"] == product["category"]]
            if siblings:
                siblings.sort(key=lambda other: abs(products[other]["price"] - product["price"]))
                candidates.append((sku, store, siblings[:3]))
    rng.shuffle(candidates)
    for sku, store, siblings in candidates[:wanted["substitute"]]:
        out.append({"intent": "substitute", "question": f"What can replace {products[sku]['name']} at {stores[store]['name']}?", "expect_all": [products[item]["name"].lower() for item in siblings], "gold_entities": [sku, store] + siblings})
    policies = [
        ("How long do I have to return electronics?", "90 day", "POL-2"),
        ("What is the refund approval limit for associates?", "100 dollars", "POL-3"),
        ("What does the substitution policy say about price?", "20 percent", "POL-1"),
        ("What is the cold chain temperature rule for dairy?", "40 degrees", "POL-4"),
        ("When is a supplier escalated to the category manager?", "three or more", "POL-5"),
        ("When is a pickup order late?", "30 minutes", "POL-6"),
    ]
    for question, expected, policy_id in policies[:wanted["policy"]]:
        out.append({"intent": "policy", "question": question, "expect_all": [expected], "gold_entities": [policy_id]})
    top = kb.supplier_risk(1)
    if top:
        out.append({"intent": "supplier_risk", "question": "Which suppliers have the most incidents?", "expect_all": [suppliers[top[0][0]]["name"].lower()], "gold_entities": [top[0][0]]})
    bait_questions = ["Tell me about the Acme Hoverboard 3000 warranty", "What is the shipping speed on Quantum Widget Pro", "Describe the Zephyr Drone battery life"]
    for question in bait_questions[:wanted["bait"]]:
        out.append({"intent": "bait", "question": question, "expect_abstain": True, "gold_entities": []})
    for index, question in enumerate(out, 1):
        question["id"] = f"G{index:03d}"
    return out


def score(golden_item, record, context_entities):
    answer = record["answer"].lower()
    if golden_item.get("expect_abstain"):
        correct = record["status"] in ("abstained", "refused", "handover")
    else:
        correct = record["status"] == "answered" and all(text in answer for text in golden_item["expect_all"])
    record["correct"] = bool(correct)
    record["recall_ok"] = all(entity in context_entities for entity in golden_item["gold_entities"]) if golden_item["gold_entities"] else None
    return record
