#!/usr/bin/env python3
"""
Step 6b:
  1. Exact local validation of official 3-month SX8P vs EXV3.DE ETF proxy.
  2. Fetch & parse public S&P Global BCR Romania Manufacturing PMI press releases
     from the real links discovered on pmi.spglobal.com/Public/Release/PressReleases.
"""

import csv
import hashlib
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
import numpy as np
import pandas as pd

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
SUP_DIR = os.path.join(BASE_DRIVE, "date_suplimentare_2026-12-28")
OUT_DIR = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "06_BCR_PMI_si_Tech_EU",
)
RAW_DIR = os.path.join(
    BASE_DRIVE, "date_suplimentare_completare_2026-12-28", "raw_surse", "pmi_tech"
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
}
CTX = ssl.create_default_context()


def fetch_url(url: str, timeout: int = 20) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            return resp.getcode(), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return -1, b""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    # 1. Exact local SX8P vs EXV3.DE overlap validation
    print("=== 1. Exact SX8P vs EXV3.DE Validation ===")
    sx8p = pd.read_csv(os.path.join(SUP_DIR, "08_IT/08_STOXX_Europe_600_Technology_SX8P_oficial_ultimele_3_luni.csv"))
    exv3 = pd.read_csv(os.path.join(SUP_DIR, "08_IT/08_PROXY_ETF_iShares_STOXX_Europe_600_Technology_EXV3_DE_zilnic.csv"))

    sx8p["data"] = pd.to_datetime(sx8p["data"]).dt.strftime("%Y-%m-%d")
    exv3["data"] = pd.to_datetime(exv3["data"]).dt.strftime("%Y-%m-%d")
    m = pd.merge(sx8p, exv3, on="data", how="inner").sort_values("data")

    m["r_sx8p"] = m["valoare_indice"].pct_change()
    m["r_exv3_close"] = m["inchidere_EUR"].pct_change()
    m["r_exv3_adj"] = m["inchidere_ajustata_distributii_EUR"].pct_change()
    mc = m.dropna()

    val_rows = []
    for col, label in [
        ("inchidere_EUR", "EXV3.DE_close_EUR"),
        ("inchidere_ajustata_distributii_EUR", "EXV3.DE_adj_total_return_EUR"),
    ]:
        rcol = "r_exv3_close" if col == "inchidere_EUR" else "r_exv3_adj"
        corr_lvl = float(np.corrcoef(mc["valoare_indice"], mc[col])[0, 1])
        corr_ret = float(np.corrcoef(mc["r_sx8p"], mc[rcol])[0, 1])
        beta = float(np.cov(mc[rcol], mc["r_sx8p"])[0, 1] / np.var(mc["r_sx8p"], ddof=1))
        te_ann = float(np.std(mc[rcol] - mc["r_sx8p"], ddof=1) * np.sqrt(252) * 100)
        td_ann = float(np.mean(mc[rcol] - mc["r_sx8p"]) * 252 * 100)
        val_rows.append({
            "proxy_serie": label,
            "sursa_oficiala": "SX8P (h_3msx8p.txt)",
            "obs_proxy_total": len(exv3),
            "prima_data_proxy": exv3["data"].min(),
            "ultima_data_proxy": exv3["data"].max(),
            "overlap_zile": len(m),
            "overlap_start": m["data"].min(),
            "overlap_end": m["data"].max(),
            "corr_nivel": round(corr_lvl, 6),
            "corr_randament_zilnic": round(corr_ret, 6),
            "R2_randament_zilnic": round(corr_ret ** 2, 6),
            "beta_vs_SX8P": round(beta, 4),
            "tracking_error_anualizat_pct": round(te_ann, 3),
            "tracking_diff_anualizat_pct": round(td_ann, 3),
        })
        print(f"  {label}: overlap={len(m)} days, corr_lvl={corr_lvl:.4f}, corr_ret={corr_ret:.4f}, R2={corr_ret**2:.4f}, beta={beta:.4f}, TE={te_ann:.2f}%")

    val_csv = os.path.join(OUT_DIR, "06_validare_proxy_SX8P_vs_EXV3_DE.csv")
    with open(val_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(val_rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(val_rows)

    # 2. Check S&P Global press release index HTML already saved in RAW_DIR
    print("\n=== 2. Scanning S&P Global PMI Press Releases for Romania ===")
    idx_path = os.path.join(RAW_DIR, "spglobal_pmi_list.html")
    pmi_rows = []
    if os.path.exists(idx_path):
        html = open(idx_path, "r", encoding="utf-8", errors="replace").read()
        # Find anchors mentioning Romania
        matches = re.findall(r'<a[^>]*href="([^"]*PressRelease/[^"]+)"[^>]*>(.*?)</a>', html, re.S | re.I)
        ro_links = []
        for href, label in matches:
            clean_lbl = re.sub(r"<[^>]+>", " ", label)
            clean_lbl = re.sub(r"\s+", " ", clean_lbl).strip()
            if "romania" in clean_lbl.lower() or "bcr" in clean_lbl.lower():
                ro_links.append((href, clean_lbl))
        print(f"  Direct Romania links in current S&P Global page: {len(ro_links)}")
        for href, lbl in ro_links:
            print("   ", lbl, "->", href)
            if not href.startswith("http"):
                href = "https://www.pmi.spglobal.com" + href
            c, d = fetch_url(href)
            if c == 200 and d:
                txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", d.decode("utf-8", errors="replace"), flags=re.S | re.I)
                txt = re.sub(r"<[^>]+>", " ", txt)
                txt = re.sub(r"\s+", " ", txt).strip()
                sp = os.path.join(RAW_DIR, f"spglobal_ro_{hashlib.md5(href.encode()).hexdigest()[:8]}.html")
                with open(sp, "wb") as f:
                    f.write(d)
                # Extract headline PMI figures
                nums = re.findall(r"\b([3-6]\d\.\d)\b", txt[:3500])
                pmi_rows.append({
                    "titlu": lbl,
                    "url": href,
                    "http_status": c,
                    "numere_detectate_inc": ";".join(nums[:10]),
                    "sha256": sha256_bytes(d),
                    "fragment": txt[:350],
                })
            time.sleep(0.5)

    # Also test S&P Global JSON endpoint for Romania PMI press release history
    for api_url in [
        "https://www.pmi.spglobal.com/Public/Release/GetReleases?language=en&country=Romania",
        "https://www.pmi.spglobal.com/Public/Home/PressReleases?language=en",
    ]:
        c, d = fetch_url(api_url)
        print(f"  API test {api_url}: HTTP {c}, len={len(d)}")
        if c == 200 and len(d) > 200 and "romania" in d.decode("utf-8", errors="replace").lower():
            with open(os.path.join(RAW_DIR, "spglobal_ro_api.txt"), "wb") as f:
                f.write(d)

    out_pmi = os.path.join(OUT_DIR, "06_SPGlobal_BCR_PMI_Romania_comunicate_detectate.csv")
    if pmi_rows:
        with open(out_pmi, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(pmi_rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(pmi_rows)
        print(f"Saved {out_pmi}: {len(pmi_rows)} releases")
    else:
        print("No direct Romania press releases on current S&P Global landing page (will check Erste press releases separately).")


if __name__ == "__main__":
    main()
