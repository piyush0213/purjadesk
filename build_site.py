from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site"
OUT.mkdir(exist_ok=True)
for src, dest in [
    (ROOT / "web" / "index.html", OUT / "index.html"),
    (ROOT / "out" / "results.json", OUT / "cases.json"),
    (ROOT / "demo" / "purjadesk_demo.mp4", OUT / "demo.mp4"),
]:
    if not src.is_file():
        raise SystemExit(f"Missing deploy input: {src.relative_to(ROOT)}")
    shutil.copyfile(src, dest)
print("Built judge demo in site/")
