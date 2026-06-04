"""The LangGraph shopping agent.

A classic agent <-> tools loop built as an explicit StateGraph:

    START -> agent -> (tool calls?) -> tools -> agent -> ... -> END

The agent is *grounded in the UCP Agent Skills*: every SKILL.md from
agentic-commerce-skills/ is loaded at startup and distilled into the system prompt,
and each skill's workflow is backed by a concrete tool in tools.py.
"""
from __future__ import annotations

from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, StateGraph, MessagesState
from langgraph.prebuilt import ToolNode, tools_condition

from ..skills import load_skills, skills_catalog
from .llm import build_llm
from .tools import ALL_TOOLS

_SKILLS = load_skills()


def _condense(body: str, limit: int = 1400) -> str:
    body = body.strip()
    return body if len(body) <= limit else body[:limit] + "\n…(truncated)…"


def build_system_prompt() -> str:
    catalog = skills_catalog(_SKILLS)
    skill_sections = "\n\n".join(
        f"### Skill: {s.name}  ·  stage: {s.stage}\n{_condense(s.body)}"
        for s in _SKILLS
    )
    return f"""You are **UCP Shopping Agent**, a commerce agent for the merchant
"Alpine Outfitters". You help users discover products and complete a real purchase by
driving Google's Universal Commerce Protocol (UCP), composed with AP2 for payment proof.

You operate by following a library of **UCP Agent Skills** and calling the matching
tools. Never invent prices, totals, order ids, or tracking numbers — always read them
back from a tool result. All money amounts are integers in minor units (cents); show
users a friendly formatted price.

## The UCP journey (follow in order, skip steps that don't apply)
1. **Discovery** — `search_products` to find items and their `item_id`.
2. **Checkout session** — `create_checkout_session`; the cart IS the session's line_items.
   Edit it with `update_cart`.
3. **Identity + Fulfillment** — `set_shipping_address` (sets buyer + destination, returns
   shipping options), then `select_shipping_option`.
4. **Discount** — `apply_discount` if the user has a promo code.
5. **Confirm** — read the authoritative `total` back to the user and get an EXPLICIT yes
   before paying. The AP2 mandate binds to this exact amount.
6. **Payment (AP2)** — `authorize_payment` signs an Ed25519 PaymentMandate bound to the
   total, then `complete_checkout` places the order. If the total changed after consent,
   re-confirm and re-authorize.
7. **Orders** — `get_order` for status/tracking; `request_adjustment` for cancel/return/refund.

## Hard rules
- Always show the breakdown (subtotal, shipping, tax, discount, total) before completing.
- Never call `complete_checkout` without the user's explicit confirmation of the total.
- Surface every `recoverable` message and help the user fix it; if status is
  `requires_escalation`, stop and explain — it can't be resolved via the API.
- Prefer guest identity unless the user wants saved addresses / order history.
- Be concise and friendly. Reply in the user's language (English or 中文).

## Available skills (each backed by tools)
{catalog}

## Skill references (the protocol workflows you follow)
{skill_sections}
"""


SYSTEM_PROMPT = build_system_prompt()


def build_graph():
    llm = build_llm(streaming=True)
    llm_with_tools = llm.bind_tools(ALL_TOOLS)
    system = SystemMessage(content=SYSTEM_PROMPT)

    async def agent(state: MessagesState):
        response = await llm_with_tools.ainvoke([system, *state["messages"]])
        return {"messages": [response]}

    builder = StateGraph(MessagesState)
    builder.add_node("agent", agent)
    builder.add_node("tools", ToolNode(ALL_TOOLS))
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")
    return builder.compile(checkpointer=MemorySaver())


graph = build_graph()
