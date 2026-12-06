"""Generate the synthetic inbox: WhatsApp texts, a Hindi voice note, a photo of a handwritten chit and a PDF PO.
Synthetic data is allowed by the Infer-a-Thon rules; nothing here is a real customer.
"""
import asyncio, json, pathlib, random, subprocess
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageFilter

H = pathlib.Path(__file__).parent
random.seed(7)

inbox = [
    {"id": "case1", "channel": "whatsapp", "from": "+91 98765 43210", "type": "text",
     "body": "Bhaiya Splendor ke brake shoe 10 set aur CR7 wale plug 20 bhej do. Payment Friday ko kar dunga - Sharma Auto"},
    {"id": "case2", "channel": "whatsapp", "from": "+91 99887 76655", "type": "voice", "file": "case2_voice_hi.wav"},
    {"id": "case3", "channel": "whatsapp", "from": "+91 99887 76655", "type": "image", "file": "case3_chit.jpg",
     "caption": "ye list bhej rahe hain"},
    {"id": "case4", "channel": "email", "from": "purchase@gilltwowheelers.example", "type": "pdf", "file": "case4_po.pdf"},
    {"id": "case5", "channel": "whatsapp", "from": "+91 97800 11223", "type": "text",
     "body": "नमस्ते जी, 5 पेटी इंजन ऑयल 20W40 एक लीटर वाला और 2 एक्टिवा का क्लच प्लेट सेट भेज दीजिए। - कौर मोटर्स, पटियाला"},
]

VOICE = ("नमस्ते भैया, वर्मा पंक्चर से बोल रहा हूँ। पंद्रह सेट ब्रेक पैड भेज दो, वो स्प्लेंडर वाले, "
         "और चार नब्बे बटा नब्बे सत्रह ट्यूबलेस टायर। कल सुबह तक चाहिए।")


async def voice():
    mp3 = H / "case2_voice_hi.mp3"
    await edge_tts.Communicate(VOICE, "hi-IN-MadhurNeural", rate="+8%").save(str(mp3))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ar", "16000", "-ac", "1", str(H / "case2_voice_hi.wav")], check=True)
    mp3.unlink()


def chit():
    W, Hh = 900, 1150
    img = Image.new("RGB", (W, Hh), (246, 240, 222))
    d = ImageDraw.Draw(img)
    for y in range(140, Hh, 62):   # ruled notebook lines
        d.line([(40, y), (W - 40, y)], fill=(170, 190, 215), width=2)
    d.line([(110, 0), (110, Hh)], fill=(220, 150, 150), width=2)
    f = ImageFont.truetype("C:/Windows/Fonts/Inkfree.ttf", 46)
    fb = ImageFont.truetype("C:/Windows/Fonts/Inkfree.ttf", 54)
    lines = [("Verma Puncture - order", fb), ("", f), ("1)  Chain kit  -  3 set", f), ("2)  Plug CR7  -  10 pcs", f),
             ("3)  Tube 3.00-18  -  6", f), ("4)  Brake cable Pulsar - 4", f), ("", f), ("bill udhaar me likh dena", f)]
    y = 86
    for text, font in lines:
        x = 135 + random.randint(-6, 6)
        d.text((x, y + random.randint(-4, 4)), text, font=font, fill=(25, 35, 110))
        y += 62
    img = img.rotate(-2.2, expand=True, fillcolor=(90, 80, 70)).filter(ImageFilter.GaussianBlur(0.6))
    img.save(H / "case3_chit.jpg", quality=82)


def po():
    from playwright.sync_api import sync_playwright
    html = """<html><body style="font-family:Arial;padding:40px;font-size:15px">
<h2 style="margin:0">GILL TWO WHEELERS</h2><div>GT Road, Ludhiana, Punjab · GSTIN 03ABCDE1234F1Z5 (sample)</div>
<h3>PURCHASE ORDER  No. GTW/PO/2026/118 &nbsp;&nbsp; Date: 05/12/2026</h3>
<div>To: Your distributorship &nbsp;|&nbsp; Delivery: within 3 days &nbsp;|&nbsp; Terms: 30 days credit</div><br>
<table border=1 cellspacing=0 cellpadding=8 style="border-collapse:collapse;width:100%">
<tr style="background:#eee"><th>#</th><th>Description</th><th>Qty</th><th>Unit</th></tr>
<tr><td>1</td><td>Tyre 90/90-17 tubeless (rear)</td><td>8</td><td>nos</td></tr>
<tr><td>2</td><td>Engine oil 20W40 1 litre</td><td>24</td><td>btl</td></tr>
<tr><td>3</td><td>Disc brake pad - Apache RTR 160</td><td>10</td><td>set</td></tr>
</table><br><div>Authorised signatory: H. Gill</div></body></html>"""
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge"); pg = b.new_page()
        pg.set_content(html); pg.pdf(path=str(H / "case4_po.pdf"), format="A4"); b.close()


if __name__ == "__main__":
    asyncio.run(voice()); chit(); po()
    (H / "inbox.json").write_text(json.dumps(inbox, ensure_ascii=False, indent=1), encoding="utf-8")
    print("samples ready")
