"""Messy reference -> catalogue entry, with a confidence and an honest 'no match' / 'ambiguous'.

Stage 1: bge-m3 dense retrieval (multilingual, so Devanagari and Hinglish land near English names).
Stage 2: Qwen3-Reranker scores the top candidates; accept only with a high score AND a clear margin.
"""
from __future__ import annotations
import re
import numpy as np
from . import sie
from .catalog import CATALOG, CUSTOMERS, RULES, doc

_DOCS = [doc(r) for r in CATALOG]
_V = None


def _index():
    global _V
    if _V is None:
        _V = sie.embed(_DOCS)
    return _V


VEHICLES = ["splendor", "passion", "hf deluxe", "activa", "dio", "jupiter", "pulsar", "apache", "bullet", "royal enfield"]
PARTS = ["brake", "clutch", "chain", "tyre", "tire", "tube", "plug", "cable", "oil", "battery", "bulb", "filter", "shoe", "disc", "accelerator"]


def _spec_tokens(s: str) -> set[str]:
    s = s.lower()
    s = re.sub(r"(?<=\d)[./\-](?=\d)", "", s)          # 90/90-17 -> 909017, 3.00-18 -> 30018
    return set(re.findall(r"\b[a-z]*\d[a-z0-9]*\b", s))


def compat(query: str, sku_row) -> tuple[float, list[str]]:
    """Hard attribute checks the reranker is blind to: sizes/grades, vehicle model, part type."""
    q, d = query.lower(), doc(sku_row).lower()
    notes, f = [], 1.0
    miss = _spec_tokens(q) - _spec_tokens(d)
    if miss:
        f *= 0.25; notes.append(f"spec {sorted(miss)} not on this item")
    for v in VEHICLES:
        if v in q and v not in d:
            f *= 0.25; notes.append(f"does not fit {v}"); break
    for p in PARTS:
        if p in q and p not in d and not (p == "brake" and "shoe" in d):
            f *= 0.25; notes.append(f"not a {p}"); break
    return f, notes


def match_item(raw: str, vehicle: str | None = None, k: int = 5) -> dict:
    q = raw + (f" for {vehicle}" if vehicle and vehicle.lower() not in raw.lower() else "")
    qv = sie.embed([q])[0]
    sims = _index() @ qv
    top = list(np.argsort(-sims)[:k])
    scores = sie.rerank(f"Spare part a mechanic ordered: {q}", [_DOCS[i] for i in top])
    rows = []
    for i, s in zip(top, scores):
        f, notes = compat(q, CATALOG[i])
        rows.append((i, s * f, s, float(sims[i]), notes))
    ranked = sorted(rows, key=lambda x: -x[1])
    cands = [{"sku": CATALOG[i][0], "name": CATALOG[i][1], "score": round(sc, 3), "rerank": round(s, 3), "dense": round(d, 3),
              "checks": n} for i, sc, s, d, n in ranked]
    for c in cands:
        c["rerank_raw"] = c["rerank"]; c["rerank"] = c["score"]
    best, second = cands[0], (cands[1] if len(cands) > 1 else {"rerank": 0.0})
    margin = best["rerank"] - second["rerank"]
    if best["rerank"] < RULES["match_reject"]:
        status = "NO_MATCH"
    elif best["rerank"] >= RULES["match_accept"] and margin >= RULES["match_margin"]:
        status = "MATCHED"
    else:
        status = "AMBIGUOUS"
    return {"query": q, "status": status, "sku": best["sku"] if status == "MATCHED" else None,
            "confidence": round(best["rerank"], 3), "margin": round(margin, 3), "candidates": cands[:3]}


def match_customer(sender: str | None, name: str | None) -> dict:
    """Exact sender lookup first; otherwise fuzzy name match. Cross-checks name against sender when both exist."""
    by_sender = next((c for c in CUSTOMERS if sender and sender in (c.get("phone"), c.get("email"))), None)
    if name:
        docs = [f"{c['name']}, {c['city']}" for c in CUSTOMERS]
        s = sie.rerank(f"Shop name written by a customer: {name}", docs)
        i = int(np.argmax(s))
        by_name = {"customer": CUSTOMERS[i], "confidence": round(s[i], 3)}
    else:
        by_name = None
    if by_sender:
        agree = by_name is None or by_name["customer"]["id"] == by_sender["id"]
        return {"status": "MATCHED", "customer": by_sender, "via": "sender", "name_check": "agrees" if agree else "differs",
                "confidence": 1.0 if agree else 0.6}
    if by_name and by_name["confidence"] >= RULES["match_accept"]:
        return {"status": "MATCHED", "customer": by_name["customer"], "via": "name", "confidence": by_name["confidence"]}
    return {"status": "UNKNOWN", "customer": None, "via": None, "confidence": by_name["confidence"] if by_name else 0.0}
