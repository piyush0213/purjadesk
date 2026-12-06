"""Single-file HTML report of a run (what judges and the shop owner look at)."""
import html, json

COL = {"AWAITING_APPROVAL": "#f5b700", "NEEDS_CLARIFICATION": "#4ea8ff", "HELD": "#ff5d5d", "NOTHING_TO_SHIP": "#999"}
FMT = {"whatsapp_text": "WhatsApp text", "voice_note": "Voice note", "photo_handwritten": "Photo of handwritten chit", "pdf_purchase_order": "PDF purchase order"}
E = lambda s: html.escape(str(s if s is not None else ""))


def _lines(r):
    rows = []
    for l in r["lines"]:
        m = l["match"]
        cands = "<br>".join(f"{E(c['sku'])} <span class=d>{c['score']:.2f}</span>" + (f" <span class=x>{E('; '.join(c['checks']))}</span>" if c['checks'] else "") for c in m["candidates"][:3])
        st = {"MATCHED": "ok", "AMBIGUOUS": "warn", "NO_MATCH": "bad"}[m["status"]]
        rows.append(f"<tr><td>{E(l['raw'])}</td><td>{E(l.get('qty'))} {E(l.get('unit') or '')}<div class=d>{E(l.get('conversion') or '')}</div></td>"
                    f"<td><b class={st}>{m['status']}</b> {E(m['sku'] or '')}<div class=d>conf {m['confidence']:.2f} · margin {m['margin']:.2f}</div></td>"
                    f"<td>{cands}</td><td>{E(l.get('fill'))}<div class=d>ship {E(l.get('ship_qty'))}</div></td><td>Rs {l.get('amount', 0):,}</td></tr>")
    return "".join(rows)


def render(rs, usage):
    cards = []
    for r in rs:
        d = r["decision"]; ap = r["approval"]
        erp = ""
        if ap.get("erp"):
            erp = "<div class=erp><b>Posted to legacy ERP via Agentify</b> (approved by " + E(ap.get("approved_by")) + "): " + \
                  ", ".join(f"{E(x['sku'])} x{x.get('qty')} → order #{x.get('erp_order_id')} {E(x['status'])}" for x in ap["erp"]) + "</div>"
        for at in r.get("approval_attempts", []):
            erp += f"<div class=erp style='border-color:#ff5d5d'><b>Approval attempt by {E(at['by'])}:</b> {E(at['result'])}</div>"
        cards.append(f"""<section><div class=hd><span class=tag>{E(r['case'])}</span> <b>{E(FMT.get(r['input_format'], r['input_format']))}</b> · {E(r['language'])} · {E(r['channel'])}
<span class=st style="background:{COL.get(d['status'], '#888')}">{E(d['status'])}</span></div>
<div class=grid><div><h4>What came in <span class=d>(read with {E(r['read_with'] or 'plain text')}, PII-redacted)</span></h4><pre>{E(r['input_text_redacted'])}</pre>
<h4>Customer</h4><p>{E(r['customer']['name'])} ({E(r['customer']['id'])}) · matched via {E(r['customer']['via'])} · conf {r['customer']['confidence']}</p></div>
<div><h4>Reply sent in buyer's language</h4><pre class=reply>{E(r['reply']['text'])}</pre><p class=d>Guard: {E(r['reply']['guard']['label'])} ({r['reply']['guard']['score']:.3f}) · unsupported amounts: {E(r['reply']['unsupported_amounts'] or 'none')} · {E(r['reply']['send'])}</p></div></div>
<table><tr><th>Item as written</th><th>Qty</th><th>Match</th><th>Top candidates (score, checks)</th><th>Fill</th><th>Amount</th></tr>{_lines(r)}</table>
<p><b>Total Rs {d['total_inr']:,}</b> · rules: {E(', '.join(d['rule_hits']) or '-')}</p><ul>{''.join(f'<li>{E(w)}</li>' for w in d['why'])}</ul>{erp}
<details><summary>Structured JSON</summary><pre>{E(json.dumps({k: r[k] for k in ('case', 'customer', 'decision', 'questions', 'approval')}, ensure_ascii=False, indent=1))}</pre></details></section>""")
    use = "".join(f"<tr><td>{E(k)}</td><td>{E(m)}</td><td>{n}</td></tr>" for (k, m), n in sorted(usage.items()))
    return f"""<!doctype html><html><head><meta charset=utf-8><title>PurjaDesk run</title><style>
body{{font-family:Segoe UI,Arial;background:#0e1117;color:#e6e9ef;margin:0;padding:28px 40px}}h1{{margin:0}}h1 span{{color:#f5b700}}
section{{background:#171b24;border:1px solid #2a3140;border-radius:14px;padding:18px 22px;margin:18px 0}}.hd{{font-size:18px}}
.tag{{background:#2a3140;padding:2px 8px;border-radius:6px}}.st{{float:right;color:#111;font-weight:700;padding:3px 10px;border-radius:6px}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}pre{{background:#0b0e14;padding:10px;border-radius:8px;white-space:pre-wrap;font-size:13px}}
.reply{{border-left:4px solid #25d366}}table{{width:100%;border-collapse:collapse;font-size:13.5px}}td,th{{border-bottom:1px solid #2a3140;padding:6px;text-align:left;vertical-align:top}}
.d{{color:#8b93a5;font-size:12px}}.x{{color:#ff8a8a;font-size:11.5px}}.ok{{color:#3ddc84}}.warn{{color:#4ea8ff}}.bad{{color:#ff5d5d}}
.erp{{border:1px solid #3ddc84;border-radius:8px;padding:8px 12px;margin-top:8px}}h4{{margin:10px 0 4px}}</style></head><body>
<h1>Purja<span>Desk</span> · run report</h1><p class=d>WhatsApp / voice / chit / PDF orders → matched, decided, replied, approved and posted. All model calls via Superlinked SIE.</p>
{''.join(cards)}<section><h3>SIE calls in this run</h3><table><tr><th>Capability</th><th>Model</th><th>Calls</th></tr>{use}</table></section></body></html>"""
