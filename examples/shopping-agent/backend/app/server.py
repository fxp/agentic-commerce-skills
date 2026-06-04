"""FastAPI server.

Hosts, in one process:
  * the mock UCP merchant (the agent calls it over real HTTP at MERCHANT_BASE_URL)
  * the LangGraph shopping agent at POST /api/chat (NDJSON streaming)
  * thin read endpoints the frontend polls to render the live commerce state

The merchant routes are async, the agent's tools use an async HTTP client, and the
chat handler awaits the graph — so a tool calling localhost never blocks the loop.
"""
from __future__ import annotations

import ast
import json
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage

from .agent.graph import graph
from .merchant.router import merchant, well_known
from .skills import load_skills

app = FastAPI(title="UCP Shopping Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount the mock merchant (also serves /.well-known/ucp).
app.include_router(well_known)
app.include_router(merchant)


def _coerce(content) -> dict | str:
    """Tool outputs arrive as stringified dicts; recover the structure if we can."""
    if isinstance(content, (dict, list)):
        return content
    if not isinstance(content, str):
        return str(content)
    for parser in (json.loads, ast.literal_eval):
        try:
            return parser(content)
        except Exception:
            continue
    return content


def _state_ref(name: str, result) -> dict | None:
    """Pull session_id / order_id out of a tool result so the UI can poll state."""
    if not isinstance(result, dict):
        return None
    ref = {}
    if result.get("session_id"):
        ref["session_id"] = result["session_id"]
    if result.get("order_id"):
        ref["order_id"] = result["order_id"]
    if isinstance(result.get("order"), dict) and result["order"].get("id"):
        ref["order_id"] = result["order"]["id"]
    return ref or None


async def _run(thread_id: str, message: str) -> AsyncIterator[str]:
    config = {"configurable": {"thread_id": thread_id}}
    inputs = {"messages": [HumanMessage(content=message)]}
    try:
        async for ev in graph.astream_events(inputs, config=config, version="v2"):
            kind = ev["event"]
            if kind == "on_chat_model_stream":
                chunk = ev["data"]["chunk"]
                text = getattr(chunk, "content", "") or ""
                if text:
                    yield json.dumps({"type": "token", "content": text}) + "\n"
            elif kind == "on_tool_start":
                yield json.dumps(
                    {
                        "type": "tool_start",
                        "name": ev["name"],
                        "args": ev["data"].get("input", {}),
                    }
                ) + "\n"
            elif kind == "on_tool_end":
                out = ev["data"].get("output")
                content = getattr(out, "content", out)
                result = _coerce(content)
                yield json.dumps(
                    {"type": "tool_end", "name": ev["name"], "result": result}
                ) + "\n"
                ref = _state_ref(ev["name"], result)
                if ref:
                    yield json.dumps({"type": "state_ref", **ref}) + "\n"
    except Exception as exc:  # surface model/tool errors to the UI
        yield json.dumps({"type": "error", "message": str(exc)}) + "\n"
    yield json.dumps({"type": "done"}) + "\n"


@app.post("/api/chat")
async def chat(request: Request) -> StreamingResponse:
    body = await request.json()
    thread_id = body.get("thread_id", "default")
    message = body.get("message", "")
    return StreamingResponse(_run(thread_id, message), media_type="application/x-ndjson")


@app.get("/api/skills")
def list_skills() -> dict:
    return {
        "skills": [
            {"name": s.name, "stage": s.stage, "description": " ".join(s.description.split())}
            for s in load_skills()
        ]
    }


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}
