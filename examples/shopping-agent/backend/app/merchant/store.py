"""In-memory UCP merchant state: checkout sessions + orders.

Implements the business rules the SKILL.md files document:
  * checkout = the line_items of a session (no separate cart object)
  * PUT is full-replace (callers must resend every field they want to keep)
  * authoritative totals: subtotal | fulfillment | discount | tax | total
  * recoverable vs unrecoverable messages
  * status progression -> ready_for_complete -> completed
  * complete verifies the AP2 payment mandate (amount-bound, single-use)
  * orders emit created/shipped/delivered events that advance over wall-clock time
"""
from __future__ import annotations

import time
import uuid

from .. import ap2
from . import catalog

TAX_RATE = 0.19  # German VAT, applied to (subtotal + fulfillment - discount)

# Fulfillment options offered once a destination is known.
_SHIP_OPTIONS = [
    {"id": "opt_std", "title": "Standard", "description": "5 business days", "amount": 0},
    {"id": "opt_exp", "title": "Express", "description": "1–2 business days", "amount": 990},
]

# Order lifecycle timing (seconds after creation) for the live demo.
_SHIPPED_AFTER = 12
_DELIVERED_AFTER = 30

_SESSIONS: dict[str, dict] = {}
_ORDERS: dict[str, dict] = {}
_IDEMPOTENCY: dict[str, str] = {}  # idempotency-key -> order id


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# --------------------------------------------------------------------------- #
# Totals / pricing
# --------------------------------------------------------------------------- #
def _recompute(session: dict) -> None:
    """Recompute line item totals, the session totals array, and the status."""
    messages: list[dict] = []
    subtotal = 0
    for li in session["line_items"]:
        prod = catalog.PRODUCTS.get(li["item"]["id"])
        if not prod:
            messages.append(
                {
                    "type": "error",
                    "code": "line_item.unknown",
                    "path": f"$.line_items[{li['id']}]",
                    "content": f"Unknown item {li['item']['id']}",
                    "severity": "unrecoverable",
                }
            )
            continue
        # refresh display fields from catalog
        li["item"]["title"] = prod["title"]
        li["item"]["price"] = prod["price"]
        li["item"]["image"] = prod["image"]
        qty = li["quantity"]
        if qty > prod["stock"]:
            messages.append(
                {
                    "type": "error",
                    "code": "inventory.insufficient",
                    "path": f"$.line_items[{li['id']}].quantity",
                    "content": f"Only {prod['stock']} of {prod['title']} in stock",
                    "severity": "recoverable",
                }
            )
        line_total = prod["price"] * qty
        li["totals"] = [{"type": "subtotal", "amount": line_total}]
        subtotal += line_total

    # fulfillment cost from the selected option
    fulfillment_cost = 0
    has_destination = False
    has_option = False
    for method in session.get("fulfillment", {}).get("methods", []):
        if method.get("destinations"):
            has_destination = True
        for grp in method.get("groups", []):
            sel = grp.get("selected_option_id")
            if sel:
                # authoritative price from the canonical option table
                opt_amt = next(
                    (o["amount"] for o in _SHIP_OPTIONS if o["id"] == sel), None
                )
                if opt_amt is not None:
                    has_option = True
                    fulfillment_cost += opt_amt

    # discount
    discount_amount = 0
    applied_codes: list[str] = []
    for code in session.get("discount_codes", []):
        promo = catalog.PROMO_CODES.get(code.upper())
        if promo:
            discount_amount += round(subtotal * promo["percent_off"] / 100)
            applied_codes.append(promo["display_text"])
        else:
            messages.append(
                {
                    "type": "error",
                    "code": "discount.invalid",
                    "path": "$.discount_codes",
                    "content": f"Promo code '{code}' is not valid or has expired",
                    "severity": "recoverable",
                }
            )

    taxable = max(0, subtotal + fulfillment_cost - discount_amount)
    tax = round(taxable * TAX_RATE)
    total = subtotal + fulfillment_cost - discount_amount + tax

    totals = [{"type": "subtotal", "display_text": "Subtotal", "amount": subtotal}]
    if discount_amount:
        totals.append(
            {
                "type": "discount",
                "display_text": ", ".join(applied_codes) or "Discount",
                "amount": -discount_amount,
            }
        )
    totals.append(
        {"type": "fulfillment", "display_text": "Shipping", "amount": fulfillment_cost}
    )
    totals.append({"type": "tax", "display_text": "Tax (19%)", "amount": tax})
    totals.append({"type": "total", "display_text": "Total", "amount": total})
    session["totals"] = totals

    # buyer completeness
    buyer = session.get("buyer") or {}
    has_buyer = bool(buyer.get("email"))
    if not has_buyer:
        messages.append(
            {
                "type": "error",
                "code": "buyer.email.missing",
                "path": "$.buyer.email",
                "content": "Buyer email is required",
                "severity": "recoverable",
            }
        )

    session["messages"] = messages

    # status
    unrecoverable = any(m["severity"] == "unrecoverable" for m in messages)
    recoverable = any(m["severity"] == "recoverable" for m in messages)
    if session["status"] in ("completed", "canceled"):
        pass
    elif unrecoverable:
        session["status"] = "requires_escalation"
    elif (
        has_buyer
        and has_destination
        and has_option
        and not recoverable
        and session["line_items"]
    ):
        session["status"] = "ready_for_complete"
    else:
        session["status"] = "incomplete"


def _public(session: dict) -> dict:
    """The checkout-session JSON returned to the agent."""
    out = {
        "ucp": {"version": "2026-04-08", "status": "success"},
        "id": session["id"],
        "status": session["status"],
        "currency": catalog.CURRENCY,
        "messages": session["messages"],
        "line_items": session["line_items"],
        "totals": session["totals"],
        "buyer": session.get("buyer"),
        "fulfillment": session.get("fulfillment", {"methods": []}),
        "payment": {"instruments": session.get("payment", {}).get("instruments", [])},
        "discount_codes": session.get("discount_codes", []),
        "continue_url": f"http://127.0.0.1:8000/checkout/{session['id']}",
    }
    if session.get("order_id"):
        order = _ORDERS[session["order_id"]]
        out["order"] = {
            "id": order["id"],
            "label": order["label"],
            "permalink_url": order["permalink_url"],
        }
    return out


# --------------------------------------------------------------------------- #
# Session operations (the five real endpoints)
# --------------------------------------------------------------------------- #
def create_session(body: dict) -> dict:
    sid = _new_id("cs")
    line_items = []
    for i, li in enumerate(body.get("line_items", []), start=1):
        item_id = li.get("item", {}).get("id") or li.get("id")
        line_items.append(
            {
                "id": li.get("id") or f"li_{i}",
                "item": {"id": item_id},
                "quantity": int(li.get("quantity", 1)),
            }
        )
    session = {
        "id": sid,
        "status": "incomplete",
        "line_items": line_items,
        "buyer": body.get("buyer"),
        "fulfillment": body.get("fulfillment", {"methods": []}),
        "payment": body.get("payment", {"instruments": []}),
        "discount_codes": body.get("discount_codes", []),
        "messages": [],
        "totals": [],
        "order_id": None,
    }
    _SESSIONS[sid] = session
    _recompute(session)
    return _public(session)


def get_session(sid: str) -> dict | None:
    session = _SESSIONS.get(sid)
    return _public(session) if session else None


def update_session(sid: str, body: dict) -> dict | None:
    """PUT = full replace. Whatever the caller omits is dropped."""
    session = _SESSIONS.get(sid)
    if not session:
        return None
    if session["status"] in ("completed", "canceled"):
        return _public(session)

    # full-replace of the editable surface
    line_items = []
    for i, li in enumerate(body.get("line_items", []), start=1):
        item_id = li.get("item", {}).get("id") or li.get("id")
        line_items.append(
            {
                "id": li.get("id") or f"li_{i}",
                "item": {"id": item_id},
                "quantity": int(li.get("quantity", 1)),
            }
        )
    session["line_items"] = line_items
    session["buyer"] = body.get("buyer")
    session["discount_codes"] = body.get("discount_codes", [])
    session["payment"] = body.get("payment", {"instruments": []})

    # Fulfillment: caller sends destinations + selections; merchant attaches the
    # available options (priced) for each group.
    fulfillment = body.get("fulfillment", {"methods": []})
    for method in fulfillment.get("methods", []):
        line_ids = method.get("line_item_ids") or [li["id"] for li in line_items]
        groups = method.get("groups") or [{"id": "grp_1"}]
        for grp in groups:
            grp.setdefault("id", "grp_1")
            grp["line_item_ids"] = line_ids
            grp["options"] = [
                {
                    "id": o["id"],
                    "title": o["title"],
                    "description": o["description"],
                    "totals": [{"type": "fulfillment", "amount": o["amount"]}],
                }
                for o in _SHIP_OPTIONS
            ]
        method["groups"] = groups
    session["fulfillment"] = fulfillment

    _recompute(session)
    return _public(session)


def complete_session(
    sid: str, body: dict, idempotency_key: str | None
) -> tuple[dict | None, int]:
    session = _SESSIONS.get(sid)
    if not session:
        return None, 404

    # idempotency: same key returns the same order, never double-charges
    if idempotency_key and idempotency_key in _IDEMPOTENCY:
        session["order_id"] = _IDEMPOTENCY[idempotency_key]
        return _public(session), 200

    if session["status"] == "completed":
        return _public(session), 200

    _recompute(session)
    if session["status"] != "ready_for_complete":
        session["messages"].append(
            {
                "type": "error",
                "code": "session.not_ready",
                "content": "Session is not ready_for_complete; resolve messages first",
                "severity": "recoverable",
            }
        )
        return _public(session), 409

    total = next(t["amount"] for t in session["totals"] if t["type"] == "total")

    # payment + AP2 mandate verification
    payment = body.get("payment", session.get("payment", {}))
    instruments = payment.get("instruments", [])
    if not instruments:
        session["messages"].append(
            {
                "type": "error",
                "code": "payment.missing",
                "content": "No payment instrument attached",
                "severity": "recoverable",
            }
        )
        return _public(session), 402
    session["payment"] = payment

    mandate = (body.get("signals") or {}).get("payment_mandate") or payment.get(
        "payment_mandate"
    )
    if not mandate:
        session["messages"].append(
            {
                "type": "error",
                "code": "ap2.mandate.missing",
                "content": "AP2 PaymentMandate required to prove consent",
                "severity": "recoverable",
            }
        )
        return _public(session), 402

    ok, reason = ap2.verify_mandate(mandate, expected_amount=total, currency=catalog.CURRENCY)
    if not ok:
        session["messages"].append(
            {
                "type": "error",
                "code": "ap2.mandate.invalid",
                "content": f"Payment consent rejected: {reason}",
                "severity": "recoverable",
            }
        )
        return _public(session), 402

    # decrement stock + create order
    for li in session["line_items"]:
        prod = catalog.PRODUCTS.get(li["item"]["id"])
        if prod:
            prod["stock"] = max(0, prod["stock"] - li["quantity"])

    order = _create_order(session, total)
    session["order_id"] = order["id"]
    session["status"] = "completed"
    if idempotency_key:
        _IDEMPOTENCY[idempotency_key] = order["id"]
    return _public(session), 200


def cancel_session(sid: str) -> dict | None:
    session = _SESSIONS.get(sid)
    if not session:
        return None
    if session["status"] not in ("completed",):
        session["status"] = "canceled"
    return _public(session)


# --------------------------------------------------------------------------- #
# Orders
# --------------------------------------------------------------------------- #
_order_seq = 1041


def _create_order(session: dict, total: int) -> dict:
    global _order_seq
    _order_seq += 1
    oid = _new_id("ord")
    line_items = []
    for li in session["line_items"]:
        prod = catalog.PRODUCTS[li["item"]["id"]]
        line_items.append(
            {
                "id": li["id"],
                "item": {
                    "id": prod["id"],
                    "title": prod["title"],
                    "price": prod["price"],
                    "image": prod["image"],
                },
                "quantity": {"total": li["quantity"], "fulfilled": 0, "original": li["quantity"]},
                "totals": li["totals"],
                "status": "confirmed",
            }
        )
    order = {
        "id": oid,
        "label": f"#{_order_seq}",
        "checkout_id": session["id"],
        "created_at": time.time(),
        "created_time": _now_iso(),
        "currency": catalog.CURRENCY,
        "line_items": line_items,
        "totals": [{"type": "total", "amount": total}],
        "permalink_url": f"http://127.0.0.1:8000/orders/{oid}",
        "adjustments": [],
    }
    _ORDERS[oid] = order
    return order


def _fulfillment_events(order: dict) -> list[dict]:
    """Synthesize created/shipped/delivered events from elapsed wall-clock time."""
    elapsed = time.time() - order["created_at"]
    events = [
        {
            "id": "fe_created",
            "occurred_at": order["created_time"],
            "type": "created",
            "line_items": [li["id"] for li in order["line_items"]],
            "description": "Order created",
        }
    ]
    canceled = any(a["type"] == "cancellation" for a in order["adjustments"])
    if canceled:
        return events
    if elapsed >= _SHIPPED_AFTER:
        events.append(
            {
                "id": "fe_shipped",
                "occurred_at": _now_iso(),
                "type": "shipped",
                "line_items": [li["id"] for li in order["line_items"]],
                "tracking_number": "DHL-" + order["id"][-6:].upper(),
                "tracking_url": "https://www.dhl.com/track?n=DHL-" + order["id"][-6:].upper(),
                "description": "Shipped via DHL",
            }
        )
    if elapsed >= _DELIVERED_AFTER:
        events.append(
            {
                "id": "fe_delivered",
                "occurred_at": _now_iso(),
                "type": "delivered",
                "line_items": [li["id"] for li in order["line_items"]],
                "description": "Delivered",
            }
        )
    return events


def _order_public(order: dict) -> dict:
    events = _fulfillment_events(order)
    latest = events[-1]["type"]
    fulfilled = latest in ("delivered",)
    for li in order["line_items"]:
        if latest == "delivered":
            li["quantity"]["fulfilled"] = li["quantity"]["total"]
        elif latest == "shipped":
            li["quantity"]["fulfilled"] = 0
    out = dict(order)
    out.pop("created_at", None)
    out["fulfillment"] = {"events": events}
    out["latest_status"] = latest
    out["fully_delivered"] = fulfilled
    return out


def get_order(oid: str) -> dict | None:
    order = _ORDERS.get(oid)
    return _order_public(order) if order else None


def list_orders() -> list[dict]:
    return [_order_public(o) for o in _ORDERS.values()]


def create_adjustment(oid: str, adj_type: str, line_items: list[str], reason: str) -> dict | None:
    order = _ORDERS.get(oid)
    if not order:
        return None
    events = _fulfillment_events(order)
    latest = events[-1]["type"]

    effective_type = adj_type
    note = reason
    # cancel after shipped is ineligible -> convert to a return (per the skill)
    if adj_type == "cancellation" and latest in ("shipped", "delivered"):
        effective_type = "return"
        note = (reason + " ") if reason else ""
        note += "(converted from cancellation: order already shipped)"

    adj = {
        "id": _new_id("adj"),
        "type": effective_type,
        "description": note or effective_type,
        "line_items": line_items or [li["id"] for li in order["line_items"]],
        "occurred_at": _now_iso(),
        "status": "completed" if effective_type in ("cancellation", "refund") else "pending",
    }
    order["adjustments"].append(adj)
    # a completed cancellation/return triggers a refund record
    if effective_type in ("cancellation", "return"):
        refunded = sum(
            li["item"]["price"] * li["quantity"]["total"]
            for li in order["line_items"]
            if li["id"] in adj["line_items"]
        )
        order["adjustments"].append(
            {
                "id": _new_id("adj"),
                "type": "refund",
                "description": f"Refund for {effective_type}",
                "line_items": adj["line_items"],
                "amount": refunded,
                "occurred_at": _now_iso(),
                "status": "completed",
            }
        )
    return {"adjustment": adj, "order": _order_public(order)}
