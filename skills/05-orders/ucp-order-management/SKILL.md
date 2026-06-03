---
name: ucp-order-management
description: >-
  Track and manage a UCP order after purchase — read order status, consume
  webhook order events (confirmed, shipped, delivered, canceled), and handle
  post-sale adjustments, cancellations, and refunds. Use when a commerce agent
  needs to answer "where is my order", reflect fulfillment updates, or process a
  return/refund against a completed UCP checkout.
license: MIT
metadata:
  ucp_stage: orders
  protocols: [UCP]
---

# UCP Order Management

> **中文摘要**：成单之后的订单管理——读订单状态、消费 webhook 订单事件（已确认/已发货/已送达/
> 已取消）、处理售后调整、取消与退款。用户问"我的订单到哪了"、要反映履约更新或处理退货退款时用。

## When to use / 何时使用

- The user asks about an **existing order** ("where's my order", "did it ship").
- A **webhook event** arrives and you must reconcile order state.
- The user wants to **cancel, adjust, or refund** a completed order.

This begins where [`ucp-checkout-session`](../../04-checkout/ucp-checkout-session/SKILL.md)
ends — it operates on an `order_id`. 从 checkout 产出的 `order_id` 开始。

## UCP mapping / UCP 映射

UCP capability **#5: Order Management**, the "Order lifecycle management" building block —
**webhook-based status synchronization**. The merchant emits `OrderEvent`s; the agent keeps a
consistent view and can issue post-purchase actions (cancel, refund) where supported.

## Inputs & Outputs / 输入与输出

**Inputs**
- `order_id` (+ `merchant`).
- `webhook_event` — `{ type, order_id, payload, ts }` for `confirmed | shipped | delivered | canceled | refunded | adjusted`.
- `action` (optional) — `cancel | request_refund | request_return` with reason/amount.

**Outputs**
```jsonc
{
  "order": {
    "order_id": "ord_77Q...",
    "status": "shipped",
    "timeline": [
      { "type": "confirmed", "ts": "2026-06-03T12:00Z" },
      { "type": "shipped",   "ts": "2026-06-04T09:10Z", "tracking": "DHL-XYZ" }
    ],
    "fulfillment": { "carrier": "DHL", "eta": "2026-06-08" },
    "refunds": []
  }
}
```

## Workflow / 工作流

1. **Read status** by `order_id` for on-demand questions; summarize the latest meaningful state.
2. **Consume webhooks**: validate signature/source, dedupe by event id, apply in `ts` order,
   update the timeline. Treat events as the **source of truth** over cached state.
3. **Answer the user** with the concrete state + tracking + ETA; link the merchant order page.
4. **Post-sale actions**: for cancel/refund/return, check the merchant supports it and the
   order is in an eligible state; submit with a reason and (for refunds) an amount.
5. **Reflect refunds/adjustments** back into totals and the timeline; confirm to the user.
6. **Reconcile** periodically if webhooks may have been missed (idempotent re-fetch).

## Edge cases & failure modes / 边界与失败

- **Out-of-order / duplicate webhooks** → dedupe by id, order by `ts`, make application idempotent.
- **Missed webhook** → fall back to a status re-fetch; don't trust stale cache.
- **Refund not allowed** (state/window) → explain eligibility; offer the merchant's process.
- **Partial fulfillment / split shipments** → track per-shipment; don't report "delivered" until all are.
- **Cancellation race** (already shipped) → convert to a return flow instead of cancel.
- **Money actions** → never fabricate a refund confirmation; only report what the merchant returns.

## Worked example / 示例

> User: "Where's my Acme order?" then "Actually, cancel one pair."

1. Read `ord_77Q...` → status `shipped`, DHL-XYZ, ETA Jun 8. Report it.
2. Cancel-one request → order already `shipped`, so cancel is ineligible → start a **return**
   for 1 unit; submit `request_return {qty:1, reason}`.
3. On `refunded` webhook, update timeline + totals, confirm refund amount to the user.

## References / 参考

- UCP order lifecycle (webhooks): https://developers.google.com/merchant/ucp/guides
- UCP order primitives: https://ucp.dev/
- Starts from: [`ucp-checkout-session`](../../04-checkout/ucp-checkout-session/SKILL.md)
