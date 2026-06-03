---
name: ucp-catalog-search
description: >-
  Search and look up a merchant's product catalog over UCP (Universal Commerce
  Protocol) and return normalized products, offers, variants, price, and
  availability. Use when a commerce agent needs to find buyable items, answer
  "do you have X / how much is X / is it in stock", or seed a cart from a user's
  shopping intent on Google AI Mode / Gemini or any UCP merchant backend.
license: MIT
metadata:
  ucp_stage: discovery
  protocols: [UCP, MCP]
---

# UCP Catalog Search & Lookup

> **中文摘要**：通过 UCP 搜索/查询商家目录，返回标准化的商品、报价、规格、价格与库存。
> 用户问"有没有 X / X 多少钱 / 还有货吗"或要把意图变成可购买商品时用。

## When to use / 何时使用

- The user expresses **shopping intent** ("find me running shoes under $120, size 42").
- You need **availability, price, or variant** facts before building a cart.
- You're seeding [`ucp-cart-builder`](../../02-cart/ucp-cart-builder/SKILL.md) with real items.

Do **not** use this for generic web product research — this is for transacting against a
**UCP-enabled merchant**. 仅用于对接 **UCP 商家**，不是泛网搜。

## UCP mapping / UCP 映射

This is UCP capability **#1: Catalog Search & Lookup**. Discovery happens via the merchant's
published **UCP profile** (capability discovery) plus catalog endpoints exposed over
**REST or JSON-RPC**, optionally surfaced to the model as **MCP tools**.

## Inputs & Outputs / 输入与输出

**Inputs**
- `merchant` — UCP endpoint / profile reference (base URL + discovered capabilities).
- `query` — free-text or structured (`{ text, category, attributes, price_max, ... }`).
- `constraints` — size/color/quantity, ship-to region, currency.

**Outputs** — a normalized list of:
```jsonc
{
  "product_id": "sku_8821",
  "title": "Trail Runner GTX",
  "offer": { "price": { "amount": 11900, "currency": "USD" }, "available": true },
  "variants": [{ "id": "sku_8821-42", "attrs": { "size": "42" }, "available": true }],
  "fulfillment_hint": ["ship", "pickup"],
  "merchant_url": "https://merchant.example/p/8821"
}
```

## Workflow / 工作流

1. **Resolve capabilities.** Fetch the merchant's UCP profile; confirm `catalog.search` /
   `catalog.lookup` is supported and note transport (REST vs JSON-RPC) and auth needs.
2. **Build the query.** Map the user's intent to the merchant's search schema; apply
   `constraints` (region, currency, in-stock-only) as filters, not post-hoc.
3. **Call search**, then **lookup** specific products for full variant/availability detail.
4. **Normalize** to the output shape above; collapse duplicate offers, prefer in-stock variants.
5. **Rank** by relevance to the user's stated constraints; never invent availability or price.
6. **Hand off** chosen items (with exact `variant id`s) to the cart builder.

## Edge cases & failure modes / 边界与失败

- **Capability missing**: merchant profile lacks search → fall back to direct `lookup` by
  known IDs, or tell the user this merchant isn't searchable via UCP.
- **Stale inventory**: availability can change before checkout; treat it as a *hint*, and let
  checkout re-validate. 库存以结算时为准。
- **Region/currency mismatch**: filter to ship-to region up front; don't show unbuyable items.
- **Ambiguous query**: ask one clarifying question rather than guessing variant.
- **No results**: report honestly; optionally relax one constraint and say which.

## Worked example / 示例

> User: "Find me waterproof trail shoes, men's 42, under $130, ships to Germany."

1. Profile → `catalog.search` (REST) supported, EUR, ships-DE.
2. Query `{text:"waterproof trail shoes", attributes:{gender:"men", size:"42"}, price_max:13000, ship_to:"DE"}`.
3. Search returns 4 SKUs → lookup top 2 for variant stock.
4. Return 2 in-stock options with exact `variant id`s and EUR prices, ready for the cart.

## References / 参考

- UCP guide: https://developers.google.com/merchant/ucp
- UCP spec (catalog primitives): https://ucp.dev/
- See also: [`ucp-cart-builder`](../../02-cart/ucp-cart-builder/SKILL.md)
