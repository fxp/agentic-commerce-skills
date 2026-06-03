---
name: ucp-cart-builder
description: >-
  Build and mutate a UCP cart — add/remove/update line items, pick variants and
  quantities, surface fulfillment options (ship vs pickup), and compute a running
  subtotal before checkout. Use when a commerce agent has identified buyable items
  and needs to assemble what the user actually intends to purchase, prior to
  creating a checkout session.
license: MIT
metadata:
  ucp_stage: cart
  protocols: [UCP]
---

# UCP Cart Builder

> **中文摘要**：在 UCP 下构建/修改购物车——增删改行项、选规格与数量、列出履约方式（配送/自提）、
> 算出小计。在已找到可购买商品、进入结算之前用。

## When to use / 何时使用

- You have concrete `variant id`s (e.g. from [`ucp-catalog-search`](../../01-discovery/ucp-catalog-search/SKILL.md))
  and the user wants to add/adjust quantities.
- The user is iterating: "make it 2", "remove the socks", "switch to pickup".
- You need a **subtotal + fulfillment options** before opening a checkout session.

The cart is a *staging* object — money is not moved here. 购物车是暂存对象，此处不发生扣款。

## UCP mapping / UCP 映射

UCP capability **#2: Cart Building**. The cart feeds capability #4 (Checkout): once stable,
its contents become the basis of a `CheckoutSession`. Cart pricing here is *indicative*;
authoritative totals (tax, shipping, discounts) are computed at checkout.

## Inputs & Outputs / 输入与输出

**Inputs**
- `merchant` — UCP endpoint/profile.
- `operations` — ordered list: `add | update_qty | remove | set_fulfillment`.
- `items` — `{ variant_id, quantity }`.

**Outputs**
```jsonc
{
  "cart_id": "cart_01H...",
  "line_items": [
    { "variant_id": "sku_8821-42", "title": "Trail Runner GTX (42)", "qty": 1,
      "unit_price": { "amount": 11900, "currency": "USD" }, "available": true }
  ],
  "fulfillment_options": [
    { "id": "ship_std", "type": "ship", "eta_days": 5, "price": { "amount": 0, "currency": "USD" } },
    { "id": "pickup_dt", "type": "pickup", "location": "Store #12" }
  ],
  "subtotal": { "amount": 11900, "currency": "USD" },
  "notes": ["tax & shipping finalized at checkout"]
}
```

## Workflow / 工作流

1. **Create or load** the cart (`cart_id`). Reuse an existing cart across turns in a session.
2. **Apply operations in order.** Validate each `variant_id` is real and available *now*;
   on conflict (out of stock), report and skip rather than silently dropping.
3. **Refresh fulfillment options** whenever items or ship-to change.
4. **Recompute subtotal** (sum of line items). Mark tax/shipping as deferred to checkout.
5. **Echo a concise diff** to the user ("Added 1 × Trail Runner GTX, subtotal $119").
6. **Stop at a stable cart** — do not auto-advance to payment. Confirm intent first.

## Edge cases & failure modes / 边界与失败

- **Variant went out of stock** mid-session → flag the specific line, offer nearest variant.
- **Quantity caps / min-order** → respect merchant limits; surface the rule to the user.
- **Mixed fulfillment** (some items pickup-only) → split or warn per merchant capability.
- **Currency/region change** mid-cart → re-price; some items may drop out of region.
- **Empty cart at checkout** → block; ask the user what to add.

## Worked example / 示例

> User: "Add the GTX in 42, and actually make it 2 pairs, ship to Germany."

1. Load/create `cart_01H...`; `add {sku_8821-42, 1}` → `update_qty {sku_8821-42, 2}`.
2. `set_fulfillment ship_std`, ship-to DE → EUR re-price.
3. Subtotal €238, free standard shipping, ETA 5d. Confirm before checkout.

## References / 参考

- UCP cart primitives: https://ucp.dev/
- UCP guide: https://developers.google.com/merchant/ucp
- Next: [`ucp-checkout-session`](../../04-checkout/ucp-checkout-session/SKILL.md)
