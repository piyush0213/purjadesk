"""Tests run offline: rules are pure, and the end-to-end case replays recorded SIE responses from .sie_cache."""
import json, os, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SIE_API_KEY", "replay-only")   # cache hits never touch the network

from purjadesk.catalog import CUSTOMERS
from purjadesk.rules import decide, qty_in_units
from purjadesk.matcher import compat, _spec_tokens
from purjadesk.catalog import CATALOG
from purjadesk.agent import _numbers_consistent

C = {c["id"]: c for c in CUSTOMERS}
row = {r[0]: r for r in CATALOG}


def line(sku, qty, unit=None, status="MATCHED"):
    return {"raw": sku, "qty": qty, "unit": unit, "match": {"status": status, "sku": sku if status == "MATCHED" else None}}


def test_peti_converts_to_units():
    assert qty_in_units(5, "peti", 12)[0] == 60
    assert qty_in_units(3, "set", 10)[0] == 3


def test_overdue_invoice_holds_order():
    d = decide(C["C002"], [line("SPK-CR7", 1)])
    assert d["status"] == "HELD" and any("R2" in h for h in d["rule_hits"])


def test_credit_limit_holds_order():
    d = decide(C["C003"], [line("TYR-9090-17", 14)])   # 14 x 1899 > 26,000 headroom
    assert d["status"] == "HELD" and any("R1" in h for h in d["rule_hits"])


def test_partial_fill_and_approval_needed():
    d = decide(C["C001"], [line("BRK-SHOE-SPL", 15)])  # 12 in stock
    assert d["lines"][0]["fill"] == "PARTIAL" and d["lines"][0]["ship_qty"] == 12
    assert d["status"] == "AWAITING_APPROVAL"


def test_ambiguous_line_asks_instead_of_guessing():
    d = decide(C["C003"], [line("SPK-CR7", 2), {"raw": "chain kit", "qty": 3, "match": {"status": "AMBIGUOUS", "sku": None}}])
    assert d["status"] == "NEEDS_CLARIFICATION"


def test_spec_tokens_normalise_sizes():
    assert "909017" in _spec_tokens("tyre 90/90-17") and "30018" in _spec_tokens("tube 3.00-18")


def test_compat_rejects_wrong_size_vehicle_and_part():
    assert compat("tube 3.00-18", row["TUB-275-18"])[0] < 1
    assert compat("clutch plate set for activa", row["CLT-PLT-SPL"])[0] < 1
    assert compat("splendor brake shoe", row["CLT-PLT-SPL"])[0] < 1
    assert compat("splendor brake shoe", row["BRK-SHOE-SPL"])[0] == 1


def test_reply_amount_guard_flags_invented_numbers():
    d = decide(C["C001"], [line("SPK-CR7", 20)])
    assert _numbers_consistent("Total Rs 2,400 ji", d) == []
    assert _numbers_consistent("Total Rs 9,999 ji", d) == ["9999"]


def test_five_case_demo_replays_from_cache():
    from purjadesk.agent import handle
    base = ROOT / "samples"
    inbox = json.loads((base / "inbox.json").read_text(encoding="utf-8"))
    got = {m["id"]: handle(m, base) for m in inbox}
    assert {k: v["decision"]["status"] for k, v in got.items()} == {
        "case1": "AWAITING_APPROVAL", "case2": "AWAITING_APPROVAL", "case3": "NEEDS_CLARIFICATION",
        "case4": "HELD", "case5": "AWAITING_APPROVAL"}
    assert got["case1"]["lines"][0]["sku"] == "BRK-SHOE-SPL"          # messy reference
    assert got["case5"]["lines"][0]["ship_qty"] == 60                 # 5 peti -> 60 bottles
    assert {got[c]["input_format"] for c in got} == {"whatsapp_text", "voice_note", "photo_handwritten", "pdf_purchase_order"}
    assert all(r["reply"]["guard"]["label"] == "safe" for r in got.values())
