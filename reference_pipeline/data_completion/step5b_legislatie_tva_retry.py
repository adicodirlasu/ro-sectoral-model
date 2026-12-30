#!/usr/bin/env python3
"""
Step 5b: Polite retry of the 3 rate-limited legislatie.just.ro acts (OUG 85/2022,
OUG 89/2018, Legea 296/2020) and inspect downloaded ANAF Cod fiscal 2023 + OUG 226/2020
+ OUG 130/2021 + OUG 32/2016 texts to verify exact MO numbers and articles.
"""

import hashlib
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
OUT_DIR = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "05_TVA_fiscalitate_verificat",
)
RAW_DIR = os.path.join(
    BASE_DRIVE, "date_suplimentare_completare_2026-12-28", "raw_surse", "legislatie"
)
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
CTX = ssl.create_default_context()


def strip_html(b: bytes) -> str:
    txt = b.decode("utf-8", errors="replace")
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", txt, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = txt.replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", txt).strip()


def fetch_retry(name: str, url: str) -> dict:
    for attempt in range(2):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=25, context=CTX) as resp:
                data = resp.read()
                sp = os.path.join(RAW_DIR, f"{name}.html")
                with open(sp, "wb") as f:
                    f.write(data)
                txt = strip_html(data)
                print(f"  {name}: HTTP {resp.getcode()}, len={len(data)}, title_snip={txt[:140]}")
                return {"name": name, "url": url, "http": resp.getcode(), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "snippet": txt[:500]}
        except urllib.error.HTTPError as e:
            print(f"  {name} attempt {attempt+1}: HTTP {e.code}")
            time.sleep(5)
        except Exception as e:
            print(f"  {name} attempt {attempt+1}: ERR {e}")
            time.sleep(3)
    return {"name": name, "url": url, "http": -1, "sha256": "", "bytes": 0, "snippet": ""}


def main() -> None:
    retry_list = [
        ("leg_just_oug_85_2022", "https://legislatie.just.ro/Public/DetaliiDocument/256414"),
        ("leg_just_oug_89_2018", "https://legislatie.just.ro/Public/DetaliiDocument/205466"),
        ("leg_just_l_296_2020", "https://legislatie.just.ro/Public/DetaliiDocument/235147"),
    ]
    res = []
    for name, url in retry_list:
        res.append(fetch_retry(name, url))
        time.sleep(4)

    # Extract exact citations from ALREADY downloaded official files
    print("\n=== Extracting official citations from downloaded legislation ===")
    checks = [
        ("anaf_cod_fiscal_2023.htm", ["331", "31 decembrie 2026", "31 decembrie 2030", "140.000", "O.U.G. nr. 85/2022", "85/2022", "89/2018"]),
        ("leg_just_oug_226_2020.html", ["296/2020", "140.000", "ianuarie 2022"]),
        ("leg_just_oug_130_2021.html", ["140.000", "700.000", "291"]),
        ("leg_just_oug_32_2016.html", ["îngrășăminte", "pesticide", "9%", "291", "1 august 2016"]),
        ("leg_just_oug_85_2022.html", ["331", "2026", "cereale"]),
        ("leg_just_oug_89_2018.html", ["331", "2022", "cereale"]),
        ("leg_just_l_296_2020.html", ["140.000", "291", "5%"]),
    ]
    citations = {}
    for fname, kws in checks:
        fp = os.path.join(RAW_DIR, fname)
        if not os.path.exists(fp):
            continue
        txt = strip_html(open(fp, "rb").read())
        hits = []
        for kw in kws:
            idx = txt.lower().find(kw.lower())
            if idx != -1:
                hits.append({"kw": kw, "snip": txt[max(0, idx-100):idx+240]})
        citations[fname] = {"bytes": os.path.getsize(fp), "sha256": hashlib.sha256(open(fp, "rb").read()).hexdigest(), "hits": hits}
        print(f"  {fname}: {len(hits)} keyword hits")
        for h in hits[:3]:
            print(f"    [{h['kw']}] {h['snip'][:180]}")

    with open(os.path.join(OUT_DIR, "05_citatii_verificate_texte_oficiale.json"), "w", encoding="utf-8") as f:
        json.dump({"retries": res, "citations": citations}, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
