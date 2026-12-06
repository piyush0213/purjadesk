"""Thin wrapper over Superlinked SIE. Every model call the agent makes goes through here.

Results are cached on disk (keyed by model + input hash) so the demo is reproducible and cheap to re-run.
"""
from __future__ import annotations
import hashlib, json, os, pathlib, re, time
import numpy as np
from sie_sdk import SIEClient

CACHE = pathlib.Path(os.environ.get("PURJA_CACHE", pathlib.Path(__file__).resolve().parents[1] / ".sie_cache"))
CACHE.mkdir(exist_ok=True)

MODELS = {
    "asr": "openai/whisper-large-v3-turbo",          # voice notes (Hindi, Punjabi, Hinglish)
    "ocr": "lightonai/LightOnOCR-2-1B",              # photos of handwritten chits
    "doc": "docling",                                 # PDF purchase orders -> markdown tables
    "llm": "Qwen/Qwen3.8-27B-FP8",                   # structured extraction + replies
    "embed": "BAAI/bge-m3",                           # multilingual catalogue retrieval
    "rerank": "Qwen/Qwen3-Reranker-0.6B",            # confidence for messy references
    "guard": "fastino/gliguard-LLMGuardrails-300M",  # checks every outgoing message
    "pii": "superlinked/pii-redact",                  # redacts the audit log
}
USAGE: list[dict] = []   # per-call log for the report


def _client():
    key = os.environ.get("SIE_API_KEY")
    if not key:
        raise RuntimeError("SIE_API_KEY is not set")
    return SIEClient(api_key=key, base_url=os.environ.get("SIE_BASE_URL", "https://api.superlinked.com"))


_C = None


def client():
    global _C
    if _C is None:
        _C = _client()
    return _C


def _key(*parts):
    h = hashlib.sha256()
    for p in parts:
        if isinstance(p, (str, pathlib.Path)) and pathlib.Path(str(p)).is_file():
            h.update(pathlib.Path(p).read_bytes())
        else:
            h.update(json.dumps(p, sort_keys=True, ensure_ascii=False, default=str).encode())
    return h.hexdigest()[:20]


def cached(kind, model, payload, fn):
    k = _key(kind, model, payload)
    f = CACHE / f"{kind}-{k}.json"
    t0 = time.time()
    if f.exists():
        out = json.loads(f.read_text(encoding="utf-8")); hit = True
    else:
        out = fn(); hit = False
        f.write_text(json.dumps(out, ensure_ascii=False, default=_np), encoding="utf-8")
    USAGE.append({"kind": kind, "model": model, "cached": hit, "ms": int((time.time() - t0) * 1000)})
    return out


def _np(o):
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, (np.floating, np.integer)): return o.item()
    return str(o)


# ------------------------------------------------------------------ capabilities
def transcribe(path) -> str:
    def run():
        r = client().extract(MODELS["asr"], {"audio": str(path)})
        ents = r.get("entities") or []
        return {"text": " ".join(e["text"] for e in ents if e.get("text")) or (r.get("data") or {}).get("text", "")}
    return cached("asr", MODELS["asr"], str(path), run)["text"].strip()


def ocr(path) -> str:
    def run():
        r = client().extract(MODELS["ocr"], {"images": [str(path)]})
        return {"text": "\n".join(e["text"] for e in r.get("entities") or [])}
    return cached("ocr", MODELS["ocr"], str(path), run)["text"].strip()


def doc_to_markdown(path) -> str:
    def run():
        r = client().extract(MODELS["doc"], {"document": str(path)})
        return {"text": (r.get("data") or {}).get("text", "")}
    return cached("doc", MODELS["doc"], str(path), run)["text"].strip()


def chat_json(system: str, user: str, max_tokens=900) -> dict:
    def run():
        r = client().chat_completions(MODELS["llm"], [{"role": "system", "content": system}, {"role": "user", "content": user}],
                                      max_tokens=max_tokens, temperature=0)
        return {"content": r["choices"][0]["message"]["content"]}
    txt = cached("llm", MODELS["llm"], [system, user], run)["content"]
    txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()
    m = re.search(r"\{.*\}", txt, flags=re.S)
    if not m:
        raise ValueError(f"LLM did not return JSON: {txt[:200]}")
    return json.loads(m.group(0))


def embed(texts: list[str]) -> np.ndarray:
    def run():
        res = client().encode(MODELS["embed"], [{"text": t} for t in texts])
        return {"v": [np.asarray(r["dense"], dtype=np.float32).tolist() for r in res]}
    v = np.asarray(cached("embed", MODELS["embed"], texts, run)["v"], dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def rerank(query: str, docs: list[str]) -> list[float]:
    def run():
        r = client().score(MODELS["rerank"], {"text": query}, [{"id": str(i), "text": d} for i, d in enumerate(docs)])
        s = {int(x["item_id"].split("-")[-1]) if not x["item_id"].isdigit() else int(x["item_id"]): x["score"] for x in r["scores"]}
        return {"s": [float(s[i]) for i in range(len(docs))]}
    return cached("rerank", MODELS["rerank"], [query, docs], run)["s"]


def guard(text: str) -> dict:
    def run():
        r = client().extract(MODELS["guard"], {"text": text})
        c = (r.get("classifications") or [{"label": "unknown", "score": 0}])[0]
        return {"label": c["label"], "score": float(c["score"])}
    return cached("guard", MODELS["guard"], text, run)


def redact(text: str) -> str:
    def run():
        r = client().extract(MODELS["pii"], {"text": text})
        out, last = [], 0
        keep = ("phone", "email", "person", "address", "tax", "account", "aadhaar", "pan", "card", "street")
        ents = [e for e in r.get("entities") or [] if e.get("start") is not None and any(k in str(e.get("label", "")).lower() for k in keep)]
        for e in sorted(ents, key=lambda e: e["start"]):
            if e["start"] < last: continue
            out.append(text[last:e["start"]]); out.append(f"[{e.get('label', 'PII').upper()}]"); last = e["end"]
        out.append(text[last:])
        return {"text": "".join(out)}
    return cached("pii2", MODELS["pii"], text, run)["text"]
