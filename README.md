# Agentic Commerce Skills

> A curated, framework-organized library of **Agent Skills** for building commerce
> agents on top of Google's **Universal Commerce Protocol (UCP)** — compatible with
> **AP2** (Agent Payments Protocol), **A2A** (Agent2Agent), and **MCP** (Model Context Protocol).
>
> 基于 Google **通用商业协议 (UCP)** 框架组织的一套 **Agent Skills** 库，记录"Agent + 商业"
> 落地能力。兼容 **AP2 / A2A / MCP**。每个 skill 都是可被 Claude Code / Agent 直接加载调用的
> `SKILL.md`。

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Skills](https://img.shields.io/badge/skills-6-success.svg)](SKILLS.md)
[![Framework: UCP](https://img.shields.io/badge/framework-Google%20UCP-4285F4.svg)](docs/ucp-primer.md)

---

## Why this repo / 为什么有这个仓库

Agentic commerce is moving from "an agent that *describes* products" to "an agent that
*transacts*" — searching catalogs, building carts, linking identity, completing checkout
with cryptographic proof of user consent, and managing orders after the sale. Google's
**Universal Commerce Protocol (UCP)** is emerging as the common language for that across
agents, merchants, and payment providers.

This repo turns UCP's lifecycle into **reusable, executable agent skills**. Instead of one
giant integration doc, each capability is a self-contained `SKILL.md` an agent can load on
demand.

商业 Agent 正从"能介绍商品"走向"能完成交易"：搜目录、建购物车、绑身份、带用户授权密码学
证明地结算、售后管订单。Google **UCP** 正在成为打通 Agent / 商家 / 支付方的通用语言。本仓库
把 UCP 全旅程拆成**可复用、可执行的 agent skill**——按需加载，而不是一份大而全的集成文档。

---

## The framework: UCP lifecycle → skills / 框架：UCP 旅程映射到 skills

UCP defines five core capabilities spanning the full shopping journey. Each maps to one or
more skills here.

UCP 定义了贯穿购物全程的五大核心能力，每项对应本仓库的一个或多个 skill：

| # | UCP capability / 能力 | Journey stage / 阶段 | Skill |
|---|----------------------|---------------------|-------|
| 1 | Catalog Search & Lookup | Discovery / 发现 | [`ucp-catalog-search`](skills/01-discovery/ucp-catalog-search/SKILL.md) |
| 2 | Cart Building | Selection / 选购 | [`ucp-cart-builder`](skills/02-cart/ucp-cart-builder/SKILL.md) |
| 3 | Identity Linking | Auth / 身份 | [`ucp-identity-linking`](skills/03-identity/ucp-identity-linking/SKILL.md) |
| 4 | Checkout | Transaction / 结算 | [`ucp-checkout-session`](skills/04-checkout/ucp-checkout-session/SKILL.md) |
| 4a | Payment (AP2 layer) | Payment proof / 支付证明 | [`ap2-payment-mandate`](skills/04-checkout/ap2-payment-mandate/SKILL.md) |
| 5 | Order Management | Post-purchase / 售后 | [`ucp-order-management`](skills/05-orders/ucp-order-management/SKILL.md) |

```
Discovery ──▶ Cart ──▶ Identity ──▶ Checkout ──▶ (AP2 payment proof) ──▶ Orders
  搜索        购物车      身份绑定      结算            支付授权证明           订单售后
```

See the full primer: [docs/ucp-primer.md](docs/ucp-primer.md).

---

## How to use these skills / 如何使用

### With Claude Code / Agent SDK

Each skill is a directory containing a `SKILL.md` with YAML frontmatter (`name`,
`description`). Drop the skill folder where your agent discovers skills, or point your
loader at this repo.

```bash
# Clone and copy a skill into your agent's skills directory
git clone https://github.com/fxp/agentic-commerce-skills.git
cp -r agentic-commerce-skills/skills/04-checkout/ucp-checkout-session ~/.claude/skills/
```

When a user asks the agent to do something matching a skill's `description`, the agent loads
that `SKILL.md` and follows its workflow.

每个 skill 是一个目录，内含带 YAML frontmatter 的 `SKILL.md`。把 skill 目录放到你的 agent
能发现 skill 的位置即可；当用户请求匹配该 skill 的 `description` 时，agent 会加载并执行。

### As reference / 当作参考

Even without an agent runtime, each `SKILL.md` is a concise, implementable spec for that
UCP capability — REST/JSON-RPC shapes, required objects, edge cases, and a worked example.

---

## Repository layout / 仓库结构

```
agentic-commerce-skills/
├── README.md                 # this file / 本文件
├── SKILLS.md                 # machine-friendly skill index / skill 索引
├── CONTRIBUTING.md           # how to add a skill / 如何贡献 skill
├── LICENSE
├── docs/
│   └── ucp-primer.md         # UCP / AP2 / A2A / MCP primer / 协议入门
└── skills/
    ├── 01-discovery/ucp-catalog-search/SKILL.md
    ├── 02-cart/ucp-cart-builder/SKILL.md
    ├── 03-identity/ucp-identity-linking/SKILL.md
    ├── 04-checkout/ucp-checkout-session/SKILL.md
    ├── 04-checkout/ap2-payment-mandate/SKILL.md
    └── 05-orders/ucp-order-management/SKILL.md
```

---

## Status / 状态

This is an early, community-maintained skill library tracking a **fast-evolving** standard.
UCP is published by Google and not all spec features are live on every surface. Skills here
encode the *protocol shape and agent workflow*; verify endpoint details against the
[official UCP docs](https://developers.google.com/merchant/ucp) before going to production.

本库追踪一个**快速演进**的标准。UCP 由 Google 发布，规范中并非所有能力都已在各端上线。
本库的 skill 编码的是**协议形态与 agent 工作流**，生产前请对照[官方文档](https://developers.google.com/merchant/ucp)核对端点细节。

---

## Contributing / 贡献

New skills, journeys (Lodging, Food, ...), and corrections welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) — use freely, attribution appreciated. Not affiliated with or endorsed by Google.

> "UCP", "Google Pay", "Gemini" are trademarks of Google LLC. This is an independent,
> community resource. / 本仓库为独立社区资源，与 Google 无隶属关系。
