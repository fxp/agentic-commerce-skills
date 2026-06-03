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

## 2. The five core capabilities / 五大核心能力

| Capability | 中文 | Primitive(s) |
|-----------|------|--------------|
| Catalog Search & Lookup | 目录搜索与查询 | `Product`, `Offer`, `Inventory` |
| Cart Building | 购物车构建 | `Cart`, `LineItem` |
| Identity Linking | 身份绑定 | `IdentityAuthorization` (OAuth 2.0) |
| Checkout | 结算 | `CheckoutSession` |
| Order Management | 订单管理 | `Order`, `OrderEvent`, `Refund` |

These are the spine of this repo's `skills/` directory. 这五项即本库 `skills/` 的骨架。

### Implementation building blocks (Google surfaces) / Google 端落地组件

1. **Merchant Center configuration** — product feed, shipping, returns.
2. **Google Pay integration** — payment credentials via Google Wallet.
3. **UCP profile publication** — capability discovery / service negotiation.
4. **Native checkout** — three REST endpoints (create / update / complete session).
5. **User identification** — guest checkout or OAuth 2.0 account linking.
6. **Order lifecycle management** — webhook-based status sync.

> Not every spec feature is live on every Google surface. 规范中并非所有能力都已在各端上线。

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
accept an agent-initiated transaction. The [`ap2-payment-mandate`](../skills/04-checkout/ap2-payment-mandate/SKILL.md)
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
