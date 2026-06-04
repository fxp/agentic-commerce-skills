# UCP Shopping Agent

A standalone **LangGraph** shopping agent wired to the
[`agentic-commerce-skills`](../agentic-commerce-skills) library, with a **mock UCP
merchant** it transacts against over real HTTP and a **React** chat front-end that
renders the live commerce state.

> Discovery → Identity → Checkout (cart · fulfillment · discount) → **AP2 payment
> (Ed25519)** → Orders — the full Google UCP journey, end to end.

```
┌─────────────┐   NDJSON stream    ┌──────────────────────────────────────────┐
│  React UI   │ ◀───────────────▶ │  FastAPI (one process)                     │
│  (Vite)     │   polls state      │  ├─ /api/chat   → LangGraph agent          │
└─────────────┘ ─────────────────▶ │  │     agent ⇄ tools (UCP skills)          │
                                    │  └─ /ucp/v1/*  → Mock UCP merchant         │
                                    │        ▲ tools call this over real HTTP    │
                                    └────────┼───────────────────────────────────┘
                                             │  BigModel (智谱 GLM) drives the agent
```

## How the skills connect to the agent

Each `SKILL.md` in `agentic-commerce-skills/skills/` is loaded at startup
([`app/skills.py`](backend/app/skills.py)) and distilled into the agent's system prompt
([`app/agent/graph.py`](backend/app/agent/graph.py)). Every skill's workflow is backed by
a concrete tool ([`app/agent/tools.py`](backend/app/agent/tools.py)) that drives the real
UCP REST endpoint on the merchant:

| Skill | UCP capability | Agent tool(s) |
|-------|----------------|---------------|
| `ucp-product-discovery` | feed / `/.well-known/ucp` | `search_products`, `get_merchant_profile` |
| `ucp-identity-linking` | `dev.ucp.common.identity_linking` | `set_identity` |
| `ucp-checkout-session` | `dev.ucp.shopping.checkout` | `create_checkout_session`, `update_cart`, `get_checkout_session`, `complete_checkout`, `cancel_checkout` |
| `ucp-fulfillment` | `dev.ucp.shopping.fulfillment` | `set_shipping_address`, `select_shipping_option` |
| `ucp-discount` | `dev.ucp.shopping.discount` | `apply_discount` |
| `ap2-payment-mandate` | AP2 mandates (VDC) | `authorize_payment` (Ed25519-signed, amount-bound) |
| `ucp-order-management` | `dev.ucp.shopping.order` | `get_order`, `request_adjustment` |

The LangGraph graph is the classic agent⇄tools loop with `MemorySaver` for multi-turn
memory:

```
START → agent → (tool calls?) → tools → agent → … → END
```

## What's faithful to the spec

- **Cart = the session's `line_items`** (no separate cart object).
- **PUT is full-replace** — the tool layer GETs + overlays + PUTs the whole object.
- **Authoritative totals**: subtotal · discount · fulfillment · tax(19%) · total, recomputed server-side.
- **AP2 PaymentMandate** is a real **Ed25519** signature over canonical JSON, wrapped as a
  VDC. The merchant verifies the signature, that the **amount matches the session total**,
  expiry, and **single-use** (replay defence) — see [`app/ap2.py`](backend/app/ap2.py).
- **Idempotency-Key** on `/complete` prevents double orders.
- **Order webhooks**: `created → shipped → delivered` events advance over wall-clock time,
  with tracking numbers; `cancellation` after shipping auto-converts to a `return` + `refund`.

## Run it

**1. Backend** (Python 3.11/3.12)

```bash
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv -r pyproject.toml
cp .env.example .env        # then add your BIGMODEL_API_KEY
.venv/bin/python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
```

The agent is driven by **BigModel (智谱 GLM)** via its OpenAI-compatible endpoint. Set
`BIGMODEL_API_KEY` (and optionally `BIGMODEL_MODEL`, default `glm-4.6`) in `.env`.

**2. Front-end**

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxies /api and /ucp to :8000)
```

Open http://localhost:5173 and try:

> *“Add 1 Trail Runner GTX, ship to Ada Lovelace ada@example.com, 1 Hauptstrasse, Berlin,
> 10115, DE, express shipping, apply code ALPINE20.”* → *“Place the order with Google Pay.”*
> → *“Where is my order?”*

Promo codes: `SAVE10`, `ALPINE20`. Catalog: trail shoes, 45L backpack, merino base layer,
down jacket, trekking poles, headlamp.

## Layout

```
shopping-agent/
├── backend/
│   ├── app/
│   │   ├── server.py            # FastAPI: /api/chat (NDJSON) + mounts merchant
│   │   ├── skills.py            # loads SKILL.md files
│   │   ├── ap2.py               # Ed25519 AP2 mandate sign/verify (shared)
│   │   ├── agent/
│   │   │   ├── llm.py           # BigModel GLM (OpenAI-compatible)
│   │   │   ├── tools.py         # one tool per UCP skill capability
│   │   │   └── graph.py         # LangGraph StateGraph + system prompt from skills
│   │   └── merchant/
│   │       ├── catalog.py       # product feed + promo codes
│   │       ├── store.py         # checkout sessions + orders (UCP business rules)
│   │       └── router.py        # UCP REST endpoints + /.well-known/ucp
│   └── pyproject.toml
└── frontend/                    # Vite + React chat UI + live UCP state inspector
```
