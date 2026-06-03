# Skill Index / 技能索引

Quick index of every skill in this repo, grouped by UCP capability. Each row links to a
self-contained `SKILL.md`.

按 UCP 能力分组的 skill 速查表，每行链接到一个独立的 `SKILL.md`。

| Skill | UCP stage | What it does / 作用 | Key objects / 关键对象 |
|-------|-----------|--------------------|----------------------|
| [`ucp-catalog-search`](skills/01-discovery/ucp-catalog-search/SKILL.md) | Discovery | Search/lookup a merchant catalog; normalize products, variants, availability. 搜索/查询商家目录。 | `Product`, `Offer`, `Inventory` |
| [`ucp-cart-builder`](skills/02-cart/ucp-cart-builder/SKILL.md) | Cart | Build & mutate a cart; compute line items, fulfillment options. 构建购物车。 | `Cart`, `LineItem`, `FulfillmentOption` |
| [`ucp-identity-linking`](skills/03-identity/ucp-identity-linking/SKILL.md) | Identity | Guest vs OAuth 2.0 account linking; scopes & token handling. 游客/账号绑定。 | `IdentityAuthorization`, OAuth scopes |
| [`ucp-checkout-session`](skills/04-checkout/ucp-checkout-session/SKILL.md) | Checkout | The 3 REST endpoints: create → update → complete a checkout session. 结算会话三端点。 | `CheckoutSession`, `Order` |
| [`ap2-payment-mandate`](skills/04-checkout/ap2-payment-mandate/SKILL.md) | Payment | AP2 Intent/Cart/Payment mandates; cryptographic proof of user consent. 支付授权证明。 | `IntentMandate`, `CartMandate`, `PaymentMandate` |
| [`ucp-order-management`](skills/05-orders/ucp-order-management/SKILL.md) | Orders | Webhook-driven order status, fulfillment, adjustments & refunds. 订单/售后。 | `Order`, `OrderEvent`, `Refund` |

## Conventions / 约定

- **Skill ID** = directory name = frontmatter `name`. Use kebab-case, prefix UCP-native
  skills with `ucp-`. UCP 原生 skill 以 `ucp-` 前缀。
- **Numbered category dirs** (`01-`, `02-`, ...) keep the lifecycle order readable in a flat
  listing. 编号目录保持旅程顺序可读。
- Every `SKILL.md` has, in order: frontmatter → 中文摘要 → When to use → UCP mapping →
  Inputs/Outputs → Workflow → Edge cases → Example.
