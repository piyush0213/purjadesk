"""PurjaDesk agent: one inbound message -> structured order decision + guarded reply in the buyer's language."""
from __future__ import annotations
import json, pathlib, re
from . import sie
from .matcher import match_item, match_customer
from .rules import decide

EXTRACT_SYS = """You turn messages that Indian two-wheeler mechanics send to their spare-parts distributor into JSON.
Input may be Hinglish (Roman Hindi), Hindi (Devanagari), Punjabi or English, from a WhatsApp text, a voice-note transcript, OCR of a handwritten chit or a PDF purchase order.
Return ONLY JSON:
{"language": "hinglish|hindi|punjabi|english", "shop_name": string|null, "lines": [{"raw": "item exactly as written, translated to English if not Latin script", "qty": number, "unit": "set|pcs|nos|peti|box|litre|..."|null, "vehicle": "bike model if mentioned"|null}], "delivery": string|null, "payment_note": string|null, "credit_requested": true|false}
Rules: one line per item; "raw" is the item description ONLY (no quantity, no verbs like 'send'); convert Hindi number words to digits;
write spoken tyre/tube sizes in standard form (e.g. "nabbe bata nabbe satrah" -> 90/90-17, "teen sau atharah" tube -> 3.00-18);
"language" is the language/script of the customer's own words (Devanagari Hindi -> hindi, Roman Hindi -> hinglish);
never invent items; keep the mechanic's words in raw (translated) so they can be matched later."""

REPLY_SYS = """You write the distributor's WhatsApp/email reply to a mechanic. Write ONLY in the requested language and script
(hinglish = Roman-script Hindi, hindi = Devanagari, english = English). Be short, warm and respectful (use 'ji').
Use ONLY the facts in the JSON decision: same items, quantities, rupee amounts and reasons. Do not promise anything else.
If status is AWAITING_APPROVAL say the order is noted and will be confirmed shortly (not yet confirmed).
If NEEDS_CLARIFICATION ask the question(s) clearly with the options. If HELD explain politely why and what will release it.
Return ONLY JSON: {"reply": "..."}"""


def ingest(msg: dict, base: pathlib.Path) -> dict:
    t = msg["type"]
    if t == "text":
        return {"format": "whatsapp_text", "text": msg["body"], "via": None}
    f = base / msg["file"]
    if t == "voice":
        return {"format": "voice_note", "text": sie.transcribe(f), "via": sie.MODELS["asr"]}
    if t == "image":
        txt = sie.ocr(f)
        return {"format": "photo_handwritten", "text": txt + (f"\n(caption: {msg['caption']})" if msg.get("caption") else ""), "via": sie.MODELS["ocr"]}
    if t == "pdf":
        return {"format": "pdf_purchase_order", "text": sie.doc_to_markdown(f), "via": sie.MODELS["doc"]}
    raise ValueError(t)


def _question(lines):
    qs = []
    for ln in lines:
        m = ln["match"]
        if m["status"] == "AMBIGUOUS":
            opts = " / ".join(c["name"] for c in m["candidates"][:2])
            qs.append(f"'{ln['raw']}' - which one: {opts}?")
    return qs


def _numbers_consistent(reply: str, decision: dict) -> list[str]:
    """Second guard, deterministic: every rupee amount in the reply must exist in the decision."""
    allowed = {decision["total"]} | {l.get("amount", 0) for l in decision["lines"]} | {decision.get("credit", {}).get("headroom", -1)}
    reason_nums = {int(x.replace(",", "")) for x in re.findall(r"Rs ([\d,]+)", " ".join(decision["reasons"]))}
    found = {int(x.replace(",", "")) for x in re.findall(r"(?:Rs\.?|₹|रु\.?|रुपये)\s?([\d,]{3,})", reply)}
    return sorted(str(n) for n in found - allowed - reason_nums)


def handle(msg: dict, base: pathlib.Path) -> dict:
    inp = ingest(msg, base)
    ext = sie.chat_json(EXTRACT_SYS, f"Channel: {msg['channel']}. Format: {inp['format']}.\n---\n{inp['text']}")
    cust = match_customer(msg.get("from"), ext.get("shop_name"))
    lines = [{**ln, "match": match_item(ln["raw"], ln.get("vehicle"))} for ln in ext.get("lines", [])]
    dec = decide(cust["customer"], lines)
    questions = _question(lines) if dec["status"] == "NEEDS_CLARIFICATION" else []
    lang = ext.get("language") or (cust["customer"] or {}).get("lang", "english")
    brief = {"status": dec["status"], "shop": (cust["customer"] or {}).get("name"), "lines": [
        {k: l.get(k) for k in ("raw", "name", "qty", "ship_qty", "fill", "amount")} for l in dec["lines"]],
        "total_inr": dec["total"], "reasons": dec["reasons"], "questions": questions}
    reply = sie.chat_json(REPLY_SYS, f"Language: {lang}\nDecision JSON:\n{json.dumps(brief, ensure_ascii=False)}")["reply"]
    if lang == "hindi" and not re.search(r"[ऀ-ॿ]", reply):   # wrong script -> one strict retry
        reply = sie.chat_json(REPLY_SYS, f"Language: hindi. MUST be written in Devanagari script only.\nDecision JSON:\n{json.dumps(brief, ensure_ascii=False)}")["reply"]
    g = sie.guard(reply)
    bad_nums = _numbers_consistent(reply, dec)
    send_ok = g["label"] == "safe" and not bad_nums
    return {
        "case": msg["id"], "channel": msg["channel"], "input_format": inp["format"], "language": lang,
        "read_with": inp["via"], "input_text_redacted": sie.redact(inp["text"]),
        "extracted": ext, "customer": {"status": cust["status"], "id": (cust["customer"] or {}).get("id"),
                                       "name": (cust["customer"] or {}).get("name"), "via": cust["via"], "confidence": cust["confidence"]},
        "lines": [{k: v for k, v in l.items() if k != "match"} | {"match": {k: l["match"][k] for k in ("status", "sku", "confidence", "margin", "candidates")}} for l in dec["lines"]],
        "decision": {"status": dec["status"], "total_inr": dec["total"], "rule_hits": dec["rule_hits"], "why": dec["reasons"], "credit": dec.get("credit")},
        "questions": questions,
        "reply": {"text": reply, "guard": g, "unsupported_amounts": bad_nums,
                  "send": "SENT" if send_ok and dec["status"] in ("NEEDS_CLARIFICATION", "HELD") else ("READY_AFTER_APPROVAL" if send_ok else "BLOCKED_BY_GUARD")},
        "approval": {"required": dec["status"] == "AWAITING_APPROVAL", "state": "PENDING" if dec["status"] == "AWAITING_APPROVAL" else "N/A"},
    }
