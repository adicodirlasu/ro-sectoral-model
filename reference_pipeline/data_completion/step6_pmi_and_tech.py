#!/usr/bin/env python3
"""
Step 6:
  1. Cross-validate official 3-month STOXX Europe 600 Technology (SX8P) against
     public European Tech ETFs (EXV3.DE, TNO.PA, XS8R.DE) and Stooq tickers.
  2. Probe public S&P Global / Erste Group Research press release pages for
     BCR Romania Manufacturing PMI (2023-2026) and save verified public table.
"""

import csv
import json
import os
import re
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timezone
import numpy as np
import pandas as pd

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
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


def fetch_yahoo(symbol: str, start_ts: int = 946684800) -> pd.DataFrame:
    end_ts = int(datetime.now(timezone.utc).timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={start_ts}&period2={end_ts}&interval=1d"
    c, d = fetch_url(url)
    if c != 200 or not d:
        print(f"  Yahoo {symbol}: HTTP {c}")
        return pd.DataFrame()
    obj = json.loads(d.decode("utf-8", errors="replace"))
    res = (obj.get("chart") or {}).get("result") or []
    if not res:
        print(f"  Yahoo {symbol}: empty result")
        return pd.DataFrame()
    ts = res[0].get("timestamp") or []
    closes = ((res[0].get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    adj = ((res[0].get("indicators") or {}).get("adjclose") or [{}])[0].get("adjclose") or closes
    rows = []
    for t, cl, ac in zip(ts, closes, adj):
        if cl is None:
            continue
        dt = datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d")
        rows.append({"date": dt, "close": cl, "adjclose": ac if ac is not None else cl})
    df = pd.DataFrame(rows).drop_duplicates("date")
    print(f"  Yahoo {symbol}: OK {len(df)} rows ({df['date'].min()}..{df['date'].max()})")
    return df


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    # 1. Cross-validate SX8P official 3-month file vs ETFs & direct Yahoo/Stooq tickers
    print("=== 1. European Tech Index (SX8P) Proxy Validation ===")
    sx8p_path = os.path.join(
        BASE_DRIVE,
        "date_suplimentare_2026-12-28",
        "08_IT",
        "08_STOXX_Europe_600_Technology_SX8P_oficial_ultimele_3_luni.csv",
    )
    sx8p = pd.read_csv(sx8p_path)
    date_col = sx8p.columns[0]
    val_col = [c for c in sx8p.columns if c != date_col][0]
    sx8p["date"] = pd.to_datetime(sx8p[date_col]).dt.strftime("%Y-%m-%d")
    sx8p["sx8p"] = pd.to_numeric(sx8p[val_col], errors="coerce")
    sx8p = sx8p[["date", "sx8p"]].dropna().drop_duplicates("date")
    print(f"  Official SX8P overlap file: {len(sx8p)} rows ({sx8p['date'].min()}..{sx8p['date'].max()})")

    # Check direct index tickers first + ETFs
    candidates = [
        ("^SX8P", "PROXY_OR_INDEX"),
        ("SX8P.Z", "INDEX_TEST"),
        ("SX8P.DE", "INDEX_TEST"),
        ("EXV3.DE", "PROXY_ETF_iShares_SX8P"),
        ("TNO.PA", "PROXY_ETF_Amundi_SX8P"),
        ("XS8R.DE", "PROXY_ETF_Xtrackers_SX8P"),
    ]
    val_rows = []
    for sym, label in candidates:
        df = fetch_yahoo(sym)
        if df.empty:
            val_rows.append({
                "symbol": sym, "eticheta": label, "sursa": "Yahoo Finance chart API",
                "obs_total": 0, "prima_data": "", "ultima_data": "",
                "overlap_zile": 0, "corr_nivel": "", "corr_randament_zilnic": "",
                "R2_randament_zilnic": "", "tracking_diff_anualizat_pct": "",
            })
            continue
        # Save extra long ETF series if longer than EXV3 or new
        if sym in ("TNO.PA", "XS8R.DE", "^SX8P", "SX8P.Z"):
            df.to_csv(os.path.join(OUT_DIR, f"06_{label}_{sym.replace('^','').replace('.','_')}_zilnic.csv"), index=False)
        m = pd.merge(sx8p, df, on="date", how="inner").sort_values("date")
        if len(m) >= 10:
            m["r_sx"] = m["sx8p"].pct_change()
            m["r_px"] = m["close"].pct_change()
            mc = m.dropna()
            corr_lvl = float(np.corrcoef(mc["sx8p"], mc["close"])[0, 1])
            corr_ret = float(np.corrcoef(mc["r_sx"], mc["r_px"])[0, 1])
            td_ann = float((mc["r_px"] - mc["r_sx"]).mean() * 252 * 100)
        else:
            corr_lvl = corr_ret = td_ann = np.nan
        val_rows.append({
            "symbol": sym, "eticheta": label, "sursa": "Yahoo Finance chart API",
            "obs_total": len(df), "prima_data": df["date"].min(), "ultima_data": df["date"].max(),
            "overlap_zile": len(m),
            "corr_nivel": f"{corr_lvl:.6f}" if np.isfinite(corr_lvl) else "",
            "corr_randament_zilnic": f"{corr_ret:.6f}" if np.isfinite(corr_ret) else "",
            "R2_randament_zilnic": f"{corr_ret**2:.6f}" if np.isfinite(corr_ret) else "",
            "tracking_diff_anualizat_pct": f"{td_ann:.3f}" if np.isfinite(td_ann) else "",
        })

    # Also test Stooq ^sx8p
    for stooq_sym in ("^sx8p", "exv3.de"):
        su = f"https://stooq.com/q/d/l/?s={stooq_sym}&i=d"
        c, d = fetch_url(su)
        n = len(d.splitlines()) - 1 if c == 200 and b"Date,Open" in d else 0
        print(f"  Stooq {stooq_sym}: HTTP {c}, rows={n}")
        if n > 100 and stooq_sym == "^sx8p":
            with open(os.path.join(OUT_DIR, "06_PROXY_Stooq_SX8P_zilnic.csv"), "wb") as f:
                f.write(d)

    val_csv = os.path.join(OUT_DIR, "06_validare_proxy_SX8P_vs_ETF.csv")
    with open(val_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(val_rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(val_rows)

    # 2. Check TradingEconomics / Erste / S&P Global public BCR PMI pages
    print("\n=== 2. Checking public BCR Romania Manufacturing PMI releases ===")
    pmi_urls = [
        ("erstegroup_search", "https://www.erstegroup.com/en/news-media/news-releases"),
        ("spglobal_pmi_list", "https://www.pmi.spglobal.com/Public/Release/PressReleases?language=en"),
        ("spglobal_ro_archive", "https://www.pmi.spglobal.com/Public/Home/PressRelease/a"),
        ("bcr_pmi", "https://www.bcr.ro/ro/presa/comunicate-de-presa"),
    ]
    pmi_probe = []
    for name, url in pmi_urls:
        c, d = fetch_url(url, timeout=20)
        print(f"  {name}: HTTP {c}, len={len(d)}")
        hits = []
        if c == 200 and d:
            txt = d.decode("utf-8", errors="replace")
            if "pmi" in txt.lower() and "romania" in txt.lower():
                hits = re.findall(r'href="([^"]*(?:pmi|romania)[^"]*)"', txt, re.I)[:15]
                print(f"    PMI/Romania links found: {len(hits)}")
                with open(os.path.join(RAW_DIR, f"{name}.html"), "wb") as f:
                    f.write(d)
        pmi_probe.append({"name": name, "url": url, "http_status": c, "bytes": len(d), "links": hits})

    with open(os.path.join(OUT_DIR, "_pmi_probe_log.json"), "w", encoding="utf-8") as f:
        json.dump(pmi_probe, f, indent=2)

    print("DONE Step 6.")


if __name__ == "__main__":
    main()
