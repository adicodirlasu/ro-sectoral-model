#!/usr/bin/env python3
"""
Step 5: Fetch official texts for the remaining PARTIAL / UNVERIFIED rows in
10_TVA_sectorial_lunar_2018_2028_supliment.csv:
  1. Directiva (UE) 2026/2653 (EUR-Lex) extending VAT reverse charge through 31.12.2030
  2. OUG nr. 52/2026 (or current Dec 2026 OUG) & Cod fiscal art. 331 (ANAF / legislatie.just.ro)
  3. OUG nr. 89/2018, Legea nr. 60/2019, OUG nr. 85/2022 (cereals reverse charge 2019-2026)
  4. OUG nr. 226/2020 & OUG nr. 130/2021 (housing 5% VAT deferral to 2022)
  5. OUG nr. 32/2016 (agricultural inputs 9% introduction date, 01.08.2016)
"""

import hashlib
import json
import os
import re
import ssl
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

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

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ro-RO,ro;q=0.9,en;q=0.8",
}
CTX = ssl.create_default_context()


def fetch_url(url: str, timeout: int = 25) -> tuple[int, bytes, str]:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            return resp.getcode(), resp.read(), resp.geturl()
    except urllib.error.HTTPError as e:
        return e.code, b"", url
    except Exception as e:
        return -1, str(e).encode("utf-8", errors="replace"), url


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def strip_html(b: bytes) -> str:
    txt = b.decode("utf-8", errors="replace")
    txt = re.sub(r"<script.*?</script>", " ", txt, flags=re.S | re.I)
    txt = re.sub(r"<style.*?</style>", " ", txt, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    targets = [
        ("eurlex_dir_2026_2653_ro", "https://eur-lex.europa.eu/legal-content/RO/TXT/HTML/?uri=ELI:DIR:2026:2653:OJ"),
        ("eurlex_dir_2026_2653_en", "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=ELI:DIR:2026:2653:OJ"),
        ("anaf_cod_fiscal_2023", "https://static.anaf.ro/static/10/Anaf/legislatie/Cod_fiscal_norme_2023.htm"),
        ("anaf_cod_fiscal_2026", "https://static.anaf.ro/static/10/Anaf/legislatie/Cod_fiscal_norme_2026.htm"),
        ("leg_just_oug_85_2022", "https://legislatie.just.ro/Public/DetaliiDocument/256414"),
        ("leg_just_oug_89_2018", "https://legislatie.just.ro/Public/DetaliiDocument/205466"),
        ("leg_just_oug_226_2020", "https://legislatie.just.ro/Public/DetaliiDocument/235776"),
        ("leg_just_oug_130_2021", "https://legislatie.just.ro/Public/DetaliiDocument/249894"),
        ("leg_just_oug_32_2016", "https://legislatie.just.ro/Public/DetaliiDocument/179726"),
        ("leg_just_l_296_2020", "https://legislatie.just.ro/Public/DetaliiDocument/235147"),
        ("leg_just_search_oug_2026", "https://legislatie.just.ro/Public/RezultateCautare?TipAct=5&An=2026&CuvantCheie=331"),
        ("gov_ro_press_dec_2026", "https://gov.ro/ro/guvernul/sedinte-guvern"),
    ]

    results = []
    for name, url in targets:
        c, data, final_url = fetch_url(url, timeout=25)
        ok = c == 200 and len(data) > 500
        digest = ""
        snippets = []
        if ok:
            ext = ".htm" if "htm" in url.lower() else ".html"
            sp = os.path.join(RAW_DIR, f"{name}{ext}")
            with open(sp, "wb") as f:
                f.write(data)
            digest = sha256_bytes(data)
            txt = strip_html(data)
            for kw in ("2030", "31 decembrie 2026", "331", "140.000", "226/2020", "130/2021", "85/2022", "89/2018", "32/2016", "cereale", "2653"):
                idx = txt.lower().find(kw.lower())
                if idx != -1:
                    snippets.append(f"[{kw}] {txt[max(0, idx-80):idx+220]}")
        print(f"  {name}: HTTP {c}, len={len(data)}, hits={len(snippets)}")
        results.append({
            "name": name,
            "url": url,
            "final_url": final_url,
            "http_status": c,
            "bytes": len(data),
            "sha256": digest,
            "hits": snippets[:6],
        })

    with open(os.path.join(OUT_DIR, "_legislatie_fetch_log.json"), "w", encoding="utf-8") as f:
        json.dump({"timestamp": datetime.now(ZoneInfo("Europe/Bucharest")).isoformat(), "results": results}, f, indent=2, ensure_ascii=False)
    print("DONE Step 5 fetch.")


if __name__ == "__main__":
    main()
