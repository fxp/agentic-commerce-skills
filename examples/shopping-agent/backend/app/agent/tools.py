"""Agent tools — each one drives a real UCP endpoint on the mock merchant.

The tools are the executable counterpart of the SKILL.md files:

  discovery   -> search_products, get_merchant_profile
  identity    -> set_identity
  checkout    -> create_checkout_session, update_cart, get_checkout_session,
                 cancel_checkout
  fulfillment -> set_shipping_address, select_shipping_option
  discount    -> apply_discount
  payment     -> authorize_payment   (AP2 mandate, Ed25519-signed, amount-bound)
  checkout    -> complete_checkout
  orders      -> get_order, request_adjustment

PUT is full-replace in UCP, so the mutating tools first GET the current session and
overlay the change before PUTting the whole object back — the caller never has to
resend untouched fields, but the protocol contract is honoured.
"""
from __future__ import annotations

import uuid

import httpx
from langchain_core.tools import tool

from .. import ap2
from ..config import settings

_client = httpx.AsyncClient(timeout=30)

# session_id -> signed AP2 PaymentMandate awaiting completion
_pending_mandates: dict[str, dict] = {}


def _headers(extra: dict | None = None) -> dict:
    h = {
        "UCP-Agent": f'profile="{settings.platform_ucp_profile}"',
        "Request-Id": str(uuid.uuid4()),
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if extra:
        h.update(extra)
    return h


def _base() -> str:
    return settings.merchant_base_url.rstrip("/")


def _money(amount: int, currency: str = "EUR") -> str:
    return f"{amount / 100:.2f} {currency}"


def _summarize_session(s: dict) -> dict:
    """Compact view for the LLM (full state is polled by the UI separately)."""
    totals = {t["type"]: t["amount"] for t in s.get("totals", [])}
    return {
        "session_id": s["id"],
        "status": s["status"],
        "currency": s.get("currency"),
        "line_items": [
            {
                "id": li["id"],
                "title": li["item"].get("title", li["item"]["id"]),
                "quantity": li["quantity"],
            }
            for li in s.get("line_items", [])
        ],
        "totals_display": {
            t["type"]: _money(t["amount"], s.get("currency", "EUR"))
            for t in s.get("totals", [])
        },
        "total_amount": totals.get("total"),
        "messages": [
            {"content": m["content"], "severity": m["severity"]}
            for m in s.get("messages", [])
        ],
        "shipping_options": _shipping_options(s),
        "order": s.get("order"),
    }


def _shipping_options(s: dict) -> list[dict]:
    opts = []
    for method in s.get("fulfillment", {}).get("methods", []):
        for grp in method.get("groups", []):
            for o in grp.get("options", []):
                amt = o["totals"][0]["amount"] if o.get("totals") else 0
                opts.append(
                    {
                        "id": o["id"],
                        "title": o["title"],
                        "description": o.get("description", ""),
                        "price": _money(amt),
                        "selected": grp.get("selected_option_id") == o["id"],
                    }
                )
    return opts


async def _get_session_raw(session_id: str) -> dict:
    r = await _client.get(f"{_base()}/checkout-sessions/{session_id}", headers=_headers())
    return r.json()


async def _put_full(session_id: str, overlay: dict) -> dict:
    """GET current session, overlay changes, PUT the full object (full-replace)."""
    cur = await _get_session_raw(session_id)
    body = {
        "line_items": [
            {"id": li["id"], "item": {"id": li["item"]["id"]}, "quantity": li["quantity"]}
            for li in cur.get("line_items", [])
        ],
        "buyer": cur.get("buyer"),
        "fulfillment": cur.get("fulfillment", {"methods": []}),
        "payment": cur.get("payment", {"instruments": []}),
        "discount_codes": cur.get("discount_codes", []),
    }
    body.update(overlay)
    r = await _client.put(
        f"{_base()}/checkout-sessions/{session_id}",
        headers=_headers(),
        json=body,
    )
    return r.json()


# --------------------------------------------------------------------------- #
# Discovery
# --------------------------------------------------------------------------- #
@tool
async def search_products(query: str) -> dict:
    """Search the merchant's product catalog (UCP discovery / feed).
    Returns matching items with their id, title and price (price is in minor units, e.g. cents).
    Use the returned item ids when creating a checkout session."""
    r = await _client.get(f"{_base()}/feed", params={"q": query}, headers=_headers())
    data = r.json()
    items = [
        {
            "item_id": x["item"]["id"],
            "title": x["item"]["title"],
            "price": _money(x["item"]["price"], data.get("currency", "EUR")),
            "availability": x.get("availability"),
            "description": x.get("description"),
            "image": x.get("image"),
        }
        for x in data.get("results", [])
    ]
    return {"results": items, "count": len(items)}


@tool
async def get_merchant_profile() -> dict:
    """Read the merchant's /.well-known/ucp profile: declared capabilities, payment
    handlers and identity (guest/oauth) configuration."""
    r = await _client.get("http://127.0.0.1:8000/.well-known/ucp", headers=_headers())
    return r.json()


# --------------------------------------------------------------------------- #
# Identity
# --------------------------------------------------------------------------- #
@tool
async def set_identity(mode: str = "guest", scopes: str = "") -> dict:
    """Establish buyer identity (UCP identity_linking). mode is 'guest' or 'oauth'.
    Default to 'guest' unless saved addresses / order history are needed. For 'oauth',
    the user consents in their browser and a least-privilege bearer token is returned."""
    if mode == "oauth":
        return {
            "mode": "oauth",
            "access_token": "tok_" + uuid.uuid4().hex[:12],
            "token_type": "Bearer",
            "expires_in": 3600,
            "scope": scopes or "profile addresses",
            "note": "User consented in browser (simulated). Token carried on checkout.",
        }
    return {"mode": "guest", "note": "Provide buyer fields inline on the session."}


# --------------------------------------------------------------------------- #
# Checkout session (cart = line_items)
# --------------------------------------------------------------------------- #
@tool
async def create_checkout_session(items: list[dict]) -> dict:
    """Create a UCP checkout session. `items` is a list like
    [{"item_id": "sku_8821", "quantity": 2}]. Returns the session id, status and totals.
    The cart IS the session's line_items."""
    line_items = [
        {"item": {"id": it["item_id"]}, "quantity": int(it.get("quantity", 1))}
        for it in items
    ]
    r = await _client.post(
        f"{_base()}/checkout-sessions",
        headers=_headers({"Idempotency-Key": str(uuid.uuid4())}),
        json={"line_items": line_items},
    )
    return _summarize_session(r.json())


@tool
async def get_checkout_session(session_id: str) -> dict:
    """Fetch the current state of a checkout session (status, totals, messages)."""
    return _summarize_session(await _get_session_raw(session_id))


@tool
async def update_cart(session_id: str, items: list[dict]) -> dict:
    """Replace the cart's line items. `items` is [{"item_id": "...", "quantity": N}].
    Use to add/remove items or change quantities. Quantity 0 removes an item."""
    line_items = [
        {"item": {"id": it["item_id"]}, "quantity": int(it.get("quantity", 1))}
        for it in items
        if int(it.get("quantity", 1)) > 0
    ]
    return _summarize_session(await _put_full(session_id, {"line_items": line_items}))


@tool
async def set_shipping_address(
    session_id: str,
    full_name: str,
    email: str,
    street_address: str,
    city: str,
    postal_code: str,
    country: str,
    region: str = "",
) -> dict:
    """Set the buyer and shipping destination on the session (identity + fulfillment).
    The merchant responds with available shipping options and their prices — present
    these to the user. `country` is a 2-letter code (e.g. DE)."""
    parts = full_name.split(" ", 1)
    buyer = {
        "first_name": parts[0],
        "last_name": parts[1] if len(parts) > 1 else "",
        "email": email,
    }
    fulfillment = {
        "methods": [
            {
                "type": "shipping",
                "destinations": [
                    {
                        "street_address": street_address,
                        "address_locality": city,
                        "address_region": region,
                        "postal_code": postal_code,
                        "address_country": country,
                    }
                ],
                "groups": [{"id": "grp_1"}],
            }
        ]
    }
    s = await _put_full(session_id, {"buyer": buyer, "fulfillment": fulfillment})
    return _summarize_session(s)


@tool
async def select_shipping_option(session_id: str, option_id: str) -> dict:
    """Select a shipping option (e.g. 'opt_std' or 'opt_exp') returned by
    set_shipping_address. Updates the fulfillment cost in the totals."""
    cur = await _get_session_raw(session_id)
    fulfillment = cur.get("fulfillment", {"methods": []})
    for method in fulfillment.get("methods", []):
        for grp in method.get("groups", []):
            grp["selected_option_id"] = option_id
    return _summarize_session(await _put_full(session_id, {"fulfillment": fulfillment}))


@tool
async def apply_discount(session_id: str, code: str) -> dict:
    """Apply a promo/discount code to the session. The new totals reflect the discount,
    or a recoverable message explains why the code was rejected."""
    cur = await _get_session_raw(session_id)
    codes = list(cur.get("discount_codes", []))
    if code not in codes:
        codes.append(code)
    return _summarize_session(await _put_full(session_id, {"discount_codes": codes}))


# --------------------------------------------------------------------------- #
# Payment (AP2) + complete
# --------------------------------------------------------------------------- #
@tool
async def authorize_payment(session_id: str, payment_handler: str = "google_pay") -> dict:
    """Build the AP2 payment authorization for the session's CURRENT total. This signs
    an Ed25519 PaymentMandate bound to the exact amount (proof of user consent) and
    attaches the payment instrument. Call this AFTER the user has confirmed the total.
    It does NOT place the order — call complete_checkout next."""
    s = await _get_session_raw(session_id)
    if s.get("status") != "ready_for_complete":
        return {
            "error": "session not ready_for_complete",
            **_summarize_session(s),
        }
    total = next((t["amount"] for t in s["totals"] if t["type"] == "total"), 0)
    currency = s.get("currency", "EUR")
    line_items = [
        {"item_id": li["item"]["id"], "quantity": li["quantity"]}
        for li in s.get("line_items", [])
    ]
    mandate = ap2.agent_signer.sign_mandate(
        mandate_type="PaymentMandate",
        amount=total,
        currency=currency,
        merchant_did=ap2.MERCHANT_DID,
        line_items=line_items,
        presence="human_present",
    )
    _pending_mandates[session_id] = mandate
    instrument = {
        "id": "pi_1",
        "handler_id": payment_handler,
        "type": "card",
        "selected": True,
        "display": {"brand": "visa", "last4": "4242"},
        "credential": {"type": "network_token", "token": "***"},
    }
    await _put_full(session_id, {"payment": {"instruments": [instrument]}})
    return {
        "authorized": True,
        "handler": payment_handler,
        "amount": _money(total, currency),
        "mandate_id": mandate["payload"]["id"],
        "signer_did": mandate["payload"]["signer_did"],
        "alg": mandate["alg"],
        "bound_amount_minor_units": total,
        "note": "Ed25519 PaymentMandate signed and bound to this exact total. "
        "Now call complete_checkout to place the order.",
    }


@tool
async def complete_checkout(session_id: str) -> dict:
    """Place the order: POST the checkout session /complete with the AP2 PaymentMandate
    and an Idempotency-Key. The merchant verifies the Ed25519 signature and that the
    mandate amount matches the session total, then returns the order. Call this only
    after the user has confirmed the total. It is self-contained: it reuses the mandate
    from authorize_payment when present, or signs a fresh one bound to the current total,
    and ensures a payment instrument is attached — so it is correct regardless of order."""
    s = await _get_session_raw(session_id)
    if s.get("status") != "ready_for_complete":
        return {"error": "session not ready_for_complete", **_summarize_session(s)}

    total = next((t["amount"] for t in s["totals"] if t["type"] == "total"), 0)
    currency = s.get("currency", "EUR")

    # Reuse the authorized mandate only if it still matches the total; else re-sign.
    mandate = _pending_mandates.get(session_id)
    if not mandate or mandate["payload"]["amount"] != total:
        mandate = ap2.agent_signer.sign_mandate(
            mandate_type="PaymentMandate",
            amount=total,
            currency=currency,
            merchant_did=ap2.MERCHANT_DID,
            line_items=[
                {"item_id": li["item"]["id"], "quantity": li["quantity"]}
                for li in s.get("line_items", [])
            ],
            presence="human_present",
        )

    # Ensure a payment instrument is attached (idempotent if authorize_payment ran).
    if not s.get("payment", {}).get("instruments"):
        instrument = {
            "id": "pi_1",
            "handler_id": "google_pay",
            "type": "card",
            "selected": True,
            "display": {"brand": "visa", "last4": "4242"},
            "credential": {"type": "network_token", "token": "***"},
        }
        s = await _put_full(session_id, {"payment": {"instruments": [instrument]}})
        s = await _get_session_raw(session_id)

    body = {
        "payment": s.get("payment", {"instruments": []}),
        "signals": {"payment_mandate": mandate},
    }
    r = await _client.post(
        f"{_base()}/checkout-sessions/{session_id}/complete",
        headers=_headers({"Idempotency-Key": "complete-" + session_id}),
        json=body,
    )
    res = r.json()
    if res.get("status") == "completed":
        _pending_mandates.pop(session_id, None)
    return _summarize_session(res)


@tool
async def cancel_checkout(session_id: str) -> dict:
    """Abandon / cancel an in-progress checkout session."""
    r = await _client.post(
        f"{_base()}/checkout-sessions/{session_id}/cancel", headers=_headers()
    )
    return _summarize_session(r.json())


# --------------------------------------------------------------------------- #
# Orders
# --------------------------------------------------------------------------- #
@tool
async def get_order(order_id: str) -> dict:
    """Get an order's status and fulfillment events (created/shipped/delivered) with
    tracking number. Use to answer 'where is my order'."""
    r = await _client.get(f"{_base()}/orders/{order_id}", headers=_headers())
    o = r.json()
    if o.get("error"):
        return o
    events = o.get("fulfillment", {}).get("events", [])
    return {
        "order_id": o["id"],
        "label": o.get("label"),
        "status": o.get("latest_status"),
        "currency": o.get("currency"),
        "total": _money(o["totals"][0]["amount"], o.get("currency", "EUR")),
        "events": [
            {
                "type": e["type"],
                "occurred_at": e["occurred_at"],
                "tracking_number": e.get("tracking_number"),
                "tracking_url": e.get("tracking_url"),
                "description": e.get("description"),
            }
            for e in events
        ],
        "adjustments": o.get("adjustments", []),
        "permalink_url": o.get("permalink_url"),
    }


@tool
async def request_adjustment(
    order_id: str, adjustment_type: str, line_item_ids: list[str] | None = None, reason: str = ""
) -> dict:
    """Request a post-sale adjustment on an order. `adjustment_type` is one of
    'cancellation', 'return', or 'refund'. A cancellation on an already-shipped order is
    automatically converted to a return (UCP rule)."""
    r = await _client.post(
        f"{_base()}/orders/{order_id}/adjustments",
        headers=_headers(),
        json={
            "type": adjustment_type,
            "line_items": line_item_ids or [],
            "reason": reason,
        },
    )
    data = r.json()
    if data.get("error"):
        return data
    adj = data["adjustment"]
    return {
        "adjustment_id": adj["id"],
        "type": adj["type"],
        "status": adj["status"],
        "description": adj["description"],
        "order_status": data["order"].get("latest_status"),
    }


ALL_TOOLS = [
    search_products,
    get_merchant_profile,
    set_identity,
    create_checkout_session,
    get_checkout_session,
    update_cart,
    set_shipping_address,
    select_shipping_option,
    apply_discount,
    authorize_payment,
    complete_checkout,
    cancel_checkout,
    get_order,
    request_adjustment,
]
