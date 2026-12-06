"""Full demo: start the legacy ERP, process the 5-case inbox, owner approves two orders, a held one is refused."""
import os, pathlib, shutil, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[1]
env = {**os.environ, "PYTHONPATH": str(ROOT), "SK_DB": str(ROOT / "out" / "erp.db"), "PYTHONIOENCODING": "utf-8"}
py = sys.executable


def sh(*a):
    print(f"\n$ python -m purjadesk {' '.join(a)}", flush=True)
    subprocess.run([py, "-m", "purjadesk", *a], cwd=ROOT, env=env, check=True)


shutil.rmtree(ROOT / "out", ignore_errors=True); (ROOT / "out").mkdir()
subprocess.run([py, "-c", "import erp.shopkeeper as s; s.seed(s.DB)"], cwd=ROOT, env=env, check=True)
erp = subprocess.Popen([py, "erp/shopkeeper.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    sh("run", "samples/inbox.json")
    sh("approve", "case1", "--by", "Owner (Rajpura)")
    sh("approve", "case5", "--by", "Owner (Rajpura)")
    sh("approve", "case4", "--by", "Owner (Rajpura)")
    print("\nOpen out/report.html")
finally:
    erp.terminate()
