"""CLI
  python -m purjadesk run samples/inbox.json            # process the inbox, write out/results.json + out/report.html
  python -m purjadesk approve case1 --by "Owner"        # owner approves; order is posted to the legacy ERP via Agentify
"""
import argparse, collections, json, pathlib, sys
from . import sie
from .agent import handle
from .report import render

OUT = pathlib.Path("out")


def _load():
    p = OUT / "results.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def _save(rs):
    OUT.mkdir(exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(rs, ensure_ascii=False, indent=1), encoding="utf-8")
    usage = collections.Counter((u["kind"], u["model"]) for u in sie.USAGE)
    (OUT / "report.html").write_text(render(rs, usage), encoding="utf-8")


def approve(case: str, by: str):
    from .erp import post_order
    rs = _load()
    r = next((x for x in rs if x["case"] == case), None)
    if not r:
        return print(f"No case {case}")
    if r["decision"]["status"] != "AWAITING_APPROVAL" or r["approval"]["state"] != "PENDING":
        r.setdefault("approval_attempts", []).append({"by": by, "result": f"REFUSED: status is {r['decision']['status']}"})
        _save(rs)
        return print(f"Refused: {case} is {r['decision']['status']} ({'; '.join(r['decision']['why'])})")
    res = post_order(r, by, OUT / ".agentify")
    r["approval"] = {"required": True, "state": "APPROVED" if res["posted"] else "POST_FAILED", **res}
    r["reply"]["send"] = "SENT" if res["posted"] else r["reply"]["send"]
    _save(rs)
    print(json.dumps(r["approval"], ensure_ascii=False, indent=1))


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="purjadesk")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("inbox")
    a = sub.add_parser("approve"); a.add_argument("case"); a.add_argument("--by", default="Owner")
    ns = ap.parse_args(argv)
    if ns.cmd == "run":
        inbox = pathlib.Path(ns.inbox)
        rs = []
        for m in json.loads(inbox.read_text(encoding="utf-8")):
            rec = handle(m, inbox.parent)
            rs.append(rec)
            print(f"{rec['case']}: {rec['input_format']:<20} {rec['language']:<9} {rec['customer']['name'] or '?':<26} -> {rec['decision']['status']:<20} Rs {rec['decision']['total_inr']:,}")
        _save(rs)
        print(f"\nWrote {OUT/'results.json'} and {OUT/'report.html'}")
    else:
        approve(ns.case, ns.by)


if __name__ == "__main__":
    main()
