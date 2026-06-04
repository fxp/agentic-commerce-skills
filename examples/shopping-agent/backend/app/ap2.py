"""AP2 (Agent Payments Protocol) mandates — a faithful, runnable miniature.

The ap2-payment-mandate skill specifies that Intent / Cart / Payment mandates are
wrapped as **Verifiable Digital Credentials (VDC)**: an **Ed25519** signature over a
**canonical JSON** serialization, verified by resolving `signer_did` -> public key.

This module implements exactly that with real cryptography:
  * a per-process Ed25519 keypair stands in for the buyer device / agent key,
  * `sign_mandate` produces a VDC (canonical-JSON payload + Ed25519 signature),
  * `verify_mandate` resolves the DID -> public key and verifies the signature,
    then enforces amount-match, expiry, and single-use (replay) — the exact failure
    modes the skill calls out.
"""
from __future__ import annotations

import base64
import json
import time
import uuid

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

# --- DID registry: signer_did -> raw public key bytes -------------------------
_DID_REGISTRY: dict[str, bytes] = {}
_USED_MANDATE_IDS: set[str] = set()  # single-use enforcement (replay defence)


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("ascii")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s.encode("ascii"))


def canonical_json(obj: dict) -> bytes:
    """Deterministic serialization the signature is computed over."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


class AgentSigner:
    """Holds the agent/device key and issues signed AP2 mandates (VDCs)."""

    def __init__(self) -> None:
        self._sk = Ed25519PrivateKey.generate()
        pub = self._sk.public_key().public_bytes_raw()
        self.signer_did = "did:key:z" + _b64(pub)[:24]
        _DID_REGISTRY[self.signer_did] = pub

    def sign_mandate(
        self,
        *,
        mandate_type: str,
        amount: int,
        currency: str,
        merchant_did: str,
        line_items: list[dict],
        presence: str = "human_present",
        agent_id: str = "ucp-shopping-agent",
        ttl_seconds: int = 600,
        parent_id: str | None = None,
    ) -> dict:
        now = int(time.time())
        payload = {
            "id": "mnd_" + uuid.uuid4().hex[:16],
            "type": mandate_type,  # IntentMandate | CartMandate | PaymentMandate
            "agent_id": agent_id,
            "signer_did": self.signer_did,
            "merchant_did": merchant_did,
            "amount": amount,  # minor units; bound to the session total
            "currency": currency,
            "line_items": line_items,
            "presence": presence,  # human_present | human_not_present
            "issued_at": now,
            "expires_at": now + ttl_seconds,
        }
        if parent_id:
            payload["parent_id"] = parent_id
        signature = self._sk.sign(canonical_json(payload))
        return {
            "vdc": True,
            "alg": "Ed25519",
            "payload": payload,
            "signature": _b64(signature),
        }


def verify_mandate(mandate: dict, expected_amount: int, currency: str) -> tuple[bool, str]:
    """Verifier side: resolve DID, check Ed25519 sig, amount, expiry, single-use."""
    try:
        payload = mandate["payload"]
        sig = _unb64(mandate["signature"])
        signer_did = payload["signer_did"]
    except (KeyError, TypeError, ValueError):
        return False, "malformed mandate"

    pub_bytes = _DID_REGISTRY.get(signer_did)
    if pub_bytes is None:
        return False, f"unknown signer_did {signer_did}"

    try:
        Ed25519PublicKey.from_public_bytes(pub_bytes).verify(sig, canonical_json(payload))
    except InvalidSignature:
        return False, "invalid Ed25519 signature"

    if payload.get("expires_at", 0) < int(time.time()):
        return False, "mandate expired"
    if payload.get("amount") != expected_amount:
        return False, (
            f"amount mismatch: mandate {payload.get('amount')} != session total "
            f"{expected_amount} — re-confirm and re-sign"
        )
    if payload.get("currency") != currency:
        return False, "currency mismatch"
    if payload["id"] in _USED_MANDATE_IDS:
        return False, "mandate already used (replay)"

    _USED_MANDATE_IDS.add(payload["id"])
    return True, "ok"


# One signer instance for the agent process.
agent_signer = AgentSigner()
MERCHANT_DID = "did:web:alpine-outfitters.example"
