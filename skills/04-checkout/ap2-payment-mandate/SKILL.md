---
name: ap2-payment-mandate
description: >-
  Produce and verify AP2 (Agent Payments Protocol) mandates that give a UCP
  checkout cryptographic proof of user consent — Intent, Cart, and Payment
  mandates binding the user to a specific cart and amount. Use when a commerce
  agent must authorize an agent-initiated payment so a merchant can safely accept
  it, especially during the complete step of a UCP checkout session.
license: MIT
metadata:
  ucp_stage: payment
  protocols: [AP2, UCP]
---

# AP2 Payment Mandate

> **中文摘要**：生成并校验 AP2（Agent Payments Protocol）授权书——Intent / Cart / Payment 三类
> mandate，用密码学证明用户同意"这个购物车、这个金额"。在 UCP 结算的 complete 步骤、需要让商家
> 安全接受"agent 发起的支付"时使用。

## When to use / 何时使用

- A UCP checkout session is `ready_for_complete` and `requires: ["payment_mandate"]`.
- The merchant/payment provider needs **provable consent** for an **agent-initiated** charge.
- You must bind the user's authorization to an **exact amount** so it can't be replayed at a
  different price. 把授权绑定到确切金额，防止改价重放。

## UCP mapping / UCP 映射

AP2 is the **specialized payment layer within UCP**. UCP orchestrates the lifecycle; AP2
carries the *cryptographic proof of user consent* behind every authorization. Three mandates:

| Mandate | Binds | Created when |
|---------|-------|--------------|
| **IntentMandate** | User intent + constraints (max amount, merchant, expiry) | Before/while shopping; enables delegated, even "human-not-present" purchases within limits |
| **CartMandate** | The exact cart contents & price | When the cart is finalized at checkout |
| **PaymentMandate** | Cart + final total + chosen payment method | At the `complete` step, just before charging |

Each is a signed, verifiable artifact. The merchant/PSP verifies signatures + that the
PaymentMandate's amount matches the authoritative checkout total.

## Inputs & Outputs / 输入与输出

**Inputs**
- `checkout` — `{ session_id, grand_total, currency, merchant }` from the checkout session.
- `user_authorization` — the user's consent signal (device/passkey/Wallet confirmation).
- `payment_method` — e.g. a Google Pay / Wallet credential handle.
- `intent` (optional) — limits for delegated purchases (`max_amount`, `expiry`, `merchant`).

**Outputs**
```jsonc
{
  "payment_mandate": {
    "id": "pm_01H...",
    "cart_mandate_ref": "cm_01H...",
    "amount": { "amount": 28322, "currency": "EUR" },
    "merchant": "acme",
    "method": "google_pay:***",
    "consent": { "type": "passkey", "ts": "2026-06-03T12:00:00Z" },
    "signature": "<verifiable proof>",
    "expires_at": "2026-06-03T12:10:00Z"
  }
}
```

## Workflow / 工作流

1. **(Optional) IntentMandate** for delegated flows: capture user limits (max spend, merchant,
   expiry) up front so the agent may purchase within bounds without re-prompting each time.
2. **CartMandate**: when checkout totals are authoritative, bind the *exact* cart + price.
3. **Collect user consent** for the final amount — passkey / device biometric / Wallet
   confirmation. The agent **must not** fabricate consent. 不得伪造同意。
4. **PaymentMandate**: bind CartMandate + final total + payment method; produce the signed
   artifact. Amount **must equal** the checkout `grand_total`.
5. **Hand to checkout complete.** The merchant/PSP verifies signature + amount match.
6. **Verification side**: if you're verifying, check signature validity, amount match,
   merchant match, and non-expiry before honoring.

## Edge cases & failure modes / 边界与失败

- **Amount mismatch** (total changed after consent) → mandate is invalid; re-confirm and
  re-issue. Never re-use a mandate at a new price. 改价必须重新授权。
- **Expired mandate** → mandates are short-lived; regenerate.
- **Delegated purchase exceeds IntentMandate limit** → stop and require fresh user consent.
- **Replay attempts** → single-use + expiry + signature defeat replay; enforce idempotency.
- **Consent unavailable** (no passkey/Wallet) → fall back to an interactive payment method;
  do not proceed without real consent.
- **Refunds/adjustments** → handled post-order; see order management, not here.

## Worked example / 示例

> Checkout `cs_01H...` is `ready_for_complete`, total **€283.22**, Google Pay selected.

1. Cart final → `CartMandate cm_01H...` binds 2×GTX @ €283.22.
2. User confirms via passkey → consent captured at 12:00:00Z.
3. Build `PaymentMandate pm_01H...` amount €283.22 == grand_total, method google_pay, signed,
   expires 12:10.
4. Pass to `complete`; PSP verifies signature + amount → charge authorized → order confirmed.

## References / 参考

- AP2 (Agent Payments Protocol) — Google's agent payment standard; the payment layer UCP
  composes with.
- UCP provable-payments principle: https://developers.googleblog.com/under-the-hood-universal-commerce-protocol-ucp/
- Used by: [`ucp-checkout-session`](../ucp-checkout-session/SKILL.md)
