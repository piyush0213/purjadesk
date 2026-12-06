"""Synthetic master data of a two-wheeler spare-parts distributor in Punjab (mock ERP)."""

# sku, name, aliases (what mechanics actually say), fits, pack (units per box/peti), price_inr, stock
CATALOG = [
    ("BRK-SHOE-SPL", "Brake shoe set (drum) - Hero Splendor / Passion / HF Deluxe", "brake shoe, brake pad splendor, shoe set, ब्रेक शू", "Splendor, Passion, HF Deluxe", 10, 220, 12),
    ("BRK-SHOE-ACT", "Brake shoe set (drum) - Honda Activa / Dio", "activa brake shoe, scooty brake", "Activa, Dio", 10, 240, 30),
    ("BRK-DSC-PUL", "Disc brake pad - Bajaj Pulsar 150/180", "pulsar disc pad, front pad pulsar", "Pulsar 150, Pulsar 180", 10, 390, 18),
    ("BRK-DSC-APC", "Disc brake pad - TVS Apache RTR 160", "apache disc pad, apache pad", "Apache RTR 160", 10, 410, 0),
    ("SPK-CR7", "Spark plug CR7HSA (NGK)", "cr7, cr7 plug, plug cr7, ngk plug", "Splendor, Activa, Passion", 10, 120, 80),
    ("SPK-D8", "Spark plug D8EA (NGK)", "d8 plug, bullet plug", "Royal Enfield", 10, 180, 25),
    ("CHN-428", "Chain sprocket kit 428 - Splendor / Passion", "chain kit 428, chain set splendor, chain kit", "Splendor, Passion", 5, 1299, 9),
    ("CHN-520", "Chain sprocket kit 520 - Pulsar 150/180", "chain kit 520, chain set pulsar, chain kit", "Pulsar 150, Pulsar 180", 5, 1849, 6),
    ("TYR-9090-17", "Tyre 90/90-17 tubeless", "90/90-17, 90 90 17 tubeless, rear tyre 17", "Pulsar, Apache, Splendor+", 1, 1899, 14),
    ("TYR-275-18", "Tyre 2.75-18 tube type", "2.75-18, 275 18 tyre", "Splendor, Passion", 1, 1350, 20),
    ("TUB-300-18", "Tube 3.00-18", "tube 3.00-18, 300 18 tube, tube 18", "Splendor rear, Pulsar", 1, 260, 40),
    ("TUB-275-18", "Tube 2.75-18", "tube 2.75-18, 275 18 tube", "Splendor front", 1, 240, 35),
    ("OIL-20W40-1L", "Engine oil 20W40 1 litre", "20w40, engine oil 1 litre, mobil 1 litre, इंजन ऑयल", "All 4-stroke", 12, 415, 120),
    ("OIL-10W30-900", "Engine oil 10W30 900 ml (scooter)", "10w30, scooter oil, activa oil", "Activa, Jupiter", 12, 395, 48),
    ("CLT-PLT-ACT", "Clutch plate set - Honda Activa (CVT)", "activa clutch plate, clutch shoe activa, क्लच प्लेट एक्टिवा", "Activa", 5, 650, 9),
    ("CLT-PLT-SPL", "Clutch plate set - Hero Splendor", "splendor clutch plate", "Splendor, Passion", 5, 480, 15),
    ("CBL-BRK-PUL", "Brake cable - Bajaj Pulsar", "pulsar brake cable, brake wire pulsar", "Pulsar", 10, 95, 50),
    ("CBL-CLT-SPL", "Clutch cable - Hero Splendor", "splendor clutch cable, clutch wire", "Splendor", 10, 85, 60),
    ("CBL-ACC-ACT", "Accelerator cable - Honda Activa", "activa accelerator cable, race wire", "Activa", 10, 110, 30),
    ("BAT-12V5-AMR", "Battery 12V 5Ah (Amaron)", "battery 5ah, amaron battery", "Splendor, Activa", 1, 1650, 10),
    ("BLB-HL-35W", "Headlight bulb 12V 35/35W", "headlight bulb, bulb 35w", "Most commuters", 10, 60, 200),
    ("AIR-FLT-SPL", "Air filter - Hero Splendor", "splendor air filter", "Splendor, Passion", 10, 140, 40),
]

# Customers. history = past invoices for credit decisions.
CUSTOMERS = [
    {"id": "C001", "name": "Sharma Auto Works", "city": "Rajpura", "phone": "+91 98765 43210", "credit_limit": 50000, "credit_used": 31000,
     "history": [{"inv": "INV-2211", "amount": 8200, "days_overdue": 0}, {"inv": "INV-2240", "amount": 6400, "days_overdue": 0}], "lang": "hinglish"},
    {"id": "C002", "name": "Gill Two Wheelers", "city": "Ludhiana", "email": "purchase@gilltwowheelers.example", "credit_limit": 40000, "credit_used": 38200,
     "history": [{"inv": "INV-2104", "amount": 21400, "days_overdue": 47}, {"inv": "INV-2190", "amount": 16800, "days_overdue": 12}], "lang": "english"},
    {"id": "C003", "name": "Verma Puncture & Service", "city": "Patiala", "phone": "+91 99887 76655", "credit_limit": 30000, "credit_used": 4000,
     "history": [{"inv": "INV-2230", "amount": 4000, "days_overdue": 0}], "lang": "hindi"},
    {"id": "C004", "name": "Kaur Motors", "city": "Patiala", "phone": "+91 97800 11223", "credit_limit": 60000, "credit_used": 12000,
     "history": [{"inv": "INV-2201", "amount": 12000, "days_overdue": 0}], "lang": "hindi"},
]

RULES = {
    "overdue_hold_days": 30,          # any invoice overdue beyond this -> hold new orders
    "match_accept": 0.80,             # reranker score to accept a match
    "match_margin": 0.30,             # lead over the runner-up needed to accept
    "match_reject": 0.25,             # below this -> "not in catalogue"
    "pack_words": ["peti", "पेटी", "box", "dabba", "डब्बा", "carton", "case"],
}


def item(sku):
    for r in CATALOG:
        if r[0] == sku:
            return dict(zip(["sku", "name", "aliases", "fits", "pack", "price", "stock"], r))
    raise KeyError(sku)


def doc(r):
    return f"{r[1]}. Also called: {r[2]}. Fits: {r[3]}."
