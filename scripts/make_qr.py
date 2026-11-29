"""Claim QR codes into qr_out/ (git-ignored: anyone holding them can claim the coins).
Writes one PNG per day and qr_out/qr_codes.pdf: A4 pages, six codes each, sorted by day, labelled with the day
and the hiding place. The admin page offers the same sheet. Usage: python scripts/make_qr.py"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from scripts._client import client
from lib import qr

sb, cfg = client()
base = cfg["APP_URL"]
if not qr.valid_base(base):
    sys.exit("Set APP_URL in .streamlit/secrets.toml to the deployed https://... address first: it is printed into every code.")

out = pathlib.Path("qr_out"); out.mkdir(exist_ok=True)
days = sb.table("days").select("date,secret,answer").order("date").execute().data
for d in days:
    url = qr.claim_url(base, d["secret"])
    (out / f"dia_{d['date'][-2:]}.png").write_bytes(qr.png(url))
    print(d["date"], url)
(out / "qr_codes.pdf").write_bytes(qr.pdf(days, base))
print(f"{len(days)} codes: {out / 'qr_codes.pdf'}")
