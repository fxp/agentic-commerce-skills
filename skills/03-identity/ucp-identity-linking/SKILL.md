---
name: ucp-identity-linking
description: >-
  Establish the buyer's identity for a UCP transaction — choose guest checkout vs
  OAuth 2.0 account linking, request the right scopes, and manage tokens so the
  agent can act on the user's behalf at a merchant. Use when a checkout needs an
  account (saved addresses, loyalty, order history) or when the merchant requires
  authenticated identity before completing a purchase.
license: MIT
metadata:
  ucp_stage: identity
  protocols: [UCP, OAuth2]
---

# UCP Identity Linking

> **中文摘要**：为 UCP 交易确立买家身份——在游客结算与 OAuth 2.0 账号绑定之间选择，申请正确的
> scope，并管理令牌，让 agent 能代表用户在商家侧操作。需要账号信息或商家要求认证身份时用。

## When to use / 何时使用

- Checkout needs **saved addresses / payment methods / loyalty / order history**.
- The merchant's UCP profile marks identity as **required** for completion.
- The user says "use my account" or wants order history / returns tied to their profile.

If none of these apply, prefer **guest checkout** — least friction, least data. 否则优先游客结算。

## UCP mapping / UCP 映射

UCP capability **#3: Identity Linking**, the "User identification" building block. Two paths:
- **Guest checkout** — no account; collect only what checkout strictly needs.
- **OAuth 2.0 account linking** — the agent obtains delegated authorization (`IdentityAuthorization`)
  with explicit scopes, then carries tokens into the checkout session.

## Inputs & Outputs / 输入与输出

**Inputs**
- `merchant` — UCP profile incl. OAuth server config (authorize/token URLs, supported scopes).
- `mode` — `guest | oauth`.
- `requested_scopes` — minimal set, e.g. `profile`, `addresses`, `orders:read`.

**Outputs**
```jsonc
{
  "identity": {
    "mode": "oauth",
    "subject": "usr_merchant_55",
    "scopes_granted": ["profile", "addresses", "orders:read"],
    "access_token": "***",          // store securely, never log
    "expires_at": "2026-06-03T12:34:56Z",
    "refresh": true
  }
}
```
For `guest`: `{ "identity": { "mode": "guest" } }` and checkout collects fields inline.

## Workflow / 工作流

1. **Decide mode.** Default to guest; escalate to OAuth only when a concrete need exists
   (saved data, loyalty, merchant requirement). State *why* to the user.
2. **Discover OAuth config** from the merchant's UCP profile.
3. **Request minimal scopes** — least privilege. Don't ask for `orders:write` to read history.
4. **Run the OAuth 2.0 flow** (authorization code + PKCE where available). The *user* grants
   consent in their own browser; the agent never handles raw credentials.
5. **Store tokens securely**, track `expires_at`, refresh as needed; **never log tokens**.
6. **Attach identity** to the checkout session. Support **step-up** if checkout later needs a
   scope you didn't request.

## Edge cases & failure modes / 边界与失败

- **User declines linking** → fall back to guest if the merchant allows; otherwise stop and
  explain the purchase can't complete.
- **Token expiry mid-flow** → refresh silently; if refresh fails, re-prompt consent.
- **Scope creep** → never silently broaden scopes; request step-up with a reason.
- **Multi-merchant journey** → identities are per-merchant; don't reuse tokens across merchants.
- **PII handling** → collect the minimum; never persist tokens/PII in plaintext or logs.

## Worked example / 示例

> User: "Use my Acme account so my addresses autofill."

1. Need = saved addresses → mode `oauth`, scopes `["profile","addresses"]`.
2. Discover Acme OAuth from UCP profile → run auth-code + PKCE; user consents in browser.
3. Receive token (expires 1h), attach to checkout; addresses now available. No `orders:write`.

## References / 参考

- OAuth 2.0 / PKCE: RFC 6749, RFC 7636
- UCP identity building block: https://developers.google.com/merchant/ucp/guides
- Next: [`ucp-checkout-session`](../../04-checkout/ucp-checkout-session/SKILL.md)
