"""Synthetic Walmart retail data (made up, seeded)."""

import csv
import json
import os
import random

CATEGORIES = {
    "Dairy": ["Whole Milk 1 gal", "Greek Yogurt 32 oz", "Cheddar Cheese 16 oz", "Salted Butter 1 lb", "Almond Milk 64 oz", "Cream Cheese 8 oz"],
    "Produce": ["Bananas 3 lb", "Strawberries 1 lb", "Baby Spinach 10 oz", "Avocados 4 ct", "Roma Tomatoes 2 lb", "Gala Apples 3 lb"],
    "Bakery": ["Sandwich Bread 20 oz", "Blueberry Muffins 6 ct", "Bagels 6 ct", "Tortillas 10 ct", "Croissants 8 ct", "Dinner Rolls 12 ct"],
    "Frozen": ["Cheese Pizza 12 in", "Vanilla Ice Cream 48 oz", "Frozen Peas 12 oz", "Chicken Nuggets 32 oz", "Waffles 10 ct", "Berry Blend 48 oz"],
    "Household": ["Laundry Pods 42 ct", "Paper Towels 6 pk", "Dish Soap 28 oz", "Trash Bags 45 ct", "Toilet Paper 12 pk", "All-Purpose Cleaner 32 oz"],
    "Electronics": ["Bluetooth Speaker", "55 in 4K TV", "Wireless Earbuds", "USB-C Charger", "Smart Plug 4 pk", "Tablet 10 in"],
    "Toys": ["Building Blocks 500 pc", "Plush Bear", "Puzzle 1000 pc", "Toy Truck", "Board Game", "Art Kit"],
    "Pet": ["Dog Food 30 lb", "Cat Litter 20 lb", "Cat Treats 6 oz", "Dog Leash", "Fish Flakes 2 oz", "Chew Toy"],
    "Health": ["Vitamin C 100 ct", "Pain Reliever 200 ct", "Hand Sanitizer 8 oz", "Shampoo 12 oz", "Toothpaste 4 oz", "Sunscreen SPF 50"],
    "Beverages": ["Sparkling Water 12 pk", "Orange Juice 52 oz", "Cold Brew Coffee 48 oz", "Green Tea 12 pk", "Cola 12 pk", "Sports Drink 8 pk"],
}
BRANDS = ["Great Value", "Marketside", "Equate", "Mainstays", "Parent's Choice", "Onn", "Sam's Choice", "Better Homes"]
SUP_A = ["Northwind", "Bluefield", "Summit", "Harbor", "Prairie", "Cedar", "Riverstone", "Goldleaf", "Ironwood", "Sunrise", "Maple", "Coastal"]
SUP_B = ["Foods", "Logistics", "Distribution", "Trading", "Supply Co", "Farms", "Wholesale"]
CITIES = ["Bentonville AR", "Rogers AR", "Tulsa OK", "Dallas TX", "Austin TX", "Denver CO", "Phoenix AZ", "Atlanta GA", "Orlando FL", "Columbus OH", "Chicago IL", "Seattle WA", "Boise ID", "Reno NV", "Omaha NE", "Memphis TN", "Raleigh NC", "Albany NY", "Tampa FL", "Fresno CA"]
INCIDENT_TYPES = {
    "cold-chain failure": "a refrigeration unit failed and the load was held for inspection",
    "port congestion": "trucks waited at the port for several days before unloading",
    "carrier strike": "the carrier crew stopped work and loads were rerouted",
    "quality recall": "a batch was pulled after a supplier quality check",
    "severe weather": "a storm closed the main highway and the route was changed",
    "system outage": "the warehouse system was down and orders were released late",
}
POLICIES = [
    ("POL-1", "Substitution policy", "When an ordered item is out of stock, associates offer a substitute from the same category. The substitute price must be within 20 percent of the original price. The customer can decline any substitute and receive a refund of the item price."),
    ("POL-2", "Return policy", "Most items can be returned within 30 days with a receipt. Opened groceries cannot be returned but are refunded when they are damaged or spoiled. Electronics have a 90 day return window."),
    ("POL-3", "Refund approval policy", "Associates may approve refunds up to 100 dollars. A refund above 100 dollars must be approved by a manager. Every refund needs the order number and a written reason."),
    ("POL-4", "Cold chain policy", "Dairy and frozen loads must arrive at or below 40 degrees Fahrenheit. A load that arrives warm is rejected and the supplier opens a cold-chain incident."),
    ("POL-5", "Supplier escalation policy", "A supplier with three or more open incidents is escalated to the category manager. The category manager reviews the supplier plan within 5 business days."),
    ("POL-6", "Pickup late policy", "A pickup order that waits 30 minutes or more past its promised time is late. The customer receives a refund of the pickup fee."),
]
STRUCTURED = ("products.csv", "stores.csv", "suppliers.csv", "inventory.csv")


def generate(scale=1, seed=7):
    """Return seeded records; scale multiplies the synthetic retail dataset."""
    rng = random.Random(seed)
    scale = max(1, int(scale))
    cats = list(CATEGORIES)
    suppliers, used = [], set()
    while len(suppliers) < 12 * scale:
        name = f"{rng.choice(SUP_A)} {rng.choice(SUP_B)}"
        if name in used:
            name = f"{name} {len(suppliers) + 1}"
        used.add(name)
        suppliers.append({"id": f"SUP-{len(suppliers) + 1:03d}", "name": name, "category": cats[len(suppliers) % len(cats)], "region": rng.choice(["East", "West", "Central", "South"])})
    stores = [{"id": f"S-{1001 + i}", "name": f"Store {1001 + i} {CITIES[i % len(CITIES)]}", "city": CITIES[i % len(CITIES)], "region": rng.choice(["East", "West", "Central", "South"])} for i in range(10 * scale)]
    products, seen = [], set()
    while len(products) < 60 * scale:
        category = rng.choice(cats)
        name = f"{rng.choice(BRANDS)} {rng.choice(CATEGORIES[category])}"
        if name in seen:
            name = f"{name} v{len(products) + 1}"
        seen.add(name)
        eligible = [supplier for supplier in suppliers if supplier["category"] == category]
        price = round(rng.uniform(1.5, 260 if category == "Electronics" else 30), 2)
        products.append({"sku": f"SKU-{10001 + len(products)}", "name": name, "category": category, "price": price, "supplier": rng.choice(eligible)["id"]})
    inventory = [{"store": store["id"], "sku": product["sku"], "qty": rng.choice([0, 0, 3, 8, 12, 25, 40])} for store in stores for product in rng.sample(products, min(14, len(products)))]
    sup_by_id = {supplier["id"]: supplier for supplier in suppliers}
    n_inc = 30 * scale
    incidents = []
    for i in range(n_inc):
        supplier = rng.choice(suppliers)
        kind = rng.choice(list(INCIDENT_TYPES))
        severity = rng.choice(["low", "medium", "high"])
        incidents.append({"id": f"INC-{i + 1:04d}", "supplier": supplier["id"], "type": kind, "severity": severity, "fresh": i >= int(n_inc * .75), "text": f"Incident report: {kind} at {supplier['name']}. Severity {severity}. In this case {INCIDENT_TYPES[kind]}. Follow-up: the supplier plan was requested."})
    incidents_by_supplier = {}
    for incident in incidents:
        incidents_by_supplier.setdefault(incident["supplier"], []).append(incident)
    shipments = []
    n_ship = 90 * scale
    for i in range(n_ship):
        product = rng.choice(products)
        status = rng.choices(["delivered", "in_transit", "delayed"], [0.5, 0.2, 0.3])[0]
        incident = rng.choice(incidents_by_supplier[product["supplier"]]) if status == "delayed" and product["supplier"] in incidents_by_supplier else None
        if status == "delayed" and incident is None:
            status = "in_transit"
        shipments.append({"id": f"SHP-{i + 1:04d}", "sku": product["sku"], "supplier": product["supplier"], "store": rng.choice(stores)["id"], "status": status, "detail": {"qty": rng.choice([24, 48, 96, 144]), "eta_days": rng.randint(1, 6), "delay_days": rng.randint(2, 9) if status == "delayed" else 0}, "cause": incident["id"] if incident else None, "fresh": i >= int(n_ship * .75)})
    reviews = []
    for i in range(80 * scale):
        product = rng.choice(products)
        who = rng.choice(["Pat", "Sam", "Lee", "Ana", "Raj", "Kim"])
        contact = rng.choice(["", "", "", f" You can reach me at {who.lower()}{rng.randint(10, 99)}@example.com.", f" Call me on 555-01{rng.randint(10, 99)}."])
        opinion = rng.choice(["Great value and fresh.", "Arrived late but fine.", "The package was damaged.", "Good price, will buy again.", "Out of stock too often."])
        reviews.append({"id": f"REV-{i + 1:04d}", "sku": product["sku"], "text": f"Customer review of {product['name']}: {opinion}{contact}"})
    notes = [{"id": f"NOTE-{i + 1:03d}", "store": store["id"], "text": f"Store manager note for {store['name']}: pickup demand is high on weekends and the {rng.choice(cats)} aisle is restocked every morning."} for i, store in enumerate(stores)]
    return {"suppliers": suppliers, "stores": stores, "products": products, "inventory": inventory, "shipments": shipments, "incidents": incidents, "reviews": reviews, "notes": notes, "policies": [{"id": i, "title": title, "text": text} for i, title, text in POLICIES], "scale": scale, "sup_by_id": sup_by_id}


def write(data, folder):
    """Write structured CSV, semi-structured JSON, and unstructured text files."""
    os.makedirs(folder, exist_ok=True)
    for filename, key in (("products.csv", "products"), ("stores.csv", "stores"), ("suppliers.csv", "suppliers"), ("inventory.csv", "inventory")):
        rows = data[key]
        with open(os.path.join(folder, filename), "w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    with open(os.path.join(folder, "shipments.json"), "w", encoding="utf-8") as stream:
        json.dump(data["shipments"], stream, indent=1)
    for filename, rows, render in (
        ("incidents.txt", data["incidents"], lambda row: f"{row['id']} | {row['supplier']} | {row['type']} | fresh={row['fresh']} | {row['text']}"),
        ("reviews.txt", data["reviews"], lambda row: f"{row['id']} | {row['sku']} | {row['text']}"),
        ("notes.txt", data["notes"], lambda row: f"{row['id']} | {row['store']} | {row['text']}"),
        ("policies.txt", data["policies"], lambda row: f"{row['id']} | {row['title']} | {row['text']}"),
    ):
        with open(os.path.join(folder, filename), "w", encoding="utf-8") as stream:
            stream.write("\n".join(render(row) for row in rows))
