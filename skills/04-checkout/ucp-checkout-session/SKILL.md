---
name: ucp-checkout-session
description: >-
  Drive a UCP native checkout via its three REST endpoints — create a checkout
  session from a cart, update it (address, fulfillment, payment, promos) to get
  authoritative tax/shipping totals, and complete it to produce an Order. Use when
  a commerce agent is ready to turn a confirmed cart plus buyer identity into a
  paid order on a UCP merchant. Pairs with ap2-payment-mandate for payment proof.
license: MIT
metadata:
  ucp_stage: checkout
  protocols: [UCP, AP2]
---

# UCP Checkout Session

> **中文摘要**：用 UCP 原生结算的三个 REST 端点跑结算——从购物车创建会话、更新（地址/履约/
> 支付/优惠）拿到权威的税费与运费、完成并生成订单。购物车已确认且身份就绪、准备成单时用。

## When to use / 何时使用

- The cart is **stable and user-confirmed**, and identity (guest or OAuth) is resolved.
- You need **authoritative totals** (tax, shipping, discounts) — not the cart's indicative subtotal.
- You're ready to **collect payment consent** and **place the order**.

## UCP mapping / UCP 映射

UCP capability **#4: Checkout**, the "Native checkout" building block — **three REST endpoints**:

| Step | Endpoint (shape) | Purpose |
|------|------------------|---------|
| 1 | `POST /checkout/sessions` | **Create** session from cart contents |
| 2 | `PATCH /checkout/sessions/{id}` | **Update** address, fulfillment, payment, promos → recompute totals |
| 3 | `POST /checkout/sessions/{id}/complete` | **Complete** → returns an `Order` |

Payment authorization rides the **AP2** layer: a cryptographic **PaymentMandate** proves the
user consented to *this* cart at *this* total. See
[`ap2-payment-mandate`](../ap2-payment-mandate/SKILL.md). On Google surfaces, credentials can
come from **Google Pay / Wallet**.

## Inputs & Outputs / 输入与输出

**Inputs**: `cart_id`, `identity` (from identity-linking), `shipping_address`,
`fulfillment_option_id`, `payment` (method handle or Google Pay token), optional `promo_codes`.

**Output** — authoritative session, then an order:
```jsonc
{
  "session_id": "cs_01H...",
  "status": "ready_for_complete",
  "totals": {
    "subtotal": { "amount": 23800, "currency": "EUR" },
    "shipping": { "amount": 0,     "currency": "EUR" },
    "tax":      { "amount": 4522,  "currency": "EUR" },
    "grand_total": { "amount": 28322, "currency": "EUR" }
  },
  "requires": ["payment_mandate"]
}
// after complete:
{ "order": { "order_id": "ord_77Q...", "status": "confirmed", "grand_total": { "amount": 28322, "currency": "EUR" } } }
```

## Workflow / 工作流

1. **Create** the session from `cart_id`. Capture `session_id`; the server may re-validate
   inventory and reject unavailable lines — surface that.
2. **Update** with shipping address + fulfillment option → server returns **authoritative**
   tax/shipping/discounts. Apply promos here. Re-update if the user changes anything.
3. **Present the real total** to the user and get explicit confirmation. Never complete
   without showing the final number. 必须先把最终金额给用户确认。
4. **Obtain payment consent** → build the AP2 **PaymentMandate** bound to this exact total
   (see the AP2 skill). Attach Google Pay / Wallet credential if used.
5. **Complete** the session. On success you get an `Order`; hand it to
   [`ucp-order-management`](../../05-orders/ucp-order-management/SKILL.md).
6. **Idempotency**: send an idempotency key on `complete` so retries don't double-charge.

## Edge cases & failure modes / 边界与失败

- **Total changed between update and complete** → re-confirm with the user; never complete a
  stale mandate. The mandate is bound to a specific amount.
- **Inventory lost at create/complete** → report the line, offer to re-cart.
- **Payment declined** → keep the session open; let the user pick another method.
- **Network retry** → idempotency key prevents duplicate orders.
- **Address unsupported / not shippable** → block at update step with a clear reason.
- **Session expiry** → sessions are time-boxed; recreate from cart if expired.

## Worked example / 示例

> Confirmed cart: 2 × GTX, ship-to DE, Acme account linked.

1. `POST /checkout/sessions {cart_id}` → `cs_01H...`.
2. `PATCH` address+`ship_std` → totals: €238 + €0 ship + €45.22 tax = **€283.22**.
3. Show €283.22, user confirms → build PaymentMandate bound to €283.22 (Google Pay).
4. `POST .../complete` with idempotency key → `ord_77Q...` confirmed. Hand to order mgmt.

## References / 参考

- UCP native checkout (3 endpoints): https://developers.google.com/merchant/ucp/guides
- Google Pay × UCP: https://developers.google.com/pay/api/universal-commerce-protocol/overview
- Payment proof: [`ap2-payment-mandate`](../ap2-payment-mandate/SKILL.md)
