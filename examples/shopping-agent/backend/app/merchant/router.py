"""FastAPI router exposing the mock merchant as a UCP REST service.

Mirrors the endpoints documented across the skills:
  GET  /.well-known/ucp                       -> merchant UCP profile
  GET  /ucp/v1/feed?q=                         -> discovery (feed/index search)
  POST /ucp/v1/checkout-sessions              -> create
  GET  /ucp/v1/checkout-sessions/{id}         -> get
  PUT  /ucp/v1/checkout-sessions/{id}         -> update (full replace)
  POST /ucp/v1/checkout-sessions/{id}/complete
  POST /ucp/v1/checkout-sessions/{id}/cancel
  GET  /ucp/v1/orders / {id}                  -> order lifecycle
  POST /ucp/v1/orders/{id}/adjustments        -> cancellation | return | refund
"""
from __future__ import annotations

from fastapi import APIRouter, Header, Request, Response

from . import catalog, store

well_known = APIRouter()
merchant = APIRouter(prefix="/ucp/v1")


@well_known.get("/.well-known/ucp")
def ucp_profile() -> dict:
    return {
        "ucp": {
            "version": "2026-04-08",
            "services": {
                "dev.ucp.shopping": {
                    "transport": "rest",
                    "endpoint": "http://127.0.0.1:8000/ucp/v1",
                    "schema": "https://ucp.dev/schemas/2026-04-08/",
                }
            },
            "capabilities": [
                "dev.ucp.shopping.checkout",
                "dev.ucp.shopping.fulfillment",
                "dev.ucp.shopping.discount",
                "dev.ucp.shopping.order",
                "dev.ucp.common.identity_linking",
            ],
            "payment_handlers": {
                "google_pay": {"type": "card", "networks": ["visa", "mastercard"]},
                "card": {"type": "card", "networks": ["visa", "mastercard", "amex"]},
            },
            "identity": {
                "modes": ["guest", "oauth"],
                "oauth": {
                    "authorization_endpoint": "http://127.0.0.1:8000/oauth/authorize",
                    "token_endpoint": "http://127.0.0.1:8000/oauth/token",
                    "scopes_supported": ["profile", "addresses", "orders.read"],
                },
            },
        },
        "merchant": {
            "name": "Alpine Outfitters",
            "did": "did:web:alpine-outfitters.example",
            "currency": catalog.CURRENCY,
        },
    }


@merchant.get("/feed")
def feed(q: str = "", limit: int = 10) -> dict:
    return {"results": catalog.search(q, limit), "currency": catalog.CURRENCY}


@merchant.post("/checkout-sessions")
async def create_checkout_session(request: Request) -> dict:
    body = await request.json()
    return store.create_session(body)


@merchant.get("/checkout-sessions/{sid}")
def get_checkout_session(sid: str, response: Response) -> dict:
    s = store.get_session(sid)
    if not s:
        response.status_code = 404
        return {"error": "session not found"}
    return s


@merchant.put("/checkout-sessions/{sid}")
async def update_checkout_session(sid: str, request: Request, response: Response) -> dict:
    body = await request.json()
    s = store.update_session(sid, body)
    if not s:
        response.status_code = 404
        return {"error": "session not found"}
    return s


@merchant.post("/checkout-sessions/{sid}/complete")
async def complete_checkout_session(
    sid: str,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict:
    body = await request.json()
    s, code = store.complete_session(sid, body, idempotency_key)
    response.status_code = code if s is None else (200 if code == 200 else code)
    if s is None:
        return {"error": "session not found"}
    return s


@merchant.post("/checkout-sessions/{sid}/cancel")
def cancel_checkout_session(sid: str, response: Response) -> dict:
    s = store.cancel_session(sid)
    if not s:
        response.status_code = 404
        return {"error": "session not found"}
    return s


@merchant.get("/orders")
def list_orders() -> dict:
    return {"orders": store.list_orders()}


@merchant.get("/orders/{oid}")
def get_order(oid: str, response: Response) -> dict:
    o = store.get_order(oid)
    if not o:
        response.status_code = 404
        return {"error": "order not found"}
    return o


@merchant.post("/orders/{oid}/adjustments")
async def create_adjustment(oid: str, request: Request, response: Response) -> dict:
    body = await request.json()
    result = store.create_adjustment(
        oid,
        adj_type=body.get("type", "cancellation"),
        line_items=body.get("line_items", []),
        reason=body.get("description", body.get("reason", "")),
    )
    if not result:
        response.status_code = 404
        return {"error": "order not found"}
    return result
