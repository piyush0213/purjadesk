"""Deterministic business rules. The LLM never decides money; it only explains and words the reply."""
from __future__ import annotations
import math
from .catalog import RULES, item


def qty_in_units(qty: float, unit: str | None, pack: int) -> tuple[int, str | None]:
    u = (unit or "").strip().lower()
    if any(w in u for w in RULES["pack_words"]):
        return int(qty) * pack, f"{int(qty)} {unit} x {pack} per pack = {int(qty) * pack} units"
    return int(math.ceil(qty)), None


def decide(customer: dict | None, lines: list[dict]) -> dict:
    reasons, hits = [], []
    if customer is None:
        return {"status": "NEEDS_CLARIFICATION", "rule_hits": ["R0 unknown customer"], "reasons": ["Could not tell which shop sent this."], "lines": lines, "total": 0}

    priced, total = [], 0
    for ln in lines:
        m = ln["match"]
        if m["status"] != "MATCHED":
            priced.append({**ln, "fill": "PENDING" if m["status"] == "AMBIGUOUS" else "NOT_IN_CATALOGUE", "ship_qty": 0, "amount": 0})
            continue
        it = item(m["sku"])
        units, conv = qty_in_units(ln["qty"], ln.get("unit"), it["pack"])
        ship = min(units, it["stock"])
        fill = "FULL" if ship == units else ("PARTIAL" if ship > 0 else "OUT_OF_STOCK")
        if fill == "PARTIAL": hits.append(f"R3 partial fill {it['sku']}"); reasons.append(f"Only {it['stock']} {it['name']} in stock; {units - ship} backordered.")
        if fill == "OUT_OF_STOCK": hits.append(f"R3 out of stock {it['sku']}"); reasons.append(f"{it['name']} is out of stock.")
        amt = ship * it["price"]; total += amt
        priced.append({**ln, "sku": it["sku"], "name": it["name"], "units": units, "conversion": conv, "ship_qty": ship,
                       "unit_price": it["price"], "amount": amt, "fill": fill})

    overdue = [h for h in customer["history"] if h["days_overdue"] > RULES["overdue_hold_days"]]
    headroom = customer["credit_limit"] - customer["credit_used"]
    status = "AWAITING_APPROVAL"
    if overdue:
        hits.append("R2 overdue invoice"); status = "HELD"
        reasons += [f"Invoice {h['inv']} (Rs {h['amount']:,}) is {h['days_overdue']} days overdue; policy holds new orders after {RULES['overdue_hold_days']} days." for h in overdue]
    if total > headroom:
        hits.append("R1 credit limit"); status = "HELD"
        reasons.append(f"Order value Rs {total:,} exceeds available credit Rs {headroom:,} (limit {customer['credit_limit']:,}, used {customer['credit_used']:,}).")
    if any(p["fill"] == "PENDING" for p in priced) and status != "HELD":
        hits.append("R5 ambiguous item"); status = "NEEDS_CLARIFICATION"
        reasons.append("At least one item could match more than one product, so the agent asks instead of guessing.")
    if any(p["fill"] == "NOT_IN_CATALOGUE" for p in priced):
        hits.append("R6 item not in catalogue"); reasons.append("At least one item is not in our catalogue; it is not substituted silently.")
    if status == "AWAITING_APPROVAL":
        if total == 0:
            status = "NOTHING_TO_SHIP"
        else:
            hits.append("R4 money needs human approval"); reasons.append("Order commits stock and credit, so it waits for the owner to approve.")
    return {"status": status, "rule_hits": hits, "reasons": reasons, "lines": priced, "total": total,
            "credit": {"limit": customer["credit_limit"], "used": customer["credit_used"], "headroom": headroom}}
