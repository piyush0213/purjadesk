# PurjaDesk: the WhatsApp order desk for India's spare-parts distributors

- **Workflow:** A two-wheeler spare-parts distributor (purja = spare part) gets dozens of orders a day from mechanics and puncture shops. Today a clerk reads every WhatsApp text, voice note, photographed chit and PDF purchase order, guesses which part "Splendor ka brake pad" means, checks stock and udhaar (credit), retypes it into a 2009-era billing app and replies by hand.
- **Input:** WhatsApp texts in Hinglish and Hindi (Devanagari), Hindi voice notes, photos of handwritten chits, and PDF purchase orders by email.
- **Action:** Produces a typed order (SKU, units, price, fill), decides accept / partial / ask / hold using stock, credit limit and overdue invoices, and replies in the buyer's language after a guard check. Once the owner approves, it posts the order into the legacy ERP through [Agentify](https://github.com/piyush0213/agentify) using a preview → confirm-token write.
- **Proof:** Every line shows its match confidence, margin and the attribute checks that rejected runner-ups. Every reply passes a guard model and a deterministic "no invented rupee amounts" check. Nothing that commits money happens without a human. The ERP returns real order IDs, and there's a full audit trail. `out/report.html` shows it all.

> Track 1: Agentic Businesses in India · Superlinked × GeekRoom Infer-a-Thon

Superlinked has permission to republish this project as an example.

## Demo: 5 cases, 4 input formats, 3 languages

| Case | Came in as | Language | What the agent did |
|---|---|---|---|
| 1 | WhatsApp text: *"Splendor ke brake shoe 10 set aur CR7 wale plug 20"* | Hinglish | **Messy reference matched**: "Splendor ke brake shoe" → `BRK-SHOE-SPL` (rerank 1.00, margin 0.78; clutch plate rejected: *not a brake*). Waits for approval, then gets posted to the ERP |
| 2 | **Voice note** (Whisper on SIE) | Hindi | "ब्रेक पेड ... स्प्लेंडर वाले" → drum brake **shoe** (Splendor has no disc), "नब्बे बटा नब्बे सत्रह" → 90/90-17. **Partial fill**: 12 of 15 in stock, 3 backordered |
| 3 | **Photo of a handwritten chit** (LightOnOCR on SIE) | Hinglish | "Chain kit" could be 428 (Splendor) or 520 (Pulsar), so it **asks instead of guessing**. The other 3 lines are matched and ready |
| 4 | **PDF purchase order** (Docling on SIE) | English | **Held by rule**: invoice 47 days overdue (policy is 30), the order exceeds available credit by Rs 23k, and the Apache disc pad is out of stock. The owner's approval attempt is **refused** |
| 5 | WhatsApp text: *"5 पेटी इंजन ऑयल 20W40"* | Hindi | 5 पेटी (cartons) × 12 = **60 bottles**, plus Activa clutch plates (Splendor plate rejected: *does not fit activa*). Approved and posted |

```bash
pip install -r requirements.txt
python -m pytest -q tests            # 9 tests, offline: replays recorded SIE responses
python demo/run_demo.py              # full run with SIE_API_KEY set (or replays the cache)
# then open out/report.html
```

## How it works

```mermaid
flowchart LR
  A[WhatsApp text / voice / chit photo / PDF PO] --> B{SIE readers}
  B -- whisper-large-v3-turbo --> T[transcript]
  B -- LightOnOCR-2-1B --> T
  B -- docling --> T
  T --> X[Qwen3.8-27B on SIE<br/>typed extraction]
  X --> M[bge-m3 retrieval → Qwen3-Reranker<br/>+ size / model / part-type checks]
  M --> R[Deterministic rules<br/>stock · credit · overdue · pack units]
  R --> W[Reply in buyer's language<br/>Qwen3.8-27B]
  W --> G[gliguard guard + amount check]
  G --> H{Owner approval}
  H -- approved --> E[Agentify MCP layer → legacy ERP<br/>preview → confirm token → order id]
  T -. superlinked/pii-redact .-> L[(audit log)]
```

| Step | SIE model | Why this model |
|---|---|---|
| Voice notes | `openai/whisper-large-v3-turbo` | Hindi/Hinglish speech |
| Handwritten chits | `lightonai/LightOnOCR-2-1B` | read a skewed, blurred notebook photo perfectly |
| PDF purchase orders | `docling` | returns the PO table as markdown |
| Extraction and replies | `Qwen/Qwen3.8-27B-FP8` | typed JSON, Devanagari and Roman Hindi |
| Catalogue retrieval | `BAAI/bge-m3` | multilingual: Devanagari queries land on English SKUs |
| Match confidence | `Qwen/Qwen3-Reranker-0.6B` | scores the candidates, then attribute checks keep "20W40" from matching "10W30" |
| Outgoing message guard | `fastino/gliguard-LLMGuardrails-300M` | every reply is checked before sending |
| Audit-log privacy | `superlinked/pii-redact` | phone numbers, GSTIN and addresses are redacted from logs |

**Why the reranker alone isn't enough (measured on the 13 order lines in this demo):** in 7 of 13 lines the top two candidates both scored ≥ 0.9, for example "Engine oil 20W40" for both oil grades (1.000 / 0.996) and "Tube 3.00-18" for both tube sizes (1.000 / 0.998). With our acceptance rule (score ≥ 0.80 and a lead of ≥ 0.30), the raw reranker would accept only **3 of 13** lines. With the cheap attribute checks added (normalised size/grade tokens, vehicle model and part type), it accepts **12 of 13**. The 13th, "chain kit" with no size or bike given, is correctly left **ambiguous**, and the agent asks.

**The LLM never decides money.** Stock, credit, overdue and unit conversion are plain Python rules (`purjadesk/rules.py`). The LLM extracts the order and writes the reply. A deterministic check rejects a reply that mentions any rupee amount not in the decision.

## What already exists

The closest products are **WhatsApp Business catalogues/carts plus billing apps like Vyapar or Tally**, and salesman order-capture apps such as **Bizom**. They expect someone to tap items from a catalogue or type into a form. PurjaDesk starts from what mechanics actually send (voice notes, handwritten chits, mixed-language texts and PDFs), resolves trade slang to the exact SKU or asks, applies credit and overdue rules, and writes into the distributor's existing legacy ERP without replacing it.

## Layout

```
purjadesk/sie.py       every SIE call (cached on disk for reproducible replays)
purjadesk/agent.py     ingest → extract → match → decide → reply → guard
purjadesk/matcher.py   bge-m3 + reranker + attribute checks; customer matching
purjadesk/rules.py     stock / credit / overdue / pack-unit rules
purjadesk/erp.py       approved order → Agentify → legacy ERP
purjadesk/report.py    out/report.html
erp/                   ShopKeeper 2009 legacy ERP + its Agentify manifest
agentify/              vendored from github.com/piyush0213/agentify
samples/               synthetic inbox (text, voice, chit photo, PDF) + generator
.sie_cache/            recorded SIE responses so the demo and tests replay offline
```

All data is synthetic (allowed by the rules). MIT licensed.

## Demo video

[`demo/purjadesk_demo.mp4`](demo/purjadesk_demo.mp4) (3 min) · sample run report: [`out/report.html`](out/report.html) · structured output: [`out/results.json`](out/results.json)
