# UCP Primer: the protocol stack behind these skills / 协议入门

A short, agent-oriented orientation to **Universal Commerce Protocol (UCP)** and the
standards it composes with. Read this once; the skills assume it.

面向 agent 的 **UCP** 及其配套协议速览。读一遍即可，各 skill 默认你已了解这些概念。

---

## 1. What UCP is / UCP 是什么

**Universal Commerce Protocol (UCP)** is Google's open standard for *agentic commerce* — a
common language so AI agents, merchants, and payment providers can transact without bespoke
per-agent integrations. It standardizes the programmatic exchange between an **AI agent** and
a **merchant backend** over **REST and JSON-RPC**, and powers commerce on Google surfaces like
**AI Mode (Search)** and **Gemini**.

UCP 是 Google 面向 *agentic commerce* 的开放标准：让 AI agent、商家、支付方用一套通用语言
交易，免去为每个 agent 单独对接。它用 **REST / JSON-RPC** 规范"AI agent ↔ 商家后端"的程序化
交互，并驱动 Google **AI Mode / Gemini** 上的购物。

Key principle: the **merchant stays Merchant of Record** and owns the customer relationship
and business logic; the agent gets standardized APIs. 商家始终是 **Merchant of Record**，掌握
客户关系与业务逻辑；agent 拿到标准化 API。

---

## 2. The real capabilities / 真实能力集

Marketing materials describe UCP as "five capabilities" (catalog search, cart, identity,
checkout, orders). The **technical spec** is organized differently — and two of those are not
standalone capabilities. Here is what the spec actually declares in a profile's
`ucp.capabilities`:

营销材料把 UCP 说成"五大能力",但**技术 spec** 的组织方式不同,其中两项并非独立能力。profile 的
`ucp.capabilities` 实际声明的是:

| Capability identifier | 中文 | Notes |
|-----------------------|------|-------|
| `dev.ucp.common.identity_linking` | 身份绑定 | OAuth 2.0 delegated authorization |
| `dev.ucp.shopping.checkout` | 结算 | **Includes cart management + tax.** The cart = `line_items` of a checkout session |
| `dev.ucp.shopping.fulfillment` | 履约 | Shipping/pickup methods, groups, options on the session |
| `dev.ucp.shopping.discount` | 折扣 | Promo codes; surfaces as a `totals` entry `type:"discount"` |
| `dev.ucp.shopping.order` | 订单 | Webhook-based post-purchase lifecycle |
| *Payment Token Exchange* | 支付令牌交换 | PSP/Credential-Provider token exchange; pairs with AP2 mandates |

> **There is no standalone `catalog`/`search` or `cart` capability.** Product *discovery* is
> via the merchant's Merchant Center **product feed** (indexed by Google); the *cart* is the
> `line_items` array inside a `dev.ucp.shopping.checkout` session.
> **没有独立的目录/搜索或购物车能力**:发现靠商品 feed,购物车就是 checkout session 的 `line_items`。

### Implementation building blocks (Google surfaces) / Google 端落地组件

1. **Merchant Center configuration** — product feed (the *discovery* mechanism), shipping, returns.
2. **Google Pay integration** — payment credentials via Google Wallet (a `payment_handler`).
3. **UCP profile publication** — `/.well-known/ucp` declaring `ucp.services` + `ucp.capabilities`.
4. **Native checkout** — `POST/PUT /checkout-sessions`, `…/complete`, `…/cancel` (PUT = full replace).
5. **User identification** — guest checkout (`buyer` fields) or OAuth 2.0 account linking.
6. **Order lifecycle management** — webhook events (created / shipped / delivered).

> Not every spec feature is live on every Google surface; UCP is versioned (e.g. `2026-04-08`).
> 规范中并非所有能力都已在各端上线;UCP 按版本演进。

---

## 3. How UCP relates to AP2, A2A, MCP / 与其它协议的关系

UCP is deliberately **composable** with the broader agent-protocol stack:

- **AP2 — Agent Payments Protocol**: the specialized *payment* layer. UCP orchestrates the
  whole purchase lifecycle; AP2 handles secure, agent-led payment with **cryptographic proof
  of user consent** (mandates). AP2 是 UCP 内部的支付层，用 mandate 提供"用户授权"的密码学证明。
- **A2A — Agent2Agent**: agent-to-agent messaging/transport UCP can ride on. agent 间通信传输。
- **MCP — Model Context Protocol**: UCP capabilities can be exposed to models as MCP tools.
  UCP 能力可作为 MCP 工具暴露给模型。

```
            ┌────────────────────────── UCP (lifecycle orchestration) ──────────────────────────┐
            │  discovery → cart → identity → checkout → orders                                   │
            │                                   │                                                │
            │                          ┌────────▼────────┐                                       │
 transport: │   REST / JSON-RPC        │   AP2 payment   │  ← cryptographic consent mandates     │
 A2A / MCP  │                          └─────────────────┘                                       │
            └────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Trust & consent model / 信任与授权模型

Every payment authorization under UCP/AP2 is **provable**: backed by cryptographic proof
that the user actually consented to *this* cart, at *this* price. This is what lets a merchant
accept an agent-initiated transaction. The [`ap2-payment-mandate`](../skills/03-checkout/ap2-payment-mandate/SKILL.md)
skill encodes how those mandates are produced and verified.

UCP/AP2 下每笔支付授权都是**可证明的**：有用户对"这个购物车、这个价格"真实同意的密码学证明，
这才让商家敢接受 agent 发起的交易。详见 `ap2-payment-mandate` skill。

---

## 5. Industry verticals / 行业垂直

UCP started with **Shopping** and is expanding to **Lodging** and **Food**. Vertical-specific
journeys can become new skill categories in this repo. UCP 从 **Shopping** 起步，正扩展到
**住宿 / 餐饮**；垂直旅程可在本库新增 skill 分类。

---

## References / 参考

- Google Merchant — UCP guide: https://developers.google.com/merchant/ucp
- Google Merchant — UCP overview/guides: https://developers.google.com/merchant/ucp/guides
- Google Pay — UCP overview: https://developers.google.com/pay/api/universal-commerce-protocol/overview
- Google Developers Blog — Under the Hood: UCP: https://developers.googleblog.com/under-the-hood-universal-commerce-protocol-ucp/
- UCP spec site: https://ucp.dev/
- Merchant Center Help — UCP-powered checkout: https://support.google.com/merchants/answer/16837055
- Google blog — agentic commerce tools/protocol: https://blog.google/products/ads-commerce/agentic-commerce-ai-tools-protocol-retailers-platforms/
- AP2 (Agent Payments Protocol) and A2A (Agent2Agent) — see Google's agent protocol docs.

> Verify endpoint-level details against the official docs before production — this primer
> captures protocol *shape*, which evolves. 生产前请对照官方文档核对端点细节。
