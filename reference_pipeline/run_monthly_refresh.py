"""
Orchestrator lunar automat pentru Modelul Sectorial al Economiei Romaniei (12-24 luni).

Etape:
  1. Actualizare non-distructiva a datelor publice (Eurostat SDMX, FRED, Energy-Charts/ENTSO-E)
     in data_monthly_refresh/refresh_YYYY-MM-DD/ (cu fallback gratios daca offline/timeout).
  2. Re-rularea modelului real (sectoral_forecaster_ro.py --mode real --out-dir results_real_backtest_YYYY-MM-DD)
     si verificarea integritatii (na=0, inf=0 pe CSV-urile de backtest/prognoza).
  3. Generarea raportului lunar Markdown cu delta fata de rularea anterioara (daca exista).
  4. Regenerarea celor 6 figuri 300 DPI, a Research Paper-ului PDF si a prezentarii PPTX
     (cu arhive lunare datate YYYY-MM in research_paper/archive/).

Exemplu:
  python3 reference_pipeline/run_monthly_refresh.py
  python3 reference_pipeline/run_monthly_refresh.py --skip-fetch --skip-model
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


PUBLIC_SOURCES = [
    {
        "id": "eurostat_namq_10_a10_ro",
        "url": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/namq_10_a10?format=JSON&geo=RO&na_item=B1G&s_adj=NSA&sinceTimePeriod=2006-Q1",
        "filename": "eurostat_namq_10_a10_RO.json",
        "kind": "json",
    },
    {
        "id": "eurostat_nama_10_a64_ro",
        "url": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nama_10_a64?format=JSON&geo=RO&na_item=B1G&sinceTimePeriod=2006",
        "filename": "eurostat_nama_10_a64_RO.json",
        "kind": "json",
    },
    {
        "id": "fred_nasdaq100",
        "url": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=NASDAQ100",
        "filename": "fred_NASDAQ100.csv",
        "kind": "csv",
    },
    {
        "id": "fred_us_soft_capex",
        "url": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=B985RX1Q020SBEA",
        "filename": "fred_B985RX1Q020SBEA.csv",
        "kind": "csv",
    },
    {
        "id": "energy_charts_ro_hydro",
        "url": "https://api.energy-charts.info/fill_level?country=ro",
        "filename": "energy_charts_RO_hydro_fill.json",
        "kind": "json",
    },
]


def _fetch_public_sources(out_dir: Path, timeout_s: int = 15) -> List[Dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    results: List[Dict] = []
    for src in PUBLIC_SOURCES:
        rec = {"id": src["id"], "url": src["url"], "file": src["filename"], "status": "PENDING", "bytes": 0, "note": ""}
        req = urllib.request.Request(src["url"], headers={"User-Agent": "RO-Sectoral-Forecaster/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                data = resp.read()
                if len(data) < 64:
                    rec["status"] = "EMPTY_RESPONSE"
                    rec["note"] = f"HTTP {resp.status}, payload prea mic ({len(data)} B)"
                else:
                    dest = out_dir / src["filename"]
                    dest.write_bytes(data)
                    rec["status"] = "OK"
                    rec["bytes"] = len(data)
                    rec["note"] = f"HTTP {resp.status}"
        except urllib.error.HTTPError as e:
            rec["status"] = f"HTTP_ERR_{e.code}"
            rec["note"] = str(e.reason)
        except Exception as e:
            rec["status"] = "SKIPPED_OFFLINE"
            rec["note"] = f"{type(e).__name__}: {e}"
        results.append(rec)
        print(f"[FETCH] {rec['id']}: {rec['status']} ({rec['bytes']} B) {rec['note']}")
    manifest = {"timestamp": dt.datetime.now().isoformat(timespec="seconds"), "sources": results}
    (out_dir / "refresh_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def _list_res_dirs(ws_root: Path) -> List[Path]:
    return sorted(
        p for p in ws_root.iterdir()
        if p.is_dir()
        and re.match(r"^results_real_backtest_\d{4}-\d{2}-\d{2}$", p.name)
        and (p / "backtest_metrics_ex_covid.csv").exists()
    )


def _pick_csv(res_dir: Path, pattern: str) -> Optional[Path]:
    matches = sorted(p for p in res_dir.glob(pattern) if "-Desktop-" not in p.name)
    return matches[-1] if matches else None


def _validate_outputs(res_dir: Path) -> Dict[str, Dict]:
    summary: Dict[str, Dict] = {}
    for pat in (
        "backtest_metrics_ex_covid.csv",
        "backtest_metrics_full_oos.csv",
        "forecast_reconciled_quarterly_*.csv",
        "forecast_reconciled_annual_*.csv",
    ):
        fp = _pick_csv(res_dir, pat)
        if fp is None:
            raise FileNotFoundError(f"CSV obligatoriu lipsa ({pat}) in {res_dir}")
        df = pd.read_csv(fp)
        num = df.select_dtypes(include=[np.number])
        n_inf = int(np.isinf(num.to_numpy()).sum()) if not num.empty else 0
        n_na = int(df.isna().sum().sum())
        summary[fp.name] = {"rows": len(df), "na": n_na, "inf": n_inf}
        if n_inf > 0 or n_na > 0:
            raise ValueError(f"Eroare calitate in {fp.name}: na={n_na}, inf={n_inf}")
    return summary


def _write_monthly_report(
    run_date: str,
    res_dir: Path,
    prev_dir: Optional[Path],
    fetch_results: List[Dict],
    val_summary: Dict[str, Dict],
) -> Path:
    met_ec = pd.read_csv(_pick_csv(res_dir, "backtest_metrics_ex_covid.csv"))
    ann = pd.read_csv(_pick_csv(res_dir, "forecast_reconciled_annual_*.csv"))
    fc_q = pd.read_csv(_pick_csv(res_dir, "forecast_reconciled_quarterly_*.csv"))
    clv = pd.read_csv(_pick_csv(res_dir, "ro_real_clv20_validation.csv"))

    prev_ann = None
    if prev_dir is not None:
        pf = _pick_csv(prev_dir, "forecast_reconciled_annual_*.csv")
        if pf is not None:
            prev_ann = pd.read_csv(pf)

    lines: List[str] = [
        f"# Raport Lunar — Forecast Sectorial România ({run_date})",
        "",
        f"- **Folder rezultate:** `{res_dir.name}`",
        f"- **Rulare anterioară comparată:** `{prev_dir.name if prev_dir else 'N/A (prima rulare comparată)'}`",
        "",
        "## 1. Status Actualizare Date Publice",
        "",
        "| Sursă | Status | Dimensiune (B) | Detalii |",
        "| :--- | :---: | :---: | :--- |",
    ]
    if fetch_results:
        for r in fetch_results:
            lines.append(f"| `{r['id']}` | `{r['status']}` | {r['bytes']} | {r['note']} |")
    else:
        lines.append("| *(skip-fetch)* | `SKIPPED` | 0 | Actualizare online omisă prin flag `--skip-fetch` |")

    lines += [
        "",
        "## 2. Validare Contabilă & Metrici Backtest (Ex-COVID)",
        "",
        f"- **CLV20 vs. Eurostat `namq_10_a10`:** `MAE max = {clv['mae_diff_pp'].max():.5f} pp`, `Diff max = {clv['max_diff_pp'].max():.5f} pp`",
        "",
        "| Orizont | `VAB_TOTAL` (`ENS` / `Theil-U`) | `IND` (`ENS` / `Theil-U`) | `SRV_TOT` (`ENS` / `Theil-U`) | `B1_AGR` (`DM_p`) |",
        "| :---: | :---: | :---: | :---: | :---: |",
    ]
    for h in (1, 4, 8):
        sub = met_ec[met_ec["horizon_Q"] == h].set_index("sector")
        lines.append(
            f"| `h={h}Q` | {sub.loc['VAB_TOTAL','RMSFE_ENS']:.3f} / **{sub.loc['VAB_TOTAL','TheilU_vs_AR4']:.3f}** | "
            f"{sub.loc['IND','RMSFE_ENS']:.3f} / {sub.loc['IND','TheilU_vs_AR4']:.3f} | "
            f"{sub.loc['SRV_TOT','RMSFE_ENS']:.3f} / {sub.loc['SRV_TOT','TheilU_vs_AR4']:.3f} | "
            f"{sub.loc['B1_AGR','RMSFE_ENS']:.3f} (`p={sub.loc['B1_AGR','DM_p_HLN']:.4f}`) |"
        )

    lines += [
        "",
        "## 3. Prognoza Anuală Reconciliată (`yoy_anual_pct` și revizuire vs. luna anterioară)",
        "",
        "| An | Sector | Prognoză curentă (%) | Contribuție (pp) | Revizuire vs. anterior (pp) |",
        "| :---: | :--- | :---: | :---: | :---: |",
    ]
    key_secs = ["VAB_TOTAL", "IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR"]
    for yr in sorted(ann["an"].unique()):
        for sc in key_secs:
            sub = ann[(ann["an"] == yr) & (ann["sector"] == sc)]
            if sub.empty:
                continue
            val = float(sub["yoy_anual_pct"].iloc[0])
            cpp = float(sub["contrib_VAB_pp"].iloc[0])
            d_str = "—"
            if prev_ann is not None:
                psub = prev_ann[(prev_ann["an"] == yr) & (prev_ann["sector"] == sc)]
                if not psub.empty:
                    diff = val - float(psub["yoy_anual_pct"].iloc[0])
                    d_str = f"{diff:+.3f}"
            lines.append(f"| {yr} | `{sc}` | {val:+.3f}% | {cpp:+.4f} | {d_str} |")

    lines += [
        "",
        "## 4. Verificare Integritate CSV",
        "",
    ]
    for fn, st in val_summary.items():
        lines.append(f"- `{fn}`: `{st['rows']}` rânduri, `na={st['na']}`, `inf={st['inf']}`")

    q_first = fc_q[fc_q["sector"] == "VAB_TOTAL"].sort_values("orizont_Q").iloc[0]
    lines += [
        "",
        f"*Nowcast curent:* `{q_first['trimestru']}` `VAB_TOTAL = {float(q_first['yoy_reconciliat_pct']):+.2f}%` "
        f"(interval 90% Split Conformal: `[{float(q_first['conformal90_low_pct']):+.2f}%, {float(q_first['conformal90_high_pct']):+.2f}%]`).",
        "",
    ]
    rep_path = res_dir / f"Raport_Lunar_Forecast_Sectorial_{run_date}.md"
    rep_path.write_text("\n".join(lines), encoding="utf-8")
    return rep_path


def main() -> None:
    ws_root = Path(__file__).resolve().parents[1]
    ref_dir = ws_root / "reference_pipeline"
    parser = argparse.ArgumentParser(description="Orchestrator actualizare lunara model sectorial Romania")
    parser.add_argument("--date", type=str, default=dt.date.today().isoformat(), help="Data rularii YYYY-MM-DD")
    parser.add_argument("--skip-fetch", action="store_true", help="Omite descarcarea datelor publice online")
    parser.add_argument("--skip-model", action="store_true", help="Omite re-rularea modelului (foloseste cel mai recent folder)")
    args = parser.parse_args()

    run_date = args.date
    ym_tag = run_date[:7]

    # 1) Actualizare non-distructiva date publice
    fetch_results: List[Dict] = []
    if not args.skip_fetch:
        fetch_dir = ws_root / "data_monthly_refresh" / f"refresh_{run_date}"
        fetch_results = _fetch_public_sources(fetch_dir)

    # Identificam folderul anterior (strict diferit de cel curent)
    existing_dirs = _list_res_dirs(ws_root)
    target_res_dir = ws_root / f"results_real_backtest_{run_date}"
    prev_candidates = [d for d in existing_dirs if d.name != target_res_dir.name]
    prev_dir = prev_candidates[-1] if prev_candidates else None

    # 2) Re-rulare model sectorial real
    if not args.skip_model:
        cmd_model = [
            sys.executable,
            str(ref_dir / "sectoral_forecaster_ro.py"),
            "--mode", "real",
            "--out-dir", target_res_dir.name,
        ]
        print(f"[RUN] {' '.join(cmd_model)}")
        res = subprocess.run(cmd_model, cwd=str(ws_root))
        if res.returncode != 0:
            raise RuntimeError(f"sectoral_forecaster_ro.py a esuat cu exit code {res.returncode}")
        res_dir = target_res_dir
    else:
        res_dir = target_res_dir if target_res_dir.exists() else (existing_dirs[-1] if existing_dirs else target_res_dir)
        print(f"[SKIP-MODEL] Folosesc rezultatele din {res_dir.name}")

    # 3) Validare CSV-uri si raport lunar
    val_summary = _validate_outputs(res_dir)
    rep_path = _write_monthly_report(run_date, res_dir, prev_dir, fetch_results, val_summary)
    print(f"[REPORT] Salvat {rep_path}")

    # 4) Regenerare figuri, PDF si PPTX (cu arhiva YYYY-MM)
    steps = [
        [sys.executable, str(ref_dir / "generate_paper_figures.py"), "--res-dir", str(res_dir)],
        [sys.executable, str(ref_dir / "build_research_paper_pdf.py"), "--archive-tag", ym_tag],
        [sys.executable, str(ref_dir / "build_presentation_pptx.py"), "--res-dir", str(res_dir), "--archive-tag", ym_tag],
        [sys.executable, str(ref_dir / "build_website.py"), "--res-dir", str(res_dir), "--docs-dir", "docs"],
    ]
    for cmd in steps:
        print(f"[RUN] {' '.join(cmd)}")
        res = subprocess.run(cmd, cwd=str(ws_root))
        if res.returncode != 0:
            raise RuntimeError(f"Pas esuat ({cmd[1]}) cu exit code {res.returncode}")

    print("\n=== SUMAR LIVRABILE ACTUALIZATE ===")
    for p in [
        rep_path,
        ws_root / "Research_Paper_Forecast_Sectorial_Romania_2026.pdf",
        ws_root / "research_paper" / "archive" / f"Research_Paper_Forecast_Sectorial_Romania_{ym_tag}.pdf",
        ws_root / "Prezentare_Forecast_Sectorial_Romania_2026.pptx",
        ws_root / "research_paper" / "archive" / f"Prezentare_Forecast_Sectorial_Romania_{ym_tag}.pptx",
        ws_root / "docs" / "index.html",
        ws_root / "docs" / "assets" / "charts_data.js",
    ]:
        if p.exists():
            print(f"  [OK] {p.relative_to(ws_root)} ({p.stat().st_size / 1024:.1f} KB)")
        else:
            print(f"  [WARN] Lipseste: {p}")


if __name__ == "__main__":
    main()
