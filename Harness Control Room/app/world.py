"""Seeded synthetic retail world used by all tools."""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any


def build_world() -> dict[str, Any]:
    """Create the deterministic synthetic data set."""
    rng = random.Random(7)
    regions = ("West", "Central", "East")
    stores = {f"S-{1001+i}": {"id": f"S-{1001+i}", "region": regions[i % 3]} for i in range(8)}
    categories = ("grocery", "home", "electronics", "apparel", "toys")
    skus = {
        f"SKU-{i+1:03d}": {"id": f"SKU-{i+1:03d}", "name": f"Item {i+1}",
                           "price": round(2.5 + rng.random() * 197, 2), "category": categories[i % 5]}
        for i in range(30)
    }
    stock = {sid: {sku: rng.randint(0, 80) for sku in skus} for sid in stores}
    carriers = ["FastRoute", "ShipMate", "QuickHaul"]
    statuses = ("processing", "shipped", "delivered", "delayed")
    base = date(2026, 12, 1)
    orders: dict[str, Any] = {}
    sku_ids = list(skus)
    for i in range(60):
        selected = rng.sample(sku_ids, rng.randint(1, 3))
        orders[f"O-{5001+i}"] = {
            "id": f"O-{5001+i}", "customer_id": f"C-{2001+i:04d}",
            "store_id": list(stores)[i % 8], "sku_ids": selected,
            "status": statuses[i % 4], "carrier": carriers[i % 3],
            "promised_date": str(base + timedelta(days=i % 9)),
            "total": round(sum(skus[x]["price"] for x in selected), 2),
        }
    policies = [
        "Returns are accepted within 30 days with proof of purchase.",
        "Electronics returns are accepted within 14 days.",
        "Price matches require an identical in-stock item.",
        "Online price matches exclude marketplace sellers.",
        "Refunds above the configured threshold require approval.",
        "Approved refunds return to the original payment method.",
        "Delayed deliveries may be rescheduled at no charge.",
        "Carrier delays do not guarantee a delivery date.",
        "Damaged items qualify for refund or replacement.",
        "Damage claims require the related order number.",
        "Perishable items are refundable when damaged.",
        "Customer data must not be exposed in responses.",
    ]
    return {"stores": stores, "skus": skus, "stock": stock, "orders": orders,
            "carriers": carriers, "policies": policies, "tickets": []}


WORLD = build_world()


def reset_world() -> None:
    """Reset mutable world state while preserving the shared object."""
    WORLD.clear()
    WORLD.update(build_world())
