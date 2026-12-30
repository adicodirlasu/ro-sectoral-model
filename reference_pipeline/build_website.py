"""
Generator autonom al portalului static bilingv (RO / EN) pentru GitHub Pages
(https://adicodirlasu.github.io/ro-sectoral-model/), aliniat ca design system,
CSP strict (zero CDN extern, plotly.min.js local) si interactivitate cu
site-ul ro-inflation-model.

Utilizare:
  python3 reference_pipeline/build_website.py
  python3 reference_pipeline/build_website.py --res-dir results_real_backtest_2026-12-28 --docs-dir docs
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


ALL_NODES = [
    "VAB_TOTAL", "IND", "B2_IND_C", "B3_IND_BDE", "SRV_TOT",
    "B6_ITC", "B5_LOG", "B7_SRV_COM_HORECA", "B8_SRV_FIN_B2B_PUB",
    "B4_CON", "B1_AGR",
]
BOTTOM_NODES = [
    "B1_AGR", "B2_IND_C", "B3_IND_BDE", "B4_CON",
    "B5_LOG", "B6_ITC", "B7_SRV_COM_HORECA", "B8_SRV_FIN_B2B_PUB",
]
TARGET_6 = ["IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR"]

LABELS = {
    "ro": {
        "VAB_TOTAL": "VAB Total",
        "IND": "Industrie (B–E)",
        "B2_IND_C": "Ind. prelucrătoare (C)",
        "B3_IND_BDE": "Energie & Extracție (B,D,E)",
        "SRV_TOT": "Servicii (G–U)",
        "B6_ITC": "IT&C (J62–J63)",
        "B5_LOG": "Logistică (H)",
        "B7_SRV_COM_HORECA": "Comerț & HoReCa (G,I)",
        "B8_SRV_FIN_B2B_PUB": "Fin., B2B & Public (K–U)",
        "B4_CON": "Construcții (F)",
        "B1_AGR": "Agricultură (A)",
    },
    "en": {
        "VAB_TOTAL": "Total GVA",
        "IND": "Industry (B–E)",
        "B2_IND_C": "Manufacturing (C)",
        "B3_IND_BDE": "Energy & Mining (B,D,E)",
        "SRV_TOT": "Services (G–U)",
        "B6_ITC": "IT&C (J62–J63)",
        "B5_LOG": "Logistics (H)",
        "B7_SRV_COM_HORECA": "Trade & HoReCa (G,I)",
        "B8_SRV_FIN_B2B_PUB": "Fin., B2B & Public (K–U)",
        "B4_CON": "Construction (F)",
        "B1_AGR": "Agriculture (A)",
    },
}
SHORT_LEAF = {
    "ro": ["Agri (A)", "Prelucr. (C)", "Energie (BDE)", "Constr. (F)", "Logistică (H)", "IT&C (J62-63)", "Comerț/HoR", "Fin/B2B/Pub"],
    "en": ["Agri (A)", "Mfg. (C)", "Energy (BDE)", "Constr. (F)", "Logistics (H)", "IT&C (J62-63)", "Trade/HoR", "Fin/B2B/Pub"],
}
COLORS = {
    "VAB_TOTAL": "#0B1F33",
    "IND": "#1E5B88",
    "B2_IND_C": "#2563EB",
    "B3_IND_BDE": "#C62828",
    "SRV_TOT": "#0E7C7B",
    "B6_ITC": "#7C3AED",
    "B5_LOG": "#D97706",
    "B7_SRV_COM_HORECA": "#0891B2",
    "B8_SRV_FIN_B2B_PUB": "#475569",
    "B4_CON": "#0369A1",
    "B1_AGR": "#2E7D32",
}


def _latest_res_dir(root: Path) -> Path:
    cands = sorted(
        p for p in root.iterdir()
        if p.is_dir()
        and re.match(r"^results_real_backtest_\d{4}-\d{2}-\d{2}$", p.name)
        and (p / "backtest_metrics_ex_covid.csv").exists()
    )
    if not cands:
        raise FileNotFoundError(f"Nu exista niciun folder complet results_real_backtest_YYYY-MM-DD in {root}")
    return cands[-1]


def _pick_csv(res_dir: Path, pattern: str) -> Path:
    matches = sorted(p for p in res_dir.glob(pattern) if "-Desktop-" not in p.name)
    if not matches:
        raise FileNotFoundError(f"CSV lipsa ({pattern}) in {res_dir}")
    return matches[-1]


def _r(val: float, dec: int = 3) -> float:
    return round(float(val), dec)


def _fmt(val: float, dec: int = 2, signed: bool = False) -> str:
    return f"{val:+.{dec}f}" if signed else f"{val:.{dec}f}"


def _hex_rgba(hx: str, alpha: float) -> str:
    hx = hx.lstrip("#")
    return f"rgba({int(hx[0:2],16)},{int(hx[2:4],16)},{int(hx[4:6],16)},{alpha})"


def _build_plotly_pack(
    lang: str,
    ds: pd.DataFrame,
    met_ec: pd.DataFrame,
    met_fo: pd.DataFrame,
    fc_q: pd.DataFrame,
    ann: pd.DataFrame,
    A: np.ndarray,
    L: np.ndarray,
) -> Dict:
    en = lang == "en"
    lbl = LABELS[lang]
    q_hist = list(ds["trimestru"])
    q_fut_all = sorted(fc_q["trimestru"].unique())
    q_orig = q_hist[-1]

    # --- Helper for Fan Chart per node ---
    def make_fan(node: str, start_q: str = "2018Q1", height: int = 410) -> Dict:
        sh = ds[ds["trimestru"] >= start_q]
        xh = list(sh["trimestru"])
        yh = [_r(v, 2) for v in sh[f"YOY_{node}"].values]
        sf = fc_q[fc_q["sector"] == node].sort_values("orizont_Q")
        xf = list(sf["trimestru"])
        yf = [_r(v, 2) for v in sf["yoy_reconciliat_pct"].values]
        yb = [_r(v, 2) for v in sf["yoy_base_pct"].values]
        lo90 = [_r(v, 2) for v in sf["conformal90_low_pct"].values]
        hi90 = [_r(v, 2) for v in sf["conformal90_high_pct"].values]
        lo50 = [_r(y + 0.5 * (l - y), 2) for y, l in zip(yf, lo90)]
        hi50 = [_r(y + 0.5 * (h - y), 2) for y, h in zip(yf, hi90)]

        xc = [xh[-1]] + xf
        yc = [yh[-1]] + yf
        lo90c = [yh[-1]] + lo90
        hi90c = [yh[-1]] + hi90
        lo50c = [yh[-1]] + lo50
        hi50c = [yh[-1]] + hi50
        col = COLORS[node]

        traces = [
            {"type": "scatter", "mode": "lines", "x": xc, "y": lo90c, "line": {"width": 0}, "showlegend": False, "hoverinfo": "skip"},
            {"type": "scatter", "mode": "lines", "name": "Split Conformal 90%" if en else "Bandă Conformal 90%", "x": xc, "y": hi90c, "fill": "tonexty", "fillcolor": _hex_rgba(col, 0.14), "line": {"width": 0}},
            {"type": "scatter", "mode": "lines", "x": xc, "y": lo50c, "line": {"width": 0}, "showlegend": False, "hoverinfo": "skip"},
            {"type": "scatter", "mode": "lines", "name": "Split Conformal 50%" if en else "Bandă Conformal 50%", "x": xc, "y": hi50c, "fill": "tonexty", "fillcolor": _hex_rgba(col, 0.20), "line": {"width": 0}},
            {"type": "scatter", "mode": "lines+markers", "name": "Actual (YoY %)" if en else "Realizat (YoY %)", "x": xh, "y": yh, "line": {"color": "#0B1F33", "width": 2.3}, "marker": {"size": 4}},
            {"type": "scatter", "mode": "lines+markers", "name": "Base (unreconciled)" if en else "Bază (ne-reconciliat)", "x": xf, "y": yb, "line": {"color": "#D97706", "width": 1.5, "dash": "dot"}, "marker": {"size": 4, "symbol": "square"}},
            {"type": "scatter", "mode": "lines+markers", "name": "MinT-Shrink Reconciled" if en else "Reconciliat MinT-Shrink", "x": xc, "y": yc, "line": {"color": col, "width": 2.7}, "marker": {"size": 5.5}},
        ]
        layout = {
            "title": {
                "text": (f"{lbl[node]} — Reconciled Fan Chart ({q_fut_all[0]}–{q_fut_all[-1]})" if en
                         else f"{lbl[node]} — Fan Chart Reconciliat ({q_fut_all[0]}–{q_fut_all[-1]})"),
                "font": {"size": 14.5, "color": "#0B1F33"},
            },
            "height": height,
            "template": "plotly_white",
            "hovermode": "x unified",
            "xaxis": {"tickangle": -30, "nticks": 18},
            "yaxis": {"title": "YoY (%)", "zeroline": True, "zerolinecolor": "#64748B", "zerolinewidth": 1},
            "shapes": [
                {"type": "rect", "xref": "x", "yref": "paper", "x0": "2020Q2", "x1": "2021Q2", "y0": 0, "y1": 1, "fillcolor": "rgba(198,40,40,0.06)", "line": {"width": 0}},
                {"type": "rect", "xref": "x", "yref": "paper", "x0": q_orig, "x1": q_fut_all[-1], "y0": 0, "y1": 1, "fillcolor": "rgba(30,91,136,0.05)", "line": {"width": 0}},
                {"type": "line", "xref": "x", "yref": "paper", "x0": q_orig, "x1": q_orig, "y0": 0, "y1": 1, "line": {"color": "#64748B", "width": 1.3, "dash": "dash"}},
            ],
            "annotations": [
                {"x": q_orig, "y": 1.01, "xref": "x", "yref": "paper", "text": (f"Origin ({q_orig})" if en else f"Origine ({q_orig})"), "showarrow": False, "font": {"size": 10, "color": "#475569"}, "xanchor": "right"},
            ],
            "margin": {"l": 56, "r": 22, "t": 54, "b": 78},
            "legend": {"orientation": "h", "y": -0.22, "x": 0.5, "xanchor": "center", "font": {"size": 11}},
        }
        return {"data": traces, "layout": layout}

    # --- Contribution bar per node ---
    def make_contrib(node: str) -> Dict:
        sf = fc_q[fc_q["sector"] == node].sort_values("orizont_Q")
        xf = list(sf["trimestru"])
        cv = [_r(v, 3) for v in sf["contrib_VAB_pp"].values]
        cols = [COLORS[node] if v >= 0 else "#C62828" for v in cv]
        return {
            "data": [{
                "type": "bar", "x": xf, "y": cv, "marker": {"color": cols},
                "name": "pp", "text": [f"{v:+.2f}" for v in cv], "textposition": "outside",
            }],
            "layout": {
                "title": {
                    "text": (f"{lbl[node]} — Quarterly Contribution to Total GVA (pp)" if en
                             else f"{lbl[node]} — Contribuție Trimestrială la VAB Total (pp)"),
                    "font": {"size": 14, "color": "#0B1F33"},
                },
                "height": 410,
                "template": "plotly_white",
                "yaxis": {"title": "pp", "zeroline": True, "zerolinecolor": "#334155"},
                "xaxis": {"tickangle": -25},
                "margin": {"l": 55, "r": 22, "t": 54, "b": 64},
            },
        }

    # --- Tab 1: 6 sectors combined ---
    sh22 = ds[ds["trimestru"] >= "2022Q1"]
    xh22 = list(sh22["trimestru"])
    t_sec6 = []
    for s in TARGET_6:
        yh_s = [_r(v, 2) for v in sh22[f"YOY_{s}"].values]
        sf_s = fc_q[fc_q["sector"] == s].sort_values("orizont_Q")
        xf_s = list(sf_s["trimestru"])
        yf_s = [_r(v, 2) for v in sf_s["yoy_reconciliat_pct"].values]
        t_sec6.append({
            "type": "scatter", "mode": "lines", "name": lbl[s],
            "x": xh22 + xf_s, "y": yh_s + yf_s,
            "line": {"color": COLORS[s], "width": 2.2},
        })
    fig_sectors_6 = {
        "data": t_sec6,
        "layout": {
            "title": {
                "text": ("6 Target Sectors — Real YoY % (Actual 2022Q1–2026Q3 + MinT Forecast)" if en
                         else "Cele 6 Sectoare Țintă — YoY Real % (Realizat 2022Q1–2026Q3 + Prognoză MinT)"),
                "font": {"size": 14.5, "color": "#0B1F33"},
            },
            "height": 420,
            "template": "plotly_white",
            "hovermode": "x unified",
            "yaxis": {"title": "YoY (%)", "zeroline": True, "zerolinecolor": "#64748B"},
            "xaxis": {"tickangle": -30},
            "shapes": [
                {"type": "rect", "xref": "x", "yref": "paper", "x0": q_orig, "x1": q_fut_all[-1], "y0": 0, "y1": 1, "fillcolor": "rgba(30,91,136,0.06)", "line": {"width": 0}},
                {"type": "line", "xref": "x", "yref": "paper", "x0": q_orig, "x1": q_orig, "y0": 0, "y1": 1, "line": {"color": "#64748B", "width": 1.2, "dash": "dash"}},
            ],
            "margin": {"l": 56, "r": 22, "t": 54, "b": 86},
            "legend": {"orientation": "h", "y": -0.24, "x": 0.5, "xanchor": "center", "font": {"size": 11}},
        },
    }

    # --- Tab 1: Annual stacked contributions ---
    ann_years = sorted(int(y) for y in ann["an"].unique())
    x_ann = []
    for y in ann_years:
        cov = str(ann[ann["an"] == y]["acoperire"].iloc[0])
        if cov == "REALIZAT":
            tag = "(Actual)" if en else "(Realizat)"
        elif "NOWCAST" in cov:
            tag = "(3Q+Q4N)"
        elif "9L" in cov:
            tag = "(9M Fcst)" if en else "(9L Prog.)"
        else:
            tag = "(Forecast)" if en else "(Prognoză)"
        x_ann.append(f"{y} {tag}")

    def _ac(yr: int, sec: str) -> float:
        return _r(ann[(ann["an"] == yr) & (ann["sector"] == sec)]["contrib_VAB_pp"].iloc[0], 3)

    ann_comps = [
        (lbl["IND"], [_ac(y, "IND") for y in ann_years], COLORS["IND"]),
        (lbl["B6_ITC"], [_ac(y, "B6_ITC") for y in ann_years], COLORS["B6_ITC"]),
        (lbl["B5_LOG"], [_ac(y, "B5_LOG") for y in ann_years], COLORS["B5_LOG"]),
        (("Trade, HoReCa, Fin./B2B/Pub." if en else "Comerț, HoReCa, Fin./B2B/Pub."),
         [_r(_ac(y, "B7_SRV_COM_HORECA") + _ac(y, "B8_SRV_FIN_B2B_PUB"), 3) for y in ann_years], COLORS["SRV_TOT"]),
        (lbl["B4_CON"], [_ac(y, "B4_CON") for y in ann_years], COLORS["B4_CON"]),
        (lbl["B1_AGR"], [_ac(y, "B1_AGR") for y in ann_years], COLORS["B1_AGR"]),
    ]
    vab_ann_vals = [_r(ann[(ann["an"] == y) & (ann["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0], 2) for y in ann_years]
    t_ann = [{"type": "bar", "name": nm, "x": x_ann, "y": vals, "marker": {"color": col}} for nm, vals, col in ann_comps]
    t_ann.append({
        "type": "scatter", "mode": "lines+markers+text", "name": lbl["VAB_TOTAL"] + " (YoY %)",
        "x": x_ann, "y": vab_ann_vals,
        "line": {"color": "#0B1F33", "width": 3},
        "marker": {"size": 10, "symbol": "diamond", "color": "#FFFFFF", "line": {"color": "#0B1F33", "width": 2.4}},
        "text": [f"{v:+.2f}%" for v in vab_ann_vals],
        "textposition": ["top center" if v >= 0 else "bottom center" for v in vab_ann_vals],
        "textfont": {"size": 12, "color": "#0B1F33"},
    })
    fig_annual_contrib = {
        "data": t_ann,
        "layout": {
            "title": {
                "text": ("Annual Real GVA Growth & Sectoral Contributions (pp, 2025–2028)" if en
                         else "Creșterea Reală Anuală VAB Total și Contribuțiile Sectoriale (pp, 2025–2028)"),
                "font": {"size": 14.5, "color": "#0B1F33"},
            },
            "height": 420,
            "barmode": "relative",
            "template": "plotly_white",
            "hovermode": "x unified",
            "yaxis": {"title": "pp / YoY (%)", "zeroline": True, "zerolinecolor": "#334155"},
            "margin": {"l": 56, "r": 22, "t": 54, "b": 84},
            "legend": {"orientation": "h", "y": -0.22, "x": 0.5, "xanchor": "center", "font": {"size": 11}},
        },
    }

    # --- Tab 2: Conformal half-widths comparison ---
    t_cw = []
    for h_val, h_col, h_nm in [(1, "#2E7D32", "h = 1Q (3M)"), (4, "#1E5B88", "h = 4Q (12M)"), (8, "#C62828", "h = 8Q (24M)")]:
        sub_h = fc_q[fc_q["orizont_Q"] == h_val].set_index("sector")
        hws = [_r((sub_h.loc[n, "conformal90_high_pct"] - sub_h.loc[n, "conformal90_low_pct"]) / 2.0, 2) for n in ALL_NODES]
        t_cw.append({"type": "bar", "name": h_nm, "x": [lbl[n] for n in ALL_NODES], "y": hws, "marker": {"color": h_col}})
    fig_conformal_widths = {
        "data": t_cw,
        "layout": {
            "title": {
                "text": ("Split Conformal 90% Half-Widths (± pp YoY, Ex-COVID)" if en
                         else "Semilățimea Benzilor Split Conformal 90% (± pp YoY, Ex-COVID)"),
                "font": {"size": 14, "color": "#0B1F33"},
            },
            "height": 410,
            "barmode": "group",
            "template": "plotly_white",
            "xaxis": {"tickangle": -30},
            "yaxis": {"title": "± pp YoY"},
            "margin": {"l": 55, "r": 20, "t": 54, "b": 100},
            "legend": {"orientation": "h", "y": -0.30, "x": 0.5, "xanchor": "center"},
        },
    }

    # --- Tab 3: Quarterly 8-leaf MinT contributions + Leontief heatmaps ---
    t_qc = []
    for n in BOTTOM_NODES:
        sf = fc_q[fc_q["sector"] == n].sort_values("orizont_Q")
        t_qc.append({
            "type": "bar", "name": lbl[n], "x": list(sf["trimestru"]),
            "y": [_r(v, 3) for v in sf["contrib_VAB_pp"].values],
            "marker": {"color": COLORS[n]},
        })
    sf_tot = fc_q[fc_q["sector"] == "VAB_TOTAL"].sort_values("orizont_Q")
    t_qc.append({
        "type": "scatter", "mode": "lines+markers", "name": lbl["VAB_TOTAL"] + " (YoY %)",
        "x": list(sf_tot["trimestru"]), "y": [_r(v, 2) for v in sf_tot["yoy_reconciliat_pct"].values],
        "line": {"color": "#0B1F33", "width": 2.8}, "marker": {"size": 7, "color": "#C59B27", "line": {"color": "#0B1F33", "width": 1.5}},
    })
    fig_q_contrib_8 = {
        "data": t_qc,
        "layout": {
            "title": {
                "text": ("Exact Additive MinT-Shrink Contributions (8 Leaf Nodes, 2026Q4–2028Q3)" if en
                         else "Contribuții Trimestriale Exact Aditive MinT-Shrink (8 Noduri Frunze, 2026Q4–2028Q3)"),
                "font": {"size": 14.5, "color": "#0B1F33"},
            },
            "height": 430,
            "barmode": "relative",
            "template": "plotly_white",
            "hovermode": "x unified",
            "yaxis": {"title": "pp / YoY (%)", "zeroline": True, "zerolinecolor": "#334155"},
            "margin": {"l": 56, "r": 22, "t": 54, "b": 92},
            "legend": {"orientation": "h", "y": -0.25, "x": 0.5, "xanchor": "center", "font": {"size": 10.5}},
        },
    }

    def make_io_hm(mat: np.ndarray, title_ro: str, title_en: str, cscale: str) -> Dict:
        names = SHORT_LEAF[lang]
        z = [[_r(v, 3) for v in row] for row in mat]
        txt = [[f"{v:.2f}" for v in row] for row in mat]
        return {
            "data": [{
                "type": "heatmap", "z": z[::-1], "x": names, "y": names[::-1],
                "text": txt[::-1], "texttemplate": "%{text}",
                "colorscale": cscale, "hoverongaps": False,
                "colorbar": {"thickness": 14},
            }],
            "layout": {
                "title": {"text": (title_en if en else title_ro), "font": {"size": 13.5, "color": "#0B1F33"}},
                "height": 400,
                "template": "plotly_white",
                "xaxis": {"tickangle": -30},
                "margin": {"l": 95, "r": 20, "t": 54, "b": 85},
            },
        }

    # --- Tab 4: Historical series ---
    def make_hist(nodes_list: List[str], title_ro: str, title_en: str) -> Dict:
        tr = [{
            "type": "scatter", "mode": "lines", "name": lbl[n],
            "x": q_hist, "y": [_r(v, 2) for v in ds[f"YOY_{n}"].values],
            "line": {"color": COLORS[n], "width": 2.1 if n == "VAB_TOTAL" else 1.8},
        } for n in nodes_list]
        return {
            "data": tr,
            "layout": {
                "title": {"text": (title_en if en else title_ro), "font": {"size": 14.5, "color": "#0B1F33"}},
                "height": 430,
                "template": "plotly_white",
                "hovermode": "x unified",
                "yaxis": {"title": "YoY (%)", "zeroline": True, "zerolinecolor": "#64748B"},
                "xaxis": {"tickangle": -25, "nticks": 20},
                "shapes": [
                    {"type": "rect", "xref": "x", "yref": "paper", "x0": "2009Q1", "x1": "2010Q4", "y0": 0, "y1": 1, "fillcolor": "rgba(100,116,139,0.12)", "line": {"width": 0}},
                    {"type": "rect", "xref": "x", "yref": "paper", "x0": "2020Q2", "x1": "2021Q2", "y0": 0, "y1": 1, "fillcolor": "rgba(198,40,40,0.09)", "line": {"width": 0}},
                    {"type": "rect", "xref": "x", "yref": "paper", "x0": "2022Q1", "x1": "2023Q1", "y0": 0, "y1": 1, "fillcolor": "rgba(217,119,6,0.10)", "line": {"width": 0}},
                    {"type": "rect", "xref": "x", "yref": "paper", "x0": "2025Q1", "x1": "2025Q2", "y0": 0, "y1": 1, "fillcolor": "rgba(14,124,123,0.13)", "line": {"width": 0}},
                ],
                "margin": {"l": 56, "r": 22, "t": 54, "b": 84},
                "legend": {"orientation": "h", "y": -0.22, "x": 0.5, "xanchor": "center"},
            },
        }

    # --- Tab 5: OOS validation packs ---
    def make_oos_pack(met_df: pd.DataFrame, sample_lbl_ro: str, sample_lbl_en: str) -> Dict:
        piv_u = met_df.pivot(index="sector", columns="horizon_Q", values="TheilU_vs_AR4").loc[ALL_NODES, [1, 4, 8]]
        piv_p = met_df.pivot(index="sector", columns="horizon_Q", values="DM_p_HLN").loc[ALL_NODES, [1, 4, 8]]
        z_u = [[_r(v, 3) for v in row] for row in piv_u.values][::-1]
        t_u = []
        for i in range(piv_u.shape[0]):
            r_txt = []
            for j in range(3):
                u, p = float(piv_u.values[i, j]), float(piv_p.values[i, j])
                st = "**" if (u < 1.0 and p < 0.05) else ("*" if (u < 1.0 and p < 0.10) else "")
                r_txt.append(f"{u:.3f}{st}")
            t_u.append(r_txt)
        theil_hm = {
            "data": [{
                "type": "heatmap",
                "z": z_u, "text": t_u[::-1], "texttemplate": "%{text}",
                "x": ["h = 1Q (3M)", "h = 4Q (12M)", "h = 8Q (24M)"],
                "y": [lbl[n] for n in ALL_NODES][::-1],
                "zmin": 0.62, "zmid": 1.0, "zmax": 1.22,
                "colorscale": [[0, "#15803D"], [0.42, "#86EFAC"], [0.63, "#FEF9C3"], [1, "#B91C1C"]],
                "colorbar": {"title": "ENS / AR4", "thickness": 14},
            }],
            "layout": {
                "title": {
                    "text": (f"Theil-U (ENS vs. AR4, {sample_lbl_en}) | *p<0.10, **p<0.05" if en
                             else f"Theil-U (ENS vs. AR4, {sample_lbl_ro}) | *p<0.10, **p<0.05"),
                    "font": {"size": 13.5, "color": "#0B1F33"},
                },
                "height": 430,
                "template": "plotly_white",
                "margin": {"l": 148, "r": 20, "t": 54, "b": 56},
            },
        }
        models = [("AR4", "AR(4)", "#64748B"), ("BVAR", "BVAR(2)", "#1E5B88"), ("DFM", "DFM(3)", "#0E7C7B"),
                  ("ENetMIDAS", "ENet-MIDAS", "#D97706"), ("FA_GBDT", "FA-GBDT", "#C62828"), ("ENS", "ENS", "#0B1F33")]
        rmsfe_by_sec = {}
        for sec in ALL_NODES:
            sub = met_df[met_df["sector"] == sec].set_index("horizon_Q")
            tr_m = [{
                "type": "bar", "name": m_lbl,
                "x": ["h = 1Q (3M)", "h = 4Q (12M)", "h = 8Q (24M)"],
                "y": [_r(sub.loc[h, f"RMSFE_{m_code}"], 3) for h in (1, 4, 8)],
                "marker": {"color": m_col},
            } for m_code, m_lbl, m_col in models]
            rmsfe_by_sec[sec] = {
                "data": tr_m,
                "layout": {
                    "title": {
                        "text": (f"RMSFE by Model Family — {lbl[sec]} ({sample_lbl_en})" if en
                                 else f"RMSFE pe Familii de Modele — {lbl[sec]} ({sample_lbl_ro})"),
                        "font": {"size": 13.5, "color": "#0B1F33"},
                    },
                    "height": 430,
                    "barmode": "group",
                    "template": "plotly_white",
                    "yaxis": {"title": "RMSFE (pp YoY)"},
                    "margin": {"l": 55, "r": 20, "t": 54, "b": 78},
                    "legend": {"orientation": "h", "y": -0.22, "x": 0.5, "xanchor": "center", "font": {"size": 10.5}},
                },
            }
        # Diagnostic h=4Q gain vs AR(4)
        diag_secs = ["VAB_TOTAL", "IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR", "B7_SRV_COM_HORECA"]
        sub4 = met_df[met_df["horizon_Q"] == 4].set_index("sector").loc[diag_secs]
        y_names = [lbl[s] for s in diag_secs][::-1]
        g_best, g_ens, g_gbdt = [], [], []
        for s in diag_secs[::-1]:
            ar = float(sub4.loc[s, "RMSFE_AR4"])
            best = min(float(sub4.loc[s, f"RMSFE_{m}"]) for m in ("BVAR", "DFM", "ENetMIDAS", "FA_GBDT", "AR4"))
            g_best.append(_r(100.0 * (ar - best) / ar, 1))
            g_ens.append(_r(100.0 * (ar - float(sub4.loc[s, "RMSFE_ENS"])) / ar, 1))
            g_gbdt.append(_r(100.0 * (ar - float(sub4.loc[s, "RMSFE_FA_GBDT"])) / ar, 1))
        gain_h4 = {
            "data": [
                {"type": "bar", "orientation": "h", "name": "Best individual model" if en else "Cel mai bun model individual", "y": y_names, "x": g_best, "marker": {"color": "#0E7C7B"}},
                {"type": "bar", "orientation": "h", "name": "Ensemble (Inv-MSE)" if en else "Ansamblu ENS (Inv-MSE)", "y": y_names, "x": g_ens, "marker": {"color": "#0B1F33"}},
                {"type": "bar", "orientation": "h", "name": "FA-GBDT (isolated)" if en else "FA-GBDT (izolat)", "y": y_names, "x": g_gbdt, "marker": {"color": "#C62828"}},
            ],
            "layout": {
                "title": {
                    "text": (f"Diagnostic h = 4Q (12M): Relative Gain vs. AR(4) (%, {sample_lbl_en})" if en
                             else f"Diagnostic h = 4Q (12L): Câștig Relativ vs. AR(4) (%, {sample_lbl_ro})"),
                    "font": {"size": 14, "color": "#0B1F33"},
                },
                "height": 420,
                "barmode": "group",
                "template": "plotly_white",
                "xaxis": {"title": ("% vs AR(4) — positive = better" if en else "% față de AR(4) — pozitiv = mai bun"), "zeroline": True, "zerolinecolor": "#334155"},
                "margin": {"l": 152, "r": 24, "t": 54, "b": 80},
                "legend": {"orientation": "h", "y": -0.22, "x": 0.5, "xanchor": "center"},
            },
        }
        return {"theil_hm": theil_hm, "rmsfe_by_sec": rmsfe_by_sec, "gain_h4": gain_h4}

    return {
        "static": {
            "fig_vab_fan": make_fan("VAB_TOTAL", "2018Q1", 420),
            "fig_sectors_6": fig_sectors_6,
            "fig_annual_contrib": fig_annual_contrib,
            "fig_conformal_widths": fig_conformal_widths,
            "fig_q_contrib_8": fig_q_contrib_8,
            "fig_leontief_L": make_io_hm(L, "Inversa Leontief L = (I − A)⁻¹ (multiplicator total input–output)", "Leontief Inverse L = (I − A)⁻¹ (Total IO Multiplier)", "YlGnBu"),
            "fig_leontief_A": make_io_hm(A, "Matricea Coeficienților Tehnici A (naio_10_cp1700)", "Technical Coefficients Matrix A (naio_10_cp1700)", "Blues"),
        },
        "fan_by_node": {n: make_fan(n, "2018Q1", 410) for n in ALL_NODES},
        "contrib_by_node": {n: make_contrib(n) for n in ALL_NODES},
        "hist": {
            "vab": make_hist(["VAB_TOTAL", "IND", "SRV_TOT"], "Istoric 2008Q1–2026Q3: VAB Total, Industrie & Servicii", "History 2008Q1–2026Q3: Total GVA, Industry & Services"),
            "sectors6": make_hist(TARGET_6, "Istoric 2008Q1–2026Q3: Cele 6 Sectoare Țintă (YoY %)", "History 2008Q1–2026Q3: 6 Target Sectors (YoY %)"),
            "subsectors": make_hist(["B2_IND_C", "B3_IND_BDE", "B7_SRV_COM_HORECA", "B8_SRV_FIN_B2B_PUB"], "Istoric 2008Q1–2026Q3: Sub-sectoare Denton–RAS & Servicii", "History 2008Q1–2026Q3: Denton–RAS & Service Subsectors"),
        },
        "oos": {
            "ex_covid": make_oos_pack(met_ec, "ex-COVID", "ex-COVID"),
            "full_oos": make_oos_pack(met_fo, "Full OOS", "Full OOS"),
        },
    }


def _build_sim_data(fc_q: pd.DataFrame, L: np.ndarray) -> Dict:
    sf_vab = fc_q[fc_q["sector"] == "VAB_TOTAL"].sort_values("orizont_Q")
    periods = list(sf_tot_p := sf_vab["trimestru"])
    w_bot = []
    for per in periods:
        sub = fc_q[fc_q["trimestru"] == per].set_index("sector")
        row = [float(sub.loc[n, "pondere_CP_lag4_pct"]) / 100.0 for n in BOTTOM_NODES]
        s_row = sum(row)
        w_bot.append([_r(v / s_row, 5) for v in row])
    L_off = L.copy()
    np.fill_diagonal(L_off, 0.0)
    return {
        "periods": periods,
        "bottom_nodes": BOTTOM_NODES,
        "baseline_yoy": [_r(v, 3) for v in sf_vab["yoy_reconciliat_pct"].values],
        "baseline_lo90": [_r(v, 3) for v in sf_vab["conformal90_low_pct"].values],
        "baseline_hi90": [_r(v, 3) for v in sf_vab["conformal90_high_pct"].values],
        "w_bot": w_bot,
        "L_off": [[_r(v, 4) for v in r] for r in L_off],
        "persist_direct": [1.0, 0.85, 0.65, 0.45, 0.28, 0.16, 0.08, 0.04],
        "persist_indirect": [0.35, 0.72, 0.68, 0.52, 0.36, 0.22, 0.12, 0.06],
    }


CSS_CONTENT = r""":root {
  --navy: #0B1F33;
  --navy-mid: #143554;
  --blue: #1E5B88;
  --teal: #0E7C7B;
  --green: #2E7D32;
  --red: #C62828;
  --gold: #C59B27;
  --bg: #F4F7FA;
  --card: #FFFFFF;
  --border: #DCE3EC;
  --text: #1E293B;
  --muted: #64748B;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; padding: 0; background: var(--bg); color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
  line-height: 1.5;
}
body.lang-ro .en { display: none !important; }
body.lang-en .ro { display: none !important; }

nav.topbar {
  position: sticky; top: 0; z-index: 100;
  background: rgba(11, 31, 51, 0.97); backdrop-filter: blur(8px);
  border-bottom: 2px solid var(--gold); padding: 0 24px;
}
.topbar-inner {
  max-width: 1380px; margin: 0 auto;
  display: flex; align-items: center; justify-content: space-between; gap: 14px; min-height: 58px; flex-wrap: wrap;
}
.brand {
  color: #FFFFFF; font-weight: 800; font-size: 16px; text-decoration: none; letter-spacing: -0.2px;
  display: flex; align-items: center; gap: 8px;
}
.brand span.tag {
  background: var(--gold); color: var(--navy); font-size: 11px; padding: 2px 7px; border-radius: 4px; font-weight: 800;
}
.nav-links { display: flex; gap: 16px; flex-wrap: wrap; align-items: center; }
.nav-links a { color: #CBD5E1; text-decoration: none; font-size: 13px; font-weight: 600; transition: color 0.15s; }
.nav-links a:hover { color: #FFFFFF; }
.nav-links a.gh-btn {
  background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.28);
  color: #FFFFFF; padding: 6px 12px; border-radius: 6px;
}
.lang-switch {
  display: inline-flex; background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.26);
  border-radius: 999px; padding: 2px; gap: 2px;
}
.lang-btn {
  background: transparent; color: #CBD5E1; border: none; border-radius: 999px;
  padding: 4px 10px; font-size: 11.5px; font-weight: 800; cursor: pointer; transition: all 0.15s;
}
.lang-btn.active { background: var(--gold); color: var(--navy); }

.hero {
  background: linear-gradient(145deg, #09192B 0%, #0F2942 55%, #184A73 100%);
  color: #FFFFFF; padding: 46px 24px 42px; border-bottom: 1px solid #1E3A5F;
}
.hero-inner { max-width: 1380px; margin: 0 auto; }
.hero-badges { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.hbadge {
  background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.24);
  color: #F8FAFC; padding: 4px 11px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
}
.hbadge.ok { background: rgba(46,125,50,0.30); border-color: #66BB6A; }
.hbadge.gold { border-color: var(--gold); color: #FDE68A; }
.hero h1 { margin: 0 0 12px; font-size: clamp(26px, 3.2vw, 38px); line-height: 1.18; font-weight: 800; }
.hero p.lead { margin: 0 0 22px; max-width: 960px; font-size: 15.5px; color: #CBD5E1; }
.cta-row { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 28px; }
.cta {
  display: inline-block; padding: 11px 18px; border-radius: 8px; font-size: 13.5px; font-weight: 700;
  text-decoration: none; transition: transform 0.12s ease, opacity 0.12s ease; cursor: pointer; border: none;
}
.cta:hover { transform: translateY(-1px); opacity: 0.94; }
.cta.primary { background: var(--gold); color: var(--navy); }
.cta.secondary { background: #1E5B88; color: #FFFFFF; border: 1px solid rgba(255,255,255,0.22); }
.cta.outline { background: rgba(255,255,255,0.08); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.28); }
.kpi-hero-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; }
.kpi-hero-card {
  background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.16);
  border-top: 3px solid var(--gold); border-radius: 10px; padding: 14px 16px;
}
.kpi-hero-card.sky { border-top-color: #38BDF8; }
.kpi-hero-card.red { border-top-color: #EF4444; }
.kpi-hero-card.green { border-top-color: #66BB6A; }
.kpi-hero-card .lbl { font-size: 11.2px; text-transform: uppercase; letter-spacing: 0.4px; color: #CBD5E1; font-weight: 600; }
.kpi-hero-card .val { font-size: 20.5px; font-weight: 800; color: #FFFFFF; margin: 4px 0; }
.kpi-hero-card .sub { font-size: 12px; color: #E2E8F0; }

.container { max-width: 1380px; margin: 0 auto; padding: 34px 24px; }
section.sec { padding-top: 10px; margin-bottom: 34px; }
.sec-title { font-size: 22px; color: var(--navy); margin: 0 0 6px; font-weight: 800; }
.sec-sub { font-size: 14px; color: var(--muted); margin: 0 0 18px; }
.panel {
  background: var(--card); border: 1px solid var(--border); border-radius: 12px;
  padding: 18px 20px; margin-bottom: 18px; box-shadow: 0 1px 4px rgba(11,31,51,0.05);
}
.panel h3 { margin: 0 0 10px; font-size: 16px; color: var(--navy); }
.tab-bar { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 16px; border-bottom: 2px solid var(--border); padding-bottom: 8px; }
.tab-btn {
  background: #FFFFFF; border: 1px solid var(--border); border-radius: 8px;
  padding: 9px 15px; font-size: 13px; font-weight: 700; color: var(--muted); cursor: pointer; transition: all 0.15s;
}
.tab-btn:hover { color: var(--navy); border-color: var(--blue); }
.tab-btn.active { background: var(--navy); color: #FFFFFF; border-color: var(--navy); }
.tab-pane { display: none; }
.tab-pane.active { display: block; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(490px, 1fr)); gap: 16px; }
@media (max-width: 640px) { .grid-2 { grid-template-columns: 1fr; } }
.controls {
  display: flex; flex-wrap: wrap; align-items: center; gap: 14px;
  background: #F8FAFC; border: 1px solid var(--border); border-radius: 8px; padding: 11px 14px; margin-bottom: 14px;
}
.controls label { font-size: 13px; font-weight: 700; color: var(--navy); }
select { padding: 7px 11px; border-radius: 6px; border: 1px solid #CBD5E1; font-size: 13px; background: #FFF; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 12.1px; }
th, td { padding: 7px 9px; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }
th { background: #F1F5F9; color: var(--navy); font-weight: 700; }
th:first-child, td:first-child { text-align: left; }
tr:hover td { background: #F8FAFC; }
tr.row-hl td { background: #EFF6FF; font-weight: 700; color: var(--navy); }
.delta-up { color: #B91C1C; font-weight: 600; }
.delta-dn { color: #166534; font-weight: 600; }
.pill-pass {
  display: inline-block; background: #DCFCE7; color: #166534; border: 1px solid #86EFAC;
  border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700;
}
.pill-info {
  display: inline-block; background: #E0F2FE; color: #075985; border: 1px solid #7DD3FC;
  border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700;
}
.sim-grid { display: grid; grid-template-columns: 365px 1fr; gap: 18px; align-items: start; }
@media (max-width: 960px) { .sim-grid { grid-template-columns: 1fr; } }
.slider-group { margin-bottom: 12px; }
.slider-head { display: flex; justify-content: space-between; font-size: 12.5px; font-weight: 700; margin-bottom: 3px; color: var(--navy); }
input[type="range"] { width: 100%; accent-color: var(--blue); }
.sim-divider { border: none; border-top: 1px solid var(--border); margin: 12px 0; }
.sim-summary { font-size: 13px; line-height: 1.65; }
.btn {
  background: var(--navy); color: #FFF; border: none; border-radius: 6px;
  padding: 7px 11px; font-size: 12px; font-weight: 600; cursor: pointer; margin: 4px 5px 4px 0;
}
.btn.green { background: var(--green); }
.btn.red { background: var(--red); }
.btn.blue { background: var(--blue); }
.arch-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; margin-bottom: 18px; }
.arch-card {
  background: #FFFFFF; border: 1px solid var(--border); border-left: 4px solid var(--blue);
  border-radius: 10px; padding: 15px 17px;
}
.arch-card.gold { border-left-color: var(--gold); }
.arch-card.green { border-left-color: var(--green); }
.arch-card h4 { margin: 0 0 8px; color: var(--navy); font-size: 15px; }
.arch-card ul { margin: 0; padding-left: 18px; font-size: 13px; color: #334155; }
.arch-card li { margin-bottom: 5px; }
.eq-card {
  background: #F8FAFC; border: 1px solid var(--border); border-radius: 8px;
  padding: 12px 14px; font-family: "SFMono-Regular", Menlo, Consolas, monospace;
  font-size: 12px; color: var(--navy); line-height: 1.7; overflow-x: auto;
}
.dl-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }
.dl-card {
  background: #FFFFFF; border: 1px solid var(--border); border-top: 4px solid var(--blue);
  border-radius: 10px; padding: 16px; display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
}
.dl-card.navy { border-top-color: #0F2942; }
.dl-card.gold { border-top-color: #C59B27; }
.dl-card.green { border-top-color: #2E7D32; }
.dl-card h4 { margin: 0; font-size: 14.5px; color: var(--navy); }
.dl-card p { margin: 0; font-size: 12.5px; color: var(--muted); }
.dl-link {
  display: inline-block; text-align: center; background: var(--navy); color: #FFFFFF;
  text-decoration: none; padding: 8px 12px; border-radius: 6px; font-size: 12.5px; font-weight: 700;
}
.dl-link:hover { background: var(--blue); }
.dl-sublinks { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 6px; font-size: 12px; }
.dl-sublinks a { color: var(--blue); font-weight: 600; text-decoration: none; }
.dl-sublinks a:hover { text-decoration: underline; }
.bib-header { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; flex-wrap: wrap; }
.bib-header h3 { margin: 0; }
.bib-box {
  background: #0F2942; color: #E2E8F0; padding: 14px 16px; border-radius: 8px;
  font-family: "SFMono-Regular", Menlo, Consolas, monospace; font-size: 12px; overflow-x: auto; margin: 0;
}
.copy-status { font-size: 12px; color: var(--green); font-weight: 600; display: inline-block; margin-top: 6px; }
.panel-spaced { margin-top: 18px; }
.preview-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 16px; margin-top: 14px; }
.preview-img { width: 100%; height: auto; border-radius: 8px; border: 1px solid var(--border); display: block; }
footer {
  background: var(--navy); color: #CBD5E1; padding: 24px; text-align: center; font-size: 12.5px;
  border-top: 3px solid var(--gold);
}
footer a { color: #FDE68A; text-decoration: none; }
.note-muted { font-size: 12px; color: var(--muted); margin-top: 8px; }
"""


APP_JS_CONTENT = r"""(function () {
  "use strict";

  const NODE_LABELS = {
    ro: {
      VAB_TOTAL: "VAB Total", IND: "Industrie (B–E)", B2_IND_C: "Ind. prelucrătoare (C)",
      B3_IND_BDE: "Energie & Extracție (B,D,E)", SRV_TOT: "Servicii (G–U)",
      B6_ITC: "IT&C (J62–J63)", B5_LOG: "Logistică (H)",
      B7_SRV_COM_HORECA: "Comerț & HoReCa (G,I)", B8_SRV_FIN_B2B_PUB: "Fin., B2B & Public (K–U)",
      B4_CON: "Construcții (F)", B1_AGR: "Agricultură (A)"
    },
    en: {
      VAB_TOTAL: "Total GVA", IND: "Industry (B–E)", B2_IND_C: "Manufacturing (C)",
      B3_IND_BDE: "Energy & Mining (B,D,E)", SRV_TOT: "Services (G–U)",
      B6_ITC: "IT&C (J62–J63)", B5_LOG: "Logistics (H)",
      B7_SRV_COM_HORECA: "Trade & HoReCa (G,I)", B8_SRV_FIN_B2B_PUB: "Fin., B2B & Public (K–U)",
      B4_CON: "Construction (F)", B1_AGR: "Agriculture (A)"
    }
  };
  const HIST_LABELS = {
    ro: { vab: "VAB Total, Industrie & Servicii", sectors6: "Cele 6 Sectoare Țintă", subsectors: "Sub-sectoare (Denton–RAS & Servicii)" },
    en: { vab: "Total GVA, Industry & Services", sectors6: "6 Target Sectors", subsectors: "Subsectors (Denton–RAS & Services)" }
  };

  let currentLang = "ro";

  function byId(id) { return document.getElementById(id); }

  function renderPlot(divId, figObj) {
    if (!figObj || typeof Plotly === "undefined") return;
    const el = byId(divId);
    if (!el) return;
    Plotly.react(el, figObj.data, figObj.layout, { responsive: true, displaylogo: false });
  }

  function syncSelects(lang) {
    ["fanNodeSelect", "oosSectorSelect"].forEach(function (sid) {
      const sel = byId(sid);
      if (!sel) return;
      Array.from(sel.options).forEach(function (opt) {
        if (NODE_LABELS[lang][opt.value]) opt.textContent = NODE_LABELS[lang][opt.value];
      });
    });
    const hSel = byId("histGroupSelect");
    if (hSel) {
      Array.from(hSel.options).forEach(function (opt) {
        if (HIST_LABELS[lang][opt.value]) opt.textContent = HIST_LABELS[lang][opt.value];
      });
    }
    const oosSamp = byId("oosSampleSelect");
    if (oosSamp) {
      Array.from(oosSamp.options).forEach(function (opt) {
        if (opt.value === "ex_covid") opt.textContent = lang === "en" ? "Ex-COVID (excl. 2020Q2–2021Q2)" : "Ex-COVID (excl. 2020Q2–2021Q2)";
        if (opt.value === "full_oos") opt.textContent = lang === "en" ? "Full OOS (incl. COVID-19)" : "Full OOS (incl. COVID-19)";
      });
    }
  }

  function syncBibtex(lang) {
    const bib = byId("bibText");
    if (!bib) return;
    const title = lang === "en"
      ? "  title       = {Hybrid Econometric--ML Sectoral Forecasting Model for Romania (12--24 Months)},"
      : "  title       = {Prognoza Sectorială pe Termen Scurt (12--24 Luni) în Economia României},";
    bib.textContent = [
      "@techreport{codirlasu2026rosect,",
      "  author      = {Codirlașu, Adrian},",
      title,
      "  year        = {2026},",
      "  url         = {https://adicodirlasu.github.io/ro-sectoral-model/},",
      "  note        = {MinT-Shrink, Leontief IO & Split Conformal Pipeline}",
      "}"
    ].join("\n");
  }

  function getActiveTabId() {
    const btn = document.querySelector("#dashTabs button.active");
    return btn ? btn.getAttribute("data-tab") : "t-main";
  }

  function renderActiveTab(tabId) {
    const pane = byId(tabId);
    if (!pane || typeof CHARTS_BY_LANG === "undefined") return;
    const pack = CHARTS_BY_LANG[currentLang] || CHARTS_BY_LANG.ro;
    if (tabId === "t-main") {
      renderPlot("fig_vab_fan", pack.static.fig_vab_fan);
      renderPlot("fig_sectors_6", pack.static.fig_sectors_6);
      renderPlot("fig_annual_contrib", pack.static.fig_annual_contrib);
    } else if (tabId === "t-fan") {
      const node = byId("fanNodeSelect").value;
      renderPlot("fig_node_fan", pack.fan_by_node[node]);
      renderPlot("fig_node_contrib", pack.contrib_by_node[node]);
      renderPlot("fig_conformal_widths", pack.static.fig_conformal_widths);
    } else if (tabId === "t-io") {
      renderPlot("fig_q_contrib_8", pack.static.fig_q_contrib_8);
      renderPlot("fig_leontief_L", pack.static.fig_leontief_L);
      renderPlot("fig_leontief_A", pack.static.fig_leontief_A);
    } else if (tabId === "t-hist") {
      const grp = byId("histGroupSelect").value;
      renderPlot("fig_hist_main", pack.hist[grp]);
    } else if (tabId === "t-val") {
      const samp = byId("oosSampleSelect").value;
      const sec = byId("oosSectorSelect").value;
      renderPlot("fig_oos_theil", pack.oos[samp].theil_hm);
      renderPlot("fig_oos_rmsfe", pack.oos[samp].rmsfe_by_sec[sec]);
      renderPlot("fig_oos_gain4", pack.oos[samp].gain_h4);
    }
    if (typeof Plotly !== "undefined") {
      pane.querySelectorAll(".js-plotly-plot").forEach(function (el) {
        Plotly.Plots.resize(el);
      });
    }
  }

  function updateSimulator() {
    if (typeof SIM_DATA === "undefined" || typeof Plotly === "undefined") return;
    const en = currentLang === "en";
    const sB2 = parseFloat(byId("slIndC").value);
    const sB3 = parseFloat(byId("slEng").value);
    const sB4 = parseFloat(byId("slCon").value);
    const sSrv = parseFloat(byId("slSrvIt").value);
    const sB1 = parseFloat(byId("slAgr").value);

    byId("valIndC").textContent = (sB2 >= 0 ? "+" : "") + sB2.toFixed(1) + " pp";
    byId("valEng").textContent = (sB3 >= 0 ? "+" : "") + sB3.toFixed(1) + " pp";
    byId("valCon").textContent = (sB4 >= 0 ? "+" : "") + sB4.toFixed(1) + " pp";
    byId("valSrvIt").textContent = (sSrv >= 0 ? "+" : "") + sSrv.toFixed(1) + " pp";
    byId("valAgr").textContent = (sB1 >= 0 ? "+" : "") + sB1.toFixed(1) + " pp";

    // Shock vector aligned to BOTTOM_NODES: [B1, B2, B3, B4, B5, B6, B7, B8]
    const shockVec = [sB1, sB2, sB3, sB4, sSrv * 0.45, sSrv * 1.15, sSrv * 0.70, sSrv * 0.40];
    const indSpill = [0, 0, 0, 0, 0, 0, 0, 0];
    for (let i = 0; i < 8; i++) {
      let acc = 0;
      for (let j = 0; j < 8; j++) acc += SIM_DATA.L_off[i][j] * shockVec[j];
      indSpill[i] = acc;
    }

    const periods = SIM_DATA.periods;
    const base = SIM_DATA.baseline_yoy;
    const lo90 = SIM_DATA.baseline_lo90;
    const hi90 = SIM_DATA.baseline_hi90;
    const dDir = [], dInd = [], simY = [];
    let sumDir = 0, sumInd = 0;
    for (let t = 0; t < periods.length; t++) {
      let wd = 0, wi = 0;
      for (let i = 0; i < 8; i++) {
        wd += SIM_DATA.w_bot[t][i] * shockVec[i] * SIM_DATA.persist_direct[t];
        wi += SIM_DATA.w_bot[t][i] * indSpill[i] * SIM_DATA.persist_indirect[t];
      }
      dDir.push(Number(wd.toFixed(3)));
      dInd.push(Number(wi.toFixed(3)));
      simY.push(Number((base[t] + wd + wi).toFixed(3)));
      sumDir += wd;
      sumInd += wi;
    }
    const avg27Base = (base[1] + base[2] + base[3] + base[4]) / 4.0;
    const avg27Sim = (simY[1] + simY[2] + simY[3] + simY[4]) / 4.0;
    const avg28Sim = (simY[5] + simY[6] + simY[7]) / 3.0;
    const delta27 = avg27Sim - avg27Base;
    const mult = Math.abs(sumDir) > 0.05 ? ((sumDir + sumInd) / sumDir) : 1.0;

    byId("simQ4").textContent = simY[0].toFixed(2) + "% (" + periods[0] + ")";
    byId("sim2027").textContent = (avg27Sim >= 0 ? "+" : "") + avg27Sim.toFixed(2) + "%";
    byId("sim2028").textContent = (avg28Sim >= 0 ? "+" : "") + avg28Sim.toFixed(2) + "%";
    byId("simDelta27").textContent = (delta27 >= 0 ? "+" : "") + delta27.toFixed(2) + " pp";
    byId("simMult").textContent = mult.toFixed(2) + "x";

    const traces = [
      { type: "scatter", mode: "lines", x: periods, y: lo90, line: { width: 0 }, showlegend: false, hoverinfo: "skip", xaxis: "x", yaxis: "y" },
      { type: "scatter", mode: "lines", name: en ? "Baseline Conformal 90%" : "Banda Conformal 90% Baseline", x: periods, y: hi90, fill: "tonexty", fillcolor: "rgba(30,91,136,0.14)", line: { width: 0 }, xaxis: "x", yaxis: "y" },
      { type: "scatter", mode: "lines", name: en ? "Baseline Total GVA" : "VAB Total Baseline", x: periods, y: base, line: { color: "#64748B", width: 2, dash: "dot" }, xaxis: "x", yaxis: "y" },
      { type: "scatter", mode: "lines+markers", name: en ? "Simulated Total GVA" : "VAB Total Simulat", x: periods, y: simY, line: { color: delta27 > 0.05 ? "#2E7D32" : (delta27 < -0.05 ? "#C62828" : "#1E5B88"), width: 3 }, marker: { size: 5.5 }, xaxis: "x", yaxis: "y" },
      { type: "bar", name: en ? "Direct sectoral impact" : "Impact sectorial direct", x: periods, y: dDir, marker: { color: "#1E5B88" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: en ? "Leontief IO spillover" : "Spillover indirect Leontief", x: periods, y: dInd, marker: { color: "#C59B27" }, xaxis: "x2", yaxis: "y2" }
    ];
    const layout = {
      title: {
        text: en
          ? "Simulated Total GVA (YoY %) — Direct Shock vs. Leontief IO Spillover"
          : "VAB Total Simulat (YoY %) — Șoc Direct vs. Propagare Indirectă Leontief",
        font: { size: 14, color: "#0B1F33" }
      },
      height: 500,
      template: "plotly_white",
      barmode: "relative",
      hovermode: "x unified",
      xaxis: { domain: [0, 1], anchor: "y", showticklabels: false },
      yaxis: { domain: [0.40, 1.0], anchor: "x", title: "YoY (%)", zeroline: true, zerolinecolor: "#64748B" },
      xaxis2: { domain: [0, 1], anchor: "y2", tickangle: -20 },
      yaxis2: { domain: [0.0, 0.31], anchor: "x2", title: en ? "Delta (pp)" : "Δ (pp)", zeroline: true, zerolinecolor: "#334155" },
      margin: { l: 55, r: 22, t: 52, b: 82 },
      legend: { orientation: "h", y: -0.22, x: 0.5, xanchor: "center", font: { size: 11 } }
    };
    Plotly.react(byId("fig_sim_main"), traces, layout, { responsive: true, displaylogo: false });
  }

  function setLanguage(lang) {
    currentLang = lang === "en" ? "en" : "ro";
    document.body.classList.remove("lang-ro", "lang-en");
    document.body.classList.add("lang-" + currentLang);
    document.documentElement.lang = currentLang;
    document.title = currentLang === "en"
      ? "RO-SECT / SEC 2010 — Romania Sectoral Forecasting Model (12–24M)"
      : "RO-SECT / SEC 2010 — Model de Prognoză Sectorială a României (12–24 Luni)";
    byId("btnLangRo").classList.toggle("active", currentLang === "ro");
    byId("btnLangEn").classList.toggle("active", currentLang === "en");
    try { localStorage.setItem("ro_sect_lang", currentLang); } catch (_e) {}
    syncSelects(currentLang);
    syncBibtex(currentLang);
    renderActiveTab(getActiveTabId());
    updateSimulator();
  }

  function bindPresets() {
    const presets = {
      btnBase: [0, 0, 0, 0, 0],
      btnRec: [-8, -6, -4, -2, 0],
      btnBoom: [2, 0, 8, 5, 0],
      btnDrought: [-1, -2, 0, -0.5, -20]
    };
    Object.keys(presets).forEach(function (bid) {
      const btn = byId(bid);
      if (!btn) return;
      btn.addEventListener("click", function () {
        const vals = presets[bid];
        byId("slIndC").value = vals[0];
        byId("slEng").value = vals[1];
        byId("slCon").value = vals[2];
        byId("slSrvIt").value = vals[3];
        byId("slAgr").value = vals[4];
        updateSimulator();
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    byId("btnLangRo").addEventListener("click", function () { setLanguage("ro"); });
    byId("btnLangEn").addEventListener("click", function () { setLanguage("en"); });

    document.querySelectorAll("#dashTabs button.tab-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#dashTabs button.tab-btn").forEach(function (b) { b.classList.remove("active"); });
        document.querySelectorAll(".tab-pane").forEach(function (p) { p.classList.remove("active"); });
        btn.classList.add("active");
        const tid = btn.getAttribute("data-tab");
        byId(tid).classList.add("active");
        renderActiveTab(tid);
      });
    });

    ["fanNodeSelect", "histGroupSelect", "oosSampleSelect", "oosSectorSelect"].forEach(function (id) {
      const el = byId(id);
      if (el) el.addEventListener("change", function () { renderActiveTab(getActiveTabId()); });
    });
    ["slIndC", "slEng", "slCon", "slSrvIt", "slAgr"].forEach(function (id) {
      const el = byId(id);
      if (el) el.addEventListener("input", updateSimulator);
    });
    bindPresets();

    const copyBtn = byId("btnCopyBib");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        const txt = byId("bibText").textContent;
        const st = byId("copyStatus");
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(txt).then(function () {
            st.textContent = currentLang === "en" ? "Copied to clipboard!" : "Copiat în clipboard!";
            setTimeout(function () { st.textContent = ""; }, 2400);
          });
        }
      });
    }

    let saved = "ro";
    try { saved = localStorage.getItem("ro_sect_lang") || "ro"; } catch (_e) {}
    setLanguage(saved);
  });
})();
"""


def _build_html(
    run_date: str,
    q_last: str,
    q_fut_first: str,
    q_fut_last: str,
    ds: pd.DataFrame,
    clv_df: pd.DataFrame,
    cov_df: pd.DataFrame,
    met_ec: pd.DataFrame,
    met_fo: pd.DataFrame,
    fc_q: pd.DataFrame,
    ann: pd.DataFrame,
    schema: Dict,
    dl_names: Dict[str, str],
) -> str:
    vab_h1 = met_ec[(met_ec["sector"] == "VAB_TOTAL") & (met_ec["horizon_Q"] == 1)].iloc[0]
    vab_h4 = met_ec[(met_ec["sector"] == "VAB_TOTAL") & (met_ec["horizon_Q"] == 4)].iloc[0]
    vab_h8 = met_ec[(met_ec["sector"] == "VAB_TOTAL") & (met_ec["horizon_Q"] == 8)].iloc[0]
    ann_years = sorted(int(y) for y in ann["an"].unique())
    v25 = float(ann[(ann["an"] == ann_years[0]) & (ann["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0])
    v26 = float(ann[(ann["an"] == ann_years[1]) & (ann["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0])
    v27 = float(ann[(ann["an"] == ann_years[2]) & (ann["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0])
    v28 = float(ann[(ann["an"] == ann_years[-1]) & (ann["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0])
    q_now = fc_q[(fc_q["sector"] == "VAB_TOTAL") & (fc_q["orizont_Q"] == 1)].iloc[0]
    q_last_vab = float(ds["YOY_VAB_TOTAL"].iloc[-1])
    mae_max = float(clv_df["mae_diff_pp"].max())
    n_pred = len(cov_df)
    n_q4 = int((cov_df["disponibil_in_2026Q4"] > 0).sum()) if "disponibil_in_2026Q4" in cov_df.columns else n_pred

    # Build quarterly forecast table rows
    q_rows_html = []
    for fq in sorted(fc_q["trimestru"].unique()):
        sub = fc_q[fc_q["trimestru"] == fq].set_index("sector")
        tip_ro = "Nowcast" if str(sub.loc["VAB_TOTAL", "tip"]).startswith("NOWCAST") else "Prog."
        tip_en = "Nowcast" if tip_ro == "Nowcast" else "Fcst."
        cls = ' class="row-hl"' if tip_ro == "Nowcast" else ""
        cells = [f"<td><code>{html.escape(fq)}</code></td>", f'<td><span class="ro">{tip_ro}</span><span class="en">{tip_en}</span></td>']
        for n in ["VAB_TOTAL", "IND", "B2_IND_C", "B3_IND_BDE", "SRV_TOT", "B6_ITC", "B5_LOG", "B7_SRV_COM_HORECA", "B8_SRV_FIN_B2B_PUB", "B4_CON", "B1_AGR"]:
            val = float(sub.loc[n, "yoy_reconciliat_pct"])
            bold = f"<b>{_fmt(val, 2, True)}%</b>" if n == "VAB_TOTAL" else f"{_fmt(val, 2, True)}%"
            cells.append(f"<td>{bold}</td>")
        q_rows_html.append(f"<tr{cls}>{''.join(cells)}</tr>")

    # Build annual table rows
    ann_rows_html = []
    for n in ALL_NODES:
        cls = ' class="row-hl"' if n == "VAB_TOTAL" else ""
        cells = [f'<td><b><span class="ro">{LABELS["ro"][n]}</span><span class="en">{LABELS["en"][n]}</span></b></td>']
        for y in ann_years:
            sr = ann[(ann["an"] == y) & (ann["sector"] == n)].iloc[0]
            cells.append(f"<td><b>{_fmt(float(sr['yoy_anual_pct']), 2, True)}%</b> ({_fmt(float(sr['contrib_VAB_pp']), 2, True)} pp)</td>")
        ann_rows_html.append(f"<tr{cls}>{''.join(cells)}</tr>")

    # Build CLV20 validation rows
    clv_rows_html = []
    for _, r in clv_df.iterrows():
        clv_rows_html.append(
            f"<tr><td><b><code>{html.escape(str(r['nod_ierarhie']))}</code></b></td>"
            f"<td><code>{html.escape(str(r['cod_eurostat_namq_10_a10']))}</code></td>"
            f"<td>{int(r['trimestre_comparate'])}</td>"
            f"<td>{float(r['mae_diff_pp']):.5f} pp</td>"
            f"<td>{float(r['max_diff_pp']):.5f} pp</td>"
            f"<td>{_fmt(float(r['yoy_2026Q3_calculat']), 3, True)}%</td>"
            f"<td>{_fmt(float(r['yoy_2026Q3_eurostat']), 3, True)}%</td></tr>"
        )

    # Build OOS ex-COVID rows (h=1,4,8 for key nodes)
    oos_rows_html = []
    for h in (1, 4, 8):
        for n in ["VAB_TOTAL", "IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR", "B8_SRV_FIN_B2B_PUB"]:
            r = met_ec[(met_ec["horizon_Q"] == h) & (met_ec["sector"] == n)].iloc[0]
            u = float(r["TheilU_vs_AR4"])
            u_cls = "delta-dn" if u < 1.0 else "delta-up"
            p = float(r["DM_p_HLN"])
            badge = '<span class="pill-pass">p &lt; 0.05</span>' if (u < 1.0 and p < 0.05) else (
                '<span class="pill-info">p &lt; 0.10</span>' if (u < 1.0 and p < 0.10) else f"{p:.4f}"
            )
            oos_rows_html.append(
                f"<tr><td><b><span class=\"ro\">{LABELS['ro'][n]}</span><span class=\"en\">{LABELS['en'][n]}</span></b></td>"
                f"<td><code>h={h}Q ({h*3}M)</code></td><td>{int(r['n_oos'])}</td>"
                f"<td>{float(r['RMSFE_AR4']):.3f}</td><td>{float(r['RMSFE_BVAR']):.3f}</td>"
                f"<td>{float(r['RMSFE_DFM']):.3f}</td><td>{float(r['RMSFE_ENetMIDAS']):.3f}</td>"
                f"<td>{float(r['RMSFE_FA_GBDT']):.3f}</td><td><b>{float(r['RMSFE_ENS']):.3f}</b></td>"
                f"<td><span class=\"{u_cls}\"><b>{u:.3f}</b></span></td><td>{float(r['MASE']):.3f}</td>"
                f"<td>{badge}</td><td><code>{html.escape(str(r['champion']))}</code></td></tr>"
            )

    # Node options
    node_opts = "\n".join(f'<option value="{n}">{LABELS["ro"][n]}</option>' for n in ALL_NODES)

    # Hierarchy / CAEN mapping rows
    meta = schema["nodes_metadata"]
    hier_rows_html = []
    for n in BOTTOM_NODES:
        m = meta[n]
        hier_rows_html.append(
            f"<tr><td><b><code>{n}</code></b></td>"
            f"<td>{html.escape(m['label_ro'])}</td>"
            f"<td><code>{html.escape(m['caen_rev2'])}</code></td>"
            f"<td><code>{html.escape(m['caen_rev3_nace_2_1'])}</code></td>"
            f"<td>{float(m['approx_gva_share_pct']):.1f}%</td>"
            f"<td>{html.escape(m['champion_models'].get('4_12m', '—'))}</td></tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="ro">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; object-src 'none'; base-uri 'self';" />
  <title>RO-SECT / SEC 2010 — Model de Prognoză Sectorială a României (12–24 Luni)</title>
  <link rel="stylesheet" href="assets/style.css" />
  <script src="assets/plotly.min.js" defer></script>
  <script src="assets/charts_data.js" defer></script>
  <script src="assets/app.js" defer></script>
</head>
<body class="lang-ro">
  <nav class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="#top">RO-SECT / SEC 2010 <span class="tag"><span class="ro">ROMÂNIA</span><span class="en">ROMANIA</span></span></a>
      <div class="nav-links">
        <a href="#top"><span class="ro">Sumar</span><span class="en">Summary</span></a>
        <a href="#dashboard"><span class="ro">Dashboard Interactiv</span><span class="en">Interactive Dashboard</span></a>
        <a href="#simulator"><span class="ro">Simulator Leontief</span><span class="en">Leontief Simulator</span></a>
        <a href="#metodologie"><span class="ro">Metodologie &amp; Date</span><span class="en">Methodology &amp; Data</span></a>
        <a href="#descarcari"><span class="ro">Research Paper &amp; Descărcări</span><span class="en">Paper &amp; Downloads</span></a>
        <a class="gh-btn" href="https://github.com/adicodirlasu/ro-sectoral-model" target="_blank" rel="noopener">GitHub Repo</a>
        <div class="lang-switch" role="group" aria-label="Language switch">
          <button type="button" class="lang-btn active" id="btnLangRo">RO</button>
          <button type="button" class="lang-btn" id="btnLangEn">EN</button>
        </div>
      </div>
    </div>
  </nav>

  <header class="hero" id="top">
    <div class="hero-inner">
      <div class="hero-badges">
        <span class="hbadge ok"><span class="ro">Coerență MinT-Shrink: ≤ 8.88e-16 pp</span><span class="en">MinT-Shrink Coherence: ≤ 8.88e-16 pp</span></span>
        <span class="hbadge gold"><span class="ro">6 Sectoare • 11 Noduri • Leontief IO • Split Conformal 90%</span><span class="en">6 Sectors • 11 Nodes • Leontief IO • Split Conformal 90%</span></span>
        <span class="hbadge"><span class="ro">Date Reale: Eurostat, INS TEMPO, BNR, DG ECFIN, BCR PMI, JRC MARS</span><span class="en">Real Data: Eurostat, INS TEMPO, NBR, DG ECFIN, BCR PMI, JRC MARS</span></span>
        <span class="hbadge"><span class="ro">Actualizat: {run_date} | Date până la: {q_last} | Orizont: {q_fut_first}–{q_fut_last}</span><span class="en">Updated: {run_date} | Latest: {q_last} | Horizon: {q_fut_first}–{q_fut_last}</span></span>
      </div>
      <h1><span class="ro">Model Hibrid de Prognoză Sectorială pentru România (12–24 Luni)</span><span class="en">Hybrid Sectoral Forecasting Model for Romania (12–24 Months)</span></h1>
      <p class="lead">
        <span class="ro">Platformă interactivă econometrică și de machine learning cu frecvență mixtă (Beta-MIDAS) pentru prognoza Valorii Adăugate Brute (VAB) reale pe cele 6 mari sectoare: Industrie, Servicii, IT&amp;C, Logistică, Construcții și Agricultură — cu propagare Input–Output Leontief, reconciliere contabilă exactă MinT-Shrink și benzi predictive Split Conformal.</span>
        <span class="en">Interactive mixed-frequency (Beta-MIDAS) econometric and machine learning platform forecasting real Gross Value Added (GVA) across Romania's 6 core sectors: Industry, Services, IT&amp;C, Logistics, Construction, and Agriculture — featuring Leontief Input–Output spillovers, exact MinT-Shrink reconciliation, and Split Conformal uncertainty bands.</span>
      </p>
      <div class="cta-row">
        <a class="cta primary" href="#dashboard"><span class="ro">Explorează Dashboard-ul Interactiv</span><span class="en">Explore Interactive Dashboard</span></a>
        <a class="cta secondary" href="downloads/{html.escape(dl_names['paper_pdf'])}" target="_blank" rel="noopener"><span class="ro">Descarcă Research Paper (PDF)</span><span class="en">Download Research Paper (PDF)</span></a>
        <a class="cta outline" href="downloads/{html.escape(dl_names['pptx'])}" download><span class="ro">Descarcă Prezentare (PPTX)</span><span class="en">Download Presentation (PPTX)</span></a>
        <a class="cta outline" href="https://github.com/adicodirlasu/ro-sectoral-model" target="_blank" rel="noopener"><span class="ro">Cod Sursă GitHub (adicodirlasu)</span><span class="en">GitHub Source Code (adicodirlasu)</span></a>
      </div>
      <div class="kpi-hero-grid">
        <div class="kpi-hero-card">
          <div class="lbl"><span class="ro">Ancoră Istorică ({q_last}) &amp; Nowcast ({q_fut_first})</span><span class="en">Anchor ({q_last}) &amp; Nowcast ({q_fut_first})</span></div>
          <div class="val"><span class="ro">VAB {q_last}: {_fmt(q_last_vab, 2, True)}% | Q4N: {_fmt(float(q_now['yoy_reconciliat_pct']), 2, True)}%</span><span class="en">GVA {q_last}: {_fmt(q_last_vab, 2, True)}% | Q4N: {_fmt(float(q_now['yoy_reconciliat_pct']), 2, True)}%</span></div>
          <div class="sub"><span class="ro">{n_q4}/{n_pred} predictori reali observați în fereastra ragged-edge {q_fut_first}</span><span class="en">{n_q4}/{n_pred} real predictors observed in the {q_fut_first} ragged-edge</span></div>
        </div>
        <div class="kpi-hero-card sky">
          <div class="lbl"><span class="ro">Scenariu Central Reconciliat ({ann_years[1]} → {ann_years[-1]})</span><span class="en">Central Reconciled Path ({ann_years[1]} → {ann_years[-1]})</span></div>
          <div class="val">{_fmt(v26, 2, True)}% → {_fmt(v27, 2, True)}% → {_fmt(v28, 2, True)}%</div>
          <div class="sub"><span class="ro">{ann_years[0]} realizat: {_fmt(v25, 2, True)}% | {ann_years[-1]}: primele 9 luni (Q1–Q3)</span><span class="en">{ann_years[0]} actual: {_fmt(v25, 2, True)}% | {ann_years[-1]}: first 9 months (Q1–Q3)</span></div>
        </div>
        <div class="kpi-hero-card green">
          <div class="lbl"><span class="ro">Validare Backtest Ex-COVID (VAB Total)</span><span class="en">Ex-COVID Backtest (Total GVA)</span></div>
          <div class="val">Theil-U: {float(vab_h1['TheilU_vs_AR4']):.3f} / {float(vab_h4['TheilU_vs_AR4']):.3f} / {float(vab_h8['TheilU_vs_AR4']):.3f}</div>
          <div class="sub"><span class="ro">h=1Q / 4Q / 8Q vs. AR(4) | 24M: DM p = {float(vab_h8['DM_p_HLN']):.4f}</span><span class="en">h=1Q / 4Q / 8Q vs. AR(4) | 24M: DM p = {float(vab_h8['DM_p_HLN']):.4f}</span></div>
        </div>
        <div class="kpi-hero-card red">
          <div class="lbl"><span class="ro">Precizie Contabilă SEC 2010 &amp; CLV20</span><span class="en">ESA 2010 &amp; CLV20 Accounting Accuracy</span></div>
          <div class="val">MAE ≤ {mae_max:.5f} pp</div>
          <div class="sub"><span class="ro">Înlănțuire annual-overlap vs. Eurostat namq_10_a10 (75 trimestre)</span><span class="en">Annual-overlap chaining vs. Eurostat namq_10_a10 (75 quarters)</span></div>
        </div>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="sec" id="dashboard">
      <h2 class="sec-title"><span class="ro">1. Dashboard Interactiv — Prognoze Sectoriale, Rețea IO și Validare OOS</span><span class="en">1. Interactive Dashboard — Sectoral Forecasts, IO Network &amp; OOS Validation</span></h2>
      <p class="sec-sub"><span class="ro">Explorează prognozele reconciliate MinT-Shrink, conurile Split Conformal 90%, matricea Input–Output Leontief, dinamica istorică 2008–2026 și auditul backtest-ului pseudo-real-time (39 origini).</span><span class="en">Explore MinT-Shrink reconciled forecasts, Split Conformal 90% fans, the Leontief Input–Output matrix, 2008–2026 historical dynamics, and the pseudo-real-time backtest audit (39 origins).</span></p>

      <div class="tab-bar" id="dashTabs">
        <button type="button" class="tab-btn active" data-tab="t-main"><span class="ro">Prognoze 24 Luni</span><span class="en">24M Forecasts</span></button>
        <button type="button" class="tab-btn" data-tab="t-fan"><span class="ro">Fan Charts Sectoriale</span><span class="en">Sectoral Fan Charts</span></button>
        <button type="button" class="tab-btn" data-tab="t-io"><span class="ro">Contribuții &amp; Leontief IO</span><span class="en">Contributions &amp; Leontief IO</span></button>
        <button type="button" class="tab-btn" data-tab="t-hist"><span class="ro">Dinamică Istorică</span><span class="en">Historical Dynamics</span></button>
        <button type="button" class="tab-btn" data-tab="t-val"><span class="ro">Validare OOS &amp; MinT</span><span class="en">OOS Validation &amp; MinT</span></button>
      </div>

      <div id="t-main" class="tab-pane active">
        <div class="panel"><div id="fig_vab_fan"></div></div>
        <div class="panel"><div id="fig_sectors_6"></div></div>
        <div class="panel"><div id="fig_annual_contrib"></div></div>
        <div class="panel">
          <h3><span class="ro">Prognoza Trimestrială Reconciliată MinT-Shrink ({q_fut_first}–{q_fut_last}, YoY Real %)</span><span class="en">Reconciled Quarterly MinT-Shrink Forecast ({q_fut_first}–{q_fut_last}, Real YoY %)</span></h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th><span class="ro">Trim.</span><span class="en">Qtr.</span></th>
                  <th><span class="ro">Tip</span><span class="en">Type</span></th>
                  <th>VAB_TOT</th><th>IND</th><th>B2_C</th><th>B3_BDE</th><th>SRV_TOT</th>
                  <th>B6_ITC</th><th>B5_LOG</th><th>B7_COM</th><th>B8_FIN</th><th>B4_CON</th><th>B1_AGR</th>
                </tr>
              </thead>
              <tbody>{''.join(q_rows_html)}</tbody>
            </table>
          </div>
        </div>
        <div class="panel">
          <h3><span class="ro">Agregare Anuală Implicită ({ann_years[0]}–{ann_years[-1]}: YoY Real % și Contribuție la VAB Total)</span><span class="en">Implied Annual Aggregation ({ann_years[0]}–{ann_years[-1]}: Real YoY % &amp; Contribution to Total GVA)</span></h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th><span class="ro">Sector</span><span class="en">Sector</span></th>
                  <th>{ann_years[0]} <span class="ro">(Realizat)</span><span class="en">(Actual)</span></th>
                  <th>{ann_years[1]} (3Q+Q4N)</th>
                  <th>{ann_years[2]} <span class="ro">(Prognoză)</span><span class="en">(Forecast)</span></th>
                  <th>{ann_years[-1]} <span class="ro">(9L Prog.)</span><span class="en">(9M Fcst.)</span></th>
                </tr>
              </thead>
              <tbody>{''.join(ann_rows_html)}</tbody>
            </table>
          </div>
          <p class="note-muted"><span class="ro">*Reziduul anual între VAB Total și suma celor 8 contribuții sub-sectoriale este 0,0004–0,0161 pp (efect normal de înlănțuire Laspeyres PYP).</span><span class="en">*Annual discrepancy between Total GVA and the sum of the 8 subsector contributions is 0.0004–0.0161 pp (standard Laspeyres PYP chaining effect).</span></p>
        </div>
      </div>

      <div id="t-fan" class="tab-pane">
        <div class="panel">
          <div class="controls">
            <label for="fanNodeSelect"><span class="ro">Selectați sectorul / nodul ierarhiei (11 noduri):</span><span class="en">Select sector / hierarchy node (11 nodes):</span></label>
            <select id="fanNodeSelect">{node_opts}</select>
          </div>
          <div class="grid-2">
            <div><div id="fig_node_fan"></div></div>
            <div><div id="fig_node_contrib"></div></div>
          </div>
        </div>
        <div class="panel"><div id="fig_conformal_widths"></div></div>
      </div>

      <div id="t-io" class="tab-pane">
        <div class="panel"><div id="fig_q_contrib_8"></div></div>
        <div class="grid-2">
          <div class="panel"><div id="fig_leontief_L"></div></div>
          <div class="panel"><div id="fig_leontief_A"></div></div>
        </div>
      </div>

      <div id="t-hist" class="tab-pane">
        <div class="panel">
          <div class="controls">
            <label for="histGroupSelect"><span class="ro">Grup serii istorice (2008Q1–{q_last}):</span><span class="en">Historical series group (2008Q1–{q_last}):</span></label>
            <select id="histGroupSelect">
              <option value="vab">VAB Total, Industrie &amp; Servicii</option>
              <option value="sectors6">Cele 6 Sectoare Țintă</option>
              <option value="subsectors">Sub-sectoare (Denton–RAS &amp; Servicii)</option>
            </select>
          </div>
          <div id="fig_hist_main"></div>
          <p class="note-muted"><span class="ro">Benzile verticale marchează regimurile de șoc: Criza financiară (2009–2010), COVID-19 (2020Q2–2021Q2), Criza energetică (2022–2023) și Regimul fiscal/Schengen (2025Q1).</span><span class="en">Shaded bands mark structural shock regimes: Global Financial Crisis (2009–2010), COVID-19 (2020Q2–2021Q2), Energy Shock (2022–2023), and Fiscal/Schengen Entry (2025Q1).</span></p>
        </div>
      </div>

      <div id="t-val" class="tab-pane">
        <div class="panel">
          <div class="controls">
            <label for="oosSampleSelect"><span class="ro">Eșantion backtest:</span><span class="en">Backtest sample:</span></label>
            <select id="oosSampleSelect">
              <option value="ex_covid">Ex-COVID (excl. 2020Q2–2021Q2)</option>
              <option value="full_oos">Full OOS (incl. COVID-19)</option>
            </select>
            <label for="oosSectorSelect"><span class="ro">Sector (RMSFE):</span><span class="en">Sector (RMSFE):</span></label>
            <select id="oosSectorSelect">{node_opts}</select>
          </div>
          <div class="grid-2">
            <div><div id="fig_oos_theil"></div></div>
            <div><div id="fig_oos_rmsfe"></div></div>
          </div>
        </div>
        <div class="panel"><div id="fig_oos_gain4"></div></div>
        <div class="panel">
          <h3><span class="ro">Tabel Metrici Backtest Ex-COVID &amp; Teste Diebold–Mariano (HLN)</span><span class="en">Ex-COVID Backtest Metrics &amp; Diebold–Mariano (HLN) Tests</span></h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Sector</th><th><span class="ro">Orizont</span><span class="en">Horizon</span></th><th>N</th>
                  <th>AR(4)</th><th>BVAR</th><th>DFM</th><th>ENet</th><th>FA-GBDT</th><th><b>ENS</b></th>
                  <th>Theil-U</th><th>MASE</th><th>DM-HLN p</th><th><span class="ro">Campion</span><span class="en">Champion</span></th>
                </tr>
              </thead>
              <tbody>{''.join(oos_rows_html)}</tbody>
            </table>
          </div>
        </div>
        <div class="panel">
          <h3><span class="ro">Validare Înlănțuire CLV20 Annual-Overlap vs. Eurostat namq_10_a10</span><span class="en">CLV20 Annual-Overlap Chaining Validation vs. Eurostat namq_10_a10</span></h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th><span class="ro">Nod</span><span class="en">Node</span></th><th>Eurostat</th>
                  <th><span class="ro">Trimestre</span><span class="en">Quarters</span></th>
                  <th>MAE</th><th>Max Diff</th><th>2026Q3 Calc.</th><th>2026Q3 Eurostat</th>
                </tr>
              </thead>
              <tbody>{''.join(clv_rows_html)}</tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <section class="sec" id="simulator">
      <h2 class="sec-title"><span class="ro">2. Simulator Interactiv de Șocuri Sectoriale &amp; Propagare Leontief</span><span class="en">2. Interactive Sectoral Shock &amp; Leontief Spillover Simulator</span></h2>
      <p class="sec-sub"><span class="ro">Aplicați șocuri exogene pe ramuri pentru a vizualiza în timp real impactul direct și propagarea indirectă prin inversa Leontief (L − I) asupra VAB Total.</span><span class="en">Apply exogenous sectoral shocks to inspect the real-time direct impact and indirect propagation via the Leontief inverse (L − I) onto Total GVA.</span></p>
      <div class="sim-grid">
        <div class="panel">
          <h3><span class="ro">Parametri Șocuri Sectoriale (pp YoY inițial)</span><span class="en">Sectoral Shock Parameters (initial YoY pp)</span></h3>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Industrie prelucrătoare (B2_IND_C)</span><span class="en">Manufacturing (B2_IND_C)</span></span><span id="valIndC">+0.0 pp</span></div>
            <input type="range" id="slIndC" min="-15" max="15" step="0.5" value="0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Energie &amp; extracție (B3_IND_BDE)</span><span class="en">Energy &amp; mining (B3_IND_BDE)</span></span><span id="valEng">+0.0 pp</span></div>
            <input type="range" id="slEng" min="-20" max="15" step="0.5" value="0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Construcții (B4_CON)</span><span class="en">Construction (B4_CON)</span></span><span id="valCon">+0.0 pp</span></div>
            <input type="range" id="slCon" min="-15" max="20" step="0.5" value="0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Servicii &amp; IT&amp;C (coș G–U)</span><span class="en">Services &amp; IT&amp;C (G–U basket)</span></span><span id="valSrvIt">+0.0 pp</span></div>
            <input type="range" id="slSrvIt" min="-10" max="10" step="0.5" value="0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Agricultură (B1_AGR, secetă/recoltă)</span><span class="en">Agriculture (B1_AGR, weather)</span></span><span id="valAgr">+0.0 pp</span></div>
            <input type="range" id="slAgr" min="-30" max="30" step="1" value="0" />
          </div>
          <div>
            <button type="button" class="btn" id="btnBase"><span class="ro">Baseline</span><span class="en">Baseline</span></button>
            <button type="button" class="btn red" id="btnRec"><span class="ro">Recesiune DE + Energie</span><span class="en">DE + Energy Shock</span></button>
            <button type="button" class="btn green" id="btnBoom"><span class="ro">Boom PNRR + IT</span><span class="en">PNRR + IT Boom</span></button>
            <button type="button" class="btn blue" id="btnDrought"><span class="ro">Secetă Severă</span><span class="en">Severe Drought</span></button>
          </div>
          <hr class="sim-divider" />
          <div class="sim-summary">
            <div><b><span class="ro">Rezultat Simulat VAB Total (YoY):</span><span class="en">Simulated Total GVA (YoY):</span></b></div>
            <div><span class="ro">Nowcast Q4:</span><span class="en">Q4 Nowcast:</span> <b id="simQ4">—</b></div>
            <div><span class="ro">Medie 2027:</span><span class="en">2027 Avg.:</span> <b id="sim2027">—</b></div>
            <div><span class="ro">Medie 2028 (9L):</span><span class="en">2028 (9M) Avg.:</span> <b id="sim2028">—</b></div>
            <div><span class="ro">Δ 2027 vs. Baseline:</span><span class="en">2027 Δ vs. Baseline:</span> <b id="simDelta27">—</b></div>
            <div><span class="ro">Multiplicator Leontief:</span><span class="en">Leontief Multiplier:</span> <b id="simMult">—</b></div>
          </div>
        </div>
        <div class="panel"><div id="fig_sim_main"></div></div>
      </div>
    </section>

    <section class="sec" id="metodologie">
      <h2 class="sec-title"><span class="ro">3. Metodologie, Ecuații Formale și Corespondența CAEN Rev. 2 ↔ Rev. 3</span><span class="en">3. Methodology, Formal Equations &amp; NACE Rev. 2 ↔ Rev. 2.1 Mapping</span></h2>
      <p class="sec-sub"><span class="ro">Arhitectură hibridă complet reproductibilă, proiectată în jurul celor 7 rupturi structurale ale economiei României (2020–2027).</span><span class="en">Fully reproducible hybrid architecture engineered around Romania's 7 structural breaks (2020–2027).</span></p>
      <div class="arch-grid">
        <div class="arch-card">
          <h4><span class="ro">Stratul 1 — Date, Denton–RAS &amp; CLV20</span><span class="en">Layer 1 — Data, Denton–RAS &amp; CLV20</span></h4>
          <ul>
            <li><span class="ro"><b>50 predictori reali:</b> INS TEMPO reparate (+24.859 cel. .49), Eurostat, BNR, DG ECFIN, BCR PMI, JRC MARS (535 rânduri), SPEI-3/6, ENTSO-E, EXV3.DE (R² = 0,9962 vs. SX8P).</span><span class="en"><b>50 real predictors:</b> Repaired INS TEMPO (+24,859 cells), Eurostat, NBR, DG ECFIN, BCR PMI, JRC MARS (535 rows), SPEI-3/6, ENTSO-E, EXV3.DE (R² = 0.9962 vs. SX8P).</span></li>
            <li><span class="ro"><b>Dezagregare Denton–Cholette + RAS:</b> Split B–E → C + BDE (elimină reziduurile negative Q2 2021) și reconstrucție H &amp; J62–J63 ancorate anual pe nama_10_a64.</span><span class="en"><b>Denton–Cholette + RAS:</b> Splits B–E into C + BDE (removing negative Q2 2021 residuals) and builds H &amp; J62–J63 anchored annually to nama_10_a64.</span></li>
          </ul>
        </div>
        <div class="arch-card gold">
          <h4><span class="ro">Stratul 2 — 5 Modele &amp; Rețea Leontief</span><span class="en">Layer 2 — 5 Models &amp; Leontief IO Network</span></h4>
          <ul>
            <li><span class="ro"><b>Pilon Econometric:</b> AR(4) direct RidgeCV, Minnesota BVAR(2) (λ₁=0,22, λ₂=0,40, λ₃=1,50) și DFM (PCA r=3 + BVAR(1) + punte Ridge).</span><span class="en"><b>Econometric Pillar:</b> Direct AR(4) RidgeCV, Minnesota BVAR(2) (λ₁=0.22, λ₂=0.40, λ₃=1.50), and DFM (PCA r=3 + BVAR(1) + Ridge bridge).</span></li>
            <li><span class="ro"><b>Pilon ML / Hibrid:</b> Elastic-Net MIDAS (Beta K=5) și FA-GBDT în 2 trepte pe reziduuri bloc-temporale OOF (η = 0,50).</span><span class="en"><b>ML / Hybrid Pillar:</b> Elastic-Net MIDAS (Beta K=5) and 2-stage FA-GBDT on block-temporal OOF residuals (η = 0.50).</span></li>
          </ul>
        </div>
        <div class="arch-card green">
          <h4><span class="ro">Stratul 3 — MinT-Shrink &amp; Split Conformal</span><span class="en">Layer 3 — MinT-Shrink &amp; Split Conformal</span></h4>
          <ul>
            <li><span class="ro"><b>Coerență Exactă:</b> Reconciliere MinT-Shrink (Ledoit–Wolf) în spațiul contribuțiilor aditive c = w · g_YoY (eroare ≤ 8,88e-16 pp).</span><span class="en"><b>Exact Coherence:</b> MinT-Shrink (Ledoit–Wolf) reconciliation in additive contribution space c = w · g_YoY (error ≤ 8.88e-16 pp).</span></li>
            <li><span class="ro"><b>Incertitudine &amp; Evaluare:</b> Split Conformal 90% ex-COVID și teste Diebold–Mariano (HAC Bartlett) cu corecție HLN.</span><span class="en"><b>Uncertainty &amp; Evaluation:</b> Ex-COVID Split Conformal 90% and Diebold–Mariano (Bartlett HAC) tests with HLN correction.</span></li>
          </ul>
        </div>
      </div>

      <div class="panel">
        <h3><span class="ro">Ecuații Structurale Cheie</span><span class="en">Core Structural Equations</span></h3>
        <div class="eq-card">
          (1) Leontief IO Spillover: L = (I<sub>8</sub> &minus; A)<sup>&minus;1</sup>, &nbsp; s<sub>t</sub><sup>down</sup> = W<sup>down</sup> g<sub>t&minus;1</sub>, &nbsp; s<sub>t</sub><sup>up</sup> = W<sup>up</sup> c<sub>t&minus;1</sub><sup>cost</sup><br/>
          (2) Minnesota BVAR(2): y<sub>t</sub> = c + &Phi;<sub>1</sub> y<sub>t&minus;1</sub> + &Phi;<sub>2</sub> y<sub>t&minus;2</sub> + u<sub>t</sub>, &nbsp; Var(&Phi;<sub>&#8467;,ij</sub>) = (&lambda;<sub>1</sub><sup>2</sup> &lambda;<sub>2</sub><sup>2(i&ne;j)</sup> / &#8467;<sup>2&lambda;<sub>3</sub></sup>) (&sigma;<sub>i</sub>/&sigma;<sub>j</sub>)<sup>2(i&ne;j)</sup><br/>
          (3) Dynamic Factor Model: X<sub>t</sub><sup>macro</sup> = &Lambda; F<sub>t</sub> + &xi;<sub>t</sub>, &nbsp; F<sub>t</sub> = c<sub>F</sub> + A<sub>F</sub> F<sub>t&minus;1</sub> + &eta;<sub>t</sub>, &nbsp; y<sub>i,t</sub> = &gamma;<sub>i,0</sub> + &gamma;<sub>i</sub>&#7488; F<sub>t</sub> + &rho;<sub>i</sub> y<sub>i,t&minus;1</sub> + e<sub>i,t</sub><br/>
          (4) FA-GBDT (2-stage OOF): y&#770;<sub>i,t+h</sub> = y&#770;<sub>i,t+h</sub><sup>Ridge</sup> + &eta; &middot; f&#770;<sub>GBDT</sub>(x<sub>i,t</sub>) &nbsp; (&eta; = 0.50)<br/>
          (5) MinT-Shrink (Contribution Space): c<sub>i,t</sub> = w<sub>i,t&minus;4</sub> &middot; g<sub>i,t</sub><sup>YoY</sup>, &nbsp; c&#771;<sub>h</sub> = S (S&#7488; W&#770;<sub>shrink</sub><sup>&minus;1</sup> S)<sup>&minus;1</sup> S&#7488; W&#770;<sub>shrink</sub><sup>&minus;1</sup> c&#770;<sub>h</sub>
        </div>
      </div>

      <div class="panel">
        <h3><span class="ro">Ierarhia celor 8 Noduri Frunze &amp; Corespondența CAEN Rev. 2 ↔ Rev. 3</span><span class="en">8 Leaf Nodes Hierarchy &amp; NACE Rev. 2 ↔ Rev. 2.1 Mapping</span></h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Cod</th><th>Descriere</th><th>CAEN Rev. 2</th><th>CAEN Rev. 3 (NACE 2.1)</th><th>Pondere VAB*</th><th>Model Recom. (4–12M)</th></tr>
            </thead>
            <tbody>{''.join(hier_rows_html)}</tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <h3><span class="ro">Figuri Statice de Referință (Research Paper, 300 DPI)</span><span class="en">Static Reference Figures (Research Paper, 300 DPI)</span></h3>
        <div class="preview-grid">
          <img class="preview-img" src="images/fig2_backtest_theil_u_heatmap.png" alt="Backtest Theil-U si RMSFE ex-COVID" />
          <img class="preview-img" src="images/fig4_reconciled_fan_chart_vab.png" alt="Fan Chart VAB Total Romania" />
        </div>
      </div>
    </section>

    <section class="sec" id="descarcari">
      <h2 class="sec-title"><span class="ro">4. Research Paper, Prezentare, Metodologie &amp; Date</span><span class="en">4. Research Paper, Presentation, Methodology &amp; Data</span></h2>
      <p class="sec-sub"><span class="ro">Toate livrabilele validate ale proiectului pot fi descărcate direct din acest portal static.</span><span class="en">All validated project deliverables are available for direct download from this self-contained portal.</span></p>
      <div class="dl-grid">
        <div class="dl-card">
          <div>
            <h4><span class="ro">Research Paper Academic (PDF, 22 pag.)</span><span class="en">Academic Research Paper (PDF, 22 pp.)</span></h4>
            <p><span class="ro">Literature review (32 referințe), arhitectura hibridă, date reale, ecuații formale, backtest DM-HLN și prognoze reconciliate 2026Q4–2028Q3.</span><span class="en">Literature review (32 references), hybrid architecture, real data, formal equations, DM-HLN backtest, and 2026Q4–2028Q3 reconciled forecasts.</span></p>
          </div>
          <a class="dl-link" href="downloads/{html.escape(dl_names['paper_pdf'])}" target="_blank" rel="noopener"><span class="ro">Descarcă Research Paper (.pdf)</span><span class="en">Download Research Paper (.pdf)</span></a>
        </div>
        <div class="dl-card gold">
          <div>
            <h4><span class="ro">Prezentare PowerPoint (PPTX, 15 slide-uri)</span><span class="en">PowerPoint Deck (PPTX, 15 slides)</span></h4>
            <p><span class="ro">Prezentare executivă 16:9 complet editabilă, cu note de vorbitor, diagrame vectoriale și toate cele 6 grafice la 300 DPI.</span><span class="en">Editable 16:9 executive deck with speaker notes, vector diagrams, and all six 300 DPI figures.</span></p>
          </div>
          <a class="dl-link" href="downloads/{html.escape(dl_names['pptx'])}" download><span class="ro">Descarcă Prezentare (.pptx)</span><span class="en">Download Presentation (.pptx)</span></a>
        </div>
        <div class="dl-card green">
          <div>
            <h4><span class="ro">Volum Metodologic Complet (PDF)</span><span class="en">Full Methodology Volume (PDF)</span></h4>
            <p><span class="ro">Cele 5 volume tehnice integrate: literatură, arhitectură date &amp; CAEN Rev. 3, modele, playbook pe cele 6 sectoare și backtesting.</span><span class="en">All 5 integrated technical volumes: literature, data &amp; NACE 2.1, models, 6-sector playbook, and backtesting.</span></p>
          </div>
          <a class="dl-link" href="downloads/{html.escape(dl_names['method_pdf'])}" target="_blank" rel="noopener"><span class="ro">Descarcă Metodologia (.pdf)</span><span class="en">Download Methodology (.pdf)</span></a>
        </div>
        <div class="dl-card navy">
          <div>
            <h4><span class="ro">Date Prognoză &amp; Metrici Backtest (CSV / MD)</span><span class="en">Forecast Data &amp; Backtest Metrics (CSV / MD)</span></h4>
            <p><span class="ro">Exporturi complete ale prognozelor trimestriale/anuale reconciliate, metricilor OOS și raportului executiv.</span><span class="en">Complete exports of reconciled quarterly/annual forecasts, OOS metrics, and the executive report.</span></p>
          </div>
          <div>
            <a class="dl-link" href="downloads/{html.escape(dl_names['fc_q'])}" download><span class="ro">Prognoză Trimestrială (.csv)</span><span class="en">Quarterly Forecast (.csv)</span></a>
            <div class="dl-sublinks">
              <a href="downloads/{html.escape(dl_names['fc_ann'])}" download>Anual (.csv)</a>
              <a href="downloads/{html.escape(dl_names['met_ec'])}" download>Ex-COVID (.csv)</a>
              <a href="downloads/{html.escape(dl_names['met_fo'])}" download>Full OOS (.csv)</a>
              <a href="downloads/{html.escape(dl_names['report_md'])}" download>Raport (.md)</a>
            </div>
          </div>
        </div>
      </div>

      <div class="panel panel-spaced">
        <div class="bib-header">
          <h3><span class="ro">Citare Recomandată (BibTeX)</span><span class="en">Recommended Citation (BibTeX)</span></h3>
          <button type="button" class="btn" id="btnCopyBib"><span class="ro">Copiază BibTeX</span><span class="en">Copy BibTeX</span></button>
        </div>
        <pre class="bib-box" id="bibText">@techreport{{codirlasu2026rosect,
  author      = {{Codirlașu, Adrian}},
  title       = {{Prognoza Sectorială pe Termen Scurt (12--24 Luni) în Economia României}},
  year        = {{2026}},
  url         = {{https://adicodirlasu.github.io/ro-sectoral-model/}},
  note        = {{MinT-Shrink, Leontief IO &amp; Split Conformal Pipeline}}
}}</pre>
        <span id="copyStatus" class="copy-status"></span>
      </div>
    </section>
  </main>

  <footer>
    <b><span class="ro">RO-SECT / SEC 2010 România</span><span class="en">RO-SECT / ESA 2010 Romania</span></b> &bull;
    <span class="ro">Autor:</span><span class="en">Author:</span> Adrian Codirlașu (<a href="https://github.com/adicodirlasu" target="_blank" rel="noopener">@adicodirlasu</a>) &bull;
    <span class="ro">Date: Eurostat, INS TEMPO, BNR, DG ECFIN, BCR PMI, JRC MARS</span><span class="en">Data: Eurostat, INS TEMPO, NBR, DG ECFIN, BCR PMI, JRC MARS</span> &bull;
    <a href="https://github.com/adicodirlasu/ro-sectoral-model" target="_blank" rel="noopener"><span class="ro">Repository GitHub</span><span class="en">GitHub Repository</span></a> &bull;
    <span class="ro">Actualizat</span><span class="en">Updated</span> ({run_date})
  </footer>
</body>
</html>
"""


def main() -> None:
    ws_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Genereaza site-ul static GitHub Pages pentru modelul sectorial RO")
    parser.add_argument("--res-dir", type=str, default=None, help="Folder rezultate CSV")
    parser.add_argument("--docs-dir", type=str, default="docs", help="Director destinatie site (default: docs)")
    args = parser.parse_args()

    res_dir = Path(args.res_dir) if args.res_dir else _latest_res_dir(ws_root)
    if not res_dir.is_absolute():
        res_dir = (ws_root / res_dir).resolve()
    docs_dir = Path(args.docs_dir) if Path(args.docs_dir).is_absolute() else (ws_root / args.docs_dir).resolve()

    assets_dir = docs_dir / "assets"
    images_dir = docs_dir / "images"
    dl_dir = docs_dir / "downloads"
    for d in (assets_dir, images_dir, dl_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Read data strictly read-only
    ds_path = _pick_csv(res_dir, "ro_real_quarterly_dataset_*.csv")
    clv_path = _pick_csv(res_dir, "ro_real_clv20_validation.csv")
    cov_path = _pick_csv(res_dir, "ro_real_predictor_coverage.csv")
    met_ec_path = _pick_csv(res_dir, "backtest_metrics_ex_covid.csv")
    met_fo_path = _pick_csv(res_dir, "backtest_metrics_full_oos.csv")
    fc_q_path = _pick_csv(res_dir, "forecast_reconciled_quarterly_*.csv")
    fc_ann_path = _pick_csv(res_dir, "forecast_reconciled_annual_*.csv")
    rep_matches = sorted(p for p in res_dir.glob("Raport_*.md") if "-Desktop-" not in p.name)
    report_path = rep_matches[-1] if rep_matches else None

    ds = pd.read_csv(ds_path)
    clv_df = pd.read_csv(clv_path)
    cov_df = pd.read_csv(cov_path)
    met_ec = pd.read_csv(met_ec_path)
    met_fo = pd.read_csv(met_fo_path)
    fc_q = pd.read_csv(fc_q_path)
    ann = pd.read_csv(fc_ann_path)
    schema = json.loads((ws_root / "config" / "ro_sectoral_schema.json").read_text(encoding="utf-8"))

    A = np.asarray(schema["leontief_technical_matrix_A"]["matrix"], dtype=float)
    L = np.linalg.inv(np.eye(A.shape[0]) - A)

    # Copy figures
    fig_src_dir = ws_root / "research_paper" / "figures"
    for png in sorted(fig_src_dir.glob("fig*.png")):
        shutil.copy2(png, images_dir / png.name)

    # Copy downloads
    dl_map = {
        "paper_pdf": ws_root / "Research_Paper_Forecast_Sectorial_Romania_2026.pdf",
        "pptx": ws_root / "Prezentare_Forecast_Sectorial_Romania_2026.pptx",
        "method_pdf": ws_root / "Metodologie_Forecast_Sectorial_Romania_12_24_Luni.pdf",
        "fc_q": fc_q_path,
        "fc_ann": fc_ann_path,
        "met_ec": met_ec_path,
        "met_fo": met_fo_path,
    }
    if report_path is not None:
        dl_map["report_md"] = report_path
    dl_names: Dict[str, str] = {}
    for k, src in dl_map.items():
        if src.exists():
            shutil.copy2(src, dl_dir / src.name)
            dl_names[k] = src.name
        else:
            dl_names[k] = src.name
            print(f"[WARN] Lipseste pentru downloads/: {src}")

    # Write CSS & JS
    (assets_dir / "style.css").write_text(CSS_CONTENT, encoding="utf-8")
    (assets_dir / "app.js").write_text(APP_JS_CONTENT, encoding="utf-8")

    charts_pack = {
        "ro": _build_plotly_pack("ro", ds, met_ec, met_fo, fc_q, ann, A, L),
        "en": _build_plotly_pack("en", ds, met_ec, met_fo, fc_q, ann, A, L),
    }
    sim_data = _build_sim_data(fc_q, L)
    charts_js = (
        "const CHARTS_BY_LANG = " + json.dumps(charts_pack, ensure_ascii=False, separators=(",", ":")) + ";\n"
        "const SIM_DATA = " + json.dumps(sim_data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    )
    (assets_dir / "charts_data.js").write_text(charts_js, encoding="utf-8")

    # Derive run_date
    m_date = re.search(r"(\d{4}-\d{2}-\d{2})", res_dir.name)
    run_date = m_date.group(1) if m_date else dt.date.today().isoformat()
    q_last = str(ds["trimestru"].iloc[-1])
    q_fut_sorted = sorted(fc_q["trimestru"].unique())
    index_html = _build_html(
        run_date=run_date,
        q_last=q_last,
        q_fut_first=q_fut_sorted[0],
        q_fut_last=q_fut_sorted[-1],
        ds=ds, clv_df=clv_df, cov_df=cov_df,
        met_ec=met_ec, met_fo=met_fo, fc_q=fc_q, ann=ann,
        schema=schema, dl_names=dl_names,
    )
    (docs_dir / "index.html").write_text(index_html, encoding="utf-8")

    # Sanity check plotly.min.js presence
    if not (assets_dir / "plotly.min.js").exists():
        print("[WARN] docs/assets/plotly.min.js lipseste!")

    print(f"[SITE] Generat {docs_dir}:")
    print(f"  - index.html: {(docs_dir / 'index.html').stat().st_size / 1024:.1f} KB")
    print(f"  - assets/charts_data.js: {(assets_dir / 'charts_data.js').stat().st_size / 1024:.1f} KB")
    print(f"  - assets/style.css: {(assets_dir / 'style.css').stat().st_size / 1024:.1f} KB")
    print(f"  - assets/app.js: {(assets_dir / 'app.js').stat().st_size / 1024:.1f} KB")
    print(f"  - images/: {len(list(images_dir.glob('*.png')))} PNG")
    print(f"  - downloads/: {len(list(dl_dir.iterdir()))} fisiere")


if __name__ == "__main__":
    main()
