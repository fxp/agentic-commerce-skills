"""Product catalog for the mock merchant "Alpine Outfitters".

This stands in for the Merchant Center product feed that UCP discovery indexes.
All money values are integers in the currency's minor units (cents), per UCP.
"""
from __future__ import annotations

CURRENCY = "EUR"

# id -> product. `price` is integer minor units (cents). `stock` gates checkout.
PRODUCTS: dict[str, dict] = {
    "sku_8821": {
        "id": "sku_8821",
        "title": "Trail Runner GTX",
        "description": "Waterproof Gore-Tex trail running shoe with Vibram outsole.",
        "price": 11900,
        "availability": "in_stock",
        "stock": 24,
        "gtin": "0192837465821",
        "brand": "Alpine",
        "category": "footwear",
        "image": "👟",
        "tags": ["shoe", "running", "trail", "waterproof", "gtx", "hiking"],
    },
    "sku_4410": {
        "id": "sku_4410",
        "title": "Summit 45L Backpack",
        "description": "Lightweight 45-litre alpine backpack with hydration sleeve.",
        "price": 16500,
        "availability": "in_stock",
        "stock": 12,
        "gtin": "0192837465410",
        "brand": "Alpine",
        "category": "packs",
        "image": "🎒",
        "tags": ["backpack", "pack", "hiking", "climbing", "45l", "travel"],
    },
    "sku_2030": {
        "id": "sku_2030",
        "title": "Merino Base Layer",
        "description": "200gsm merino wool long-sleeve base layer, unisex.",
        "price": 7900,
        "availability": "in_stock",
        "stock": 60,
        "gtin": "0192837462030",
        "brand": "Alpine",
        "category": "apparel",
        "image": "👕",
        "tags": ["shirt", "base layer", "merino", "wool", "apparel", "thermal"],
    },
    "sku_7702": {
        "id": "sku_7702",
        "title": "Insulated Down Jacket",
        "description": "800-fill responsibly sourced down jacket, packs into its pocket.",
        "price": 22900,
        "availability": "in_stock",
        "stock": 8,
        "gtin": "0192837467702",
        "brand": "Alpine",
        "category": "apparel",
        "image": "🧥",
        "tags": ["jacket", "down", "insulated", "warm", "winter", "apparel"],
    },
    "sku_9001": {
        "id": "sku_9001",
        "title": "Carbon Trekking Poles",
        "description": "Foldable carbon-fibre trekking poles, pair, 220g each.",
        "price": 13500,
        "availability": "low_stock",
        "stock": 3,
        "gtin": "0192837469001",
        "brand": "Alpine",
        "category": "gear",
        "image": "🥢",
        "tags": ["poles", "trekking", "hiking", "carbon", "gear"],
    },
    "sku_5567": {
        "id": "sku_5567",
        "title": "Headlamp 400",
        "description": "400-lumen rechargeable headlamp, IPX7, red night mode.",
        "price": 4900,
        "availability": "in_stock",
        "stock": 40,
        "gtin": "0192837465567",
        "brand": "Alpine",
        "category": "gear",
        "image": "🔦",
        "tags": ["headlamp", "light", "torch", "rechargeable", "gear", "camping"],
    },
}

# Promo codes -> percentage off the subtotal (basis points handled in store).
PROMO_CODES: dict[str, dict] = {
    "SAVE10": {"display_text": "SAVE10", "percent_off": 10},
    "ALPINE20": {"display_text": "ALPINE20", "percent_off": 20},
}


def public_product(p: dict) -> dict:
    """The shape an agent receives from discovery (no internal stock count)."""
    return {
        "item": {"id": p["id"], "title": p["title"], "price": p["price"]},
        "description": p["description"],
        "availability": p["availability"],
        "image": p["image"],
        "merchant_profile": "http://127.0.0.1:8000/.well-known/ucp",
    }


def search(query: str, limit: int = 10) -> list[dict]:
    q = (query or "").lower().strip()
    if not q:
        results = list(PRODUCTS.values())
    else:
        terms = q.split()
        scored = []
        for p in PRODUCTS.values():
            haystack = " ".join(
                [p["title"].lower(), p["description"].lower(), " ".join(p["tags"])]
            )
            score = sum(1 for t in terms if t in haystack)
            if score:
                scored.append((score, p))
        scored.sort(key=lambda x: -x[0])
        results = [p for _, p in scored]
    return [public_product(p) for p in results[:limit]]
