"""Posting an approved order into the distributor's legacy ERP (ShopKeeper 2009) through Agentify.

Agentify (github.com/piyush0213/agentify) wraps the CGI-era app as typed tools with a preview -> confirm-token
two-phase write, idempotency keys and an audit log, so the agent can never write without a preview.
"""
from __future__ import annotations
import pathlib
from agentify.core import Agentify

ROOT = pathlib.Path(__file__).resolve().parents[1]


def post_order(record: dict, approver: str, state_dir: pathlib.Path) -> dict:
    af = Agentify.load(ROOT / "erp" / "shopkeeper.yaml", state_dir=state_dir)
    results = []
    for ln in record["lines"]:
        if not ln.get("ship_qty"):
            continue
        args = {"customer_id": record["customer"]["id"], "sku": ln["sku"], "qty": ln["ship_qty"]}
        pv = af.run("create_order", args)
        if not pv.get("ok"):
            results.append({"sku": ln["sku"], "status": pv.get("code"), "detail": pv.get("problems") or pv.get("message")}); continue
        done = af.run("create_order", {**args, "confirm_token": pv["confirm_token"]})
        results.append({"sku": ln["sku"], "qty": ln["ship_qty"], "status": done.get("status") or done.get("code"),
                        "erp_order_id": (done.get("data") or {}).get("order_id"), "preview": pv["summary"]})
    ok = all(r["status"] == "DONE" for r in results) and results
    return {"approved_by": approver, "posted": bool(ok), "erp": results}
