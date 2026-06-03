# Skill Index / 技能索引

Every skill, mapped to its **real UCP capability identifier** and the actual REST endpoints /
object fields it uses. Verified against the [UCP spec](https://ucp.dev/specification/) and
[Google's UCP guides](https://developers.google.com/merchant/ucp).

每个 skill 对应**真实 UCP 能力标识符**及其用到的真实 REST 端点/字段,已对照官方 spec 核对。

| Skill | Capability ID | Real endpoints / fields used |
|-------|---------------|------------------------------|
| [`ucp-product-discovery`](skills/01-discovery/ucp-product-discovery/SKILL.md) | *Merchant Center feed + `/.well-known/ucp`* (no catalog REST capability) | `ucp.services`, `ucp.capabilities`, product feed; `item.id` |
| [`ucp-identity-linking`](skills/02-identity/ucp-identity-linking/SKILL.md) | `dev.ucp.common.identity_linking` | OAuth 2.0 → `Authorization: Bearer`; guest `buyer{first_name,last_name,email,phone_number}` |
| [`ucp-checkout-session`](skills/03-checkout/ucp-checkout-session/SKILL.md) | `dev.ucp.shopping.checkout` *(cart = `line_items`)* | `POST/GET/PUT /checkout-sessions[/{id}]`, `…/complete`, `…/cancel`; `status`, `messages`, `totals`, `order` |
| [`ucp-fulfillment`](skills/03-checkout/ucp-fulfillment/SKILL.md) | `dev.ucp.shopping.fulfillment` | `fulfillment.methods[].{type,destinations,groups[].options[]}`, `selected_option_id` |
| [`ucp-discount`](skills/03-checkout/ucp-discount/SKILL.md) | `dev.ucp.shopping.discount` | `totals[{type:"discount", amount}]`; `messages` on invalid code |
| [`ap2-payment-mandate`](skills/03-checkout/ap2-payment-mandate/SKILL.md) | AP2 mandates (VDC) + UCP Payment Token Exchange | Intent/Cart/PaymentMandate (Ed25519 VDC, `signer_did`); `payment.instruments[].{handler_id,credential.token}` |
| [`ucp-order-management`](skills/04-orders/ucp-order-management/SKILL.md) | `dev.ucp.shopping.order` | order webhook (`events/order`); `fulfillment.events[].{type,tracking_number}`, adjustments `cancellation\|return\|refund` |

## Conventions / 约定

- **Skill ID** = directory name = frontmatter `name`. `ucp-` prefix for UCP-native skills.
- **`metadata.capability`** in each SKILL.md records the exact `dev.ucp.*` identifier (or notes
  when something is feed-based / cross-protocol). 每个 skill 的 `metadata.capability` 记录确切能力 ID。
- **Numbered category dirs** keep journey order readable: `01-discovery` → `02-identity` →
  `03-checkout` (checkout/fulfillment/discount/payment all attach to the checkout session) →
  `04-orders`.
- All money fields are **integers in the currency's minor units**. 金额均为最小货币单位整数。
- Every `SKILL.md`: frontmatter → 中文摘要 → When to use → UCP mapping → Fields → Workflow →
  Edge cases → Example → References.

## Accuracy / 准确性

Endpoint paths, header names (`UCP-Agent`, `Idempotency-Key`, `Request-Id`), `status` and
`severity` enums, fulfillment/order field names, and AP2 mandate fields are taken from the
published spec/guides. UCP is **versioned** (e.g. `2026-04-08`) and evolving — pin to the
merchant's declared `ucp.version` and `schema` URL before production.

端点、头部、枚举、字段名均取自已发布 spec/guides。UCP 按版本演进(如 `2026-04-08`),生产前请
锁定商家声明的 `ucp.version` 与 `schema`。
