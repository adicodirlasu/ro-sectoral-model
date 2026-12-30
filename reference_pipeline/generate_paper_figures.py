"""
Generare 6 figuri 300 DPI PNG pentru Research Paper si PPTX
din rezultatele REALE ale backtest-ului si prognozei sectoriale pentru Romania.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path


def _bootstrap_uv_cache() -> None:
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")
    os.makedirs("/tmp/mplconfig", exist_ok=True)
    arch = Path("/Users/adicodirlasu/.cache/uv/archive-v0")
    if not arch.exists():
        return
    wanted = {
        "matplotlib", "PIL", "kiwisolver", "cycler", "contourpy",
        "fontTools", "pyparsing", "typing_extensions",
    }
    for d in sorted(arch.iterdir()):
        if not d.is_dir():
            continue
        names = {p.name for p in d.iterdir()}
        if not any(w in names or f"{w}.py" in names for w in wanted):
            continue
        sos = list(d.rglob("*.so"))
        if sos and any("cpython-314" in s.name or "cpython-312" in s.name for s in sos):
            continue
        s = str(d)
        if s not in sys.path:
            sys.path.insert(0, s)


_bootstrap_uv_cache()

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.gridspec as gridspec  # noqa: E402
from matplotlib.colors import TwoSlopeNorm, ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

NAVY = "#0F2C59"
STEEL = "#1D5B9B"
TEAL = "#0E7C7B"
AMBER = "#D97706"
CRIMSON = "#B91C1C"
SLATE = "#64748B"
GRID = "#E2E8F0"
DARK = "#1E242B"
GREEN_OK = "#15803D"
PURPLE = "#6D28D9"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.titlecolor": NAVY,
    "axes.labelsize": 8.8,
    "axes.labelcolor": DARK,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "grid.linestyle": "-",
    "axes.axisbelow": True,
    "xtick.color": "#334155",
    "ytick.color": "#334155",
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.frameon": True,
    "legend.facecolor": "white",
    "legend.edgecolor": "#CBD5E1",
    "legend.fontsize": 7.8,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.14,
})

SECTOR_LABELS = {
    "VAB_TOTAL": "VAB Total",
    "IND": "Industrie (B–E)",
    "SRV_TOT": "Servicii (G–U)",
    "B1_AGR": "Agricultură (A)",
    "B2_IND_C": "Ind. prelucr. (C)",
    "B3_IND_BDE": "Energie/Extr. (B,D,E)",
    "B4_CON": "Construcții (F)",
    "B5_LOG": "Logistică (H)",
    "B6_ITC": "IT&C (J62–J63)",
    "B7_SRV_COM_HORECA": "Comerț/HoReCa (G,I)",
    "B8_SRV_FIN_B2B_PUB": "Fin./B2B/Public (K–U)",
}

ALL_ORDER = [
    "VAB_TOTAL", "IND", "B2_IND_C", "B3_IND_BDE", "SRV_TOT",
    "B6_ITC", "B5_LOG", "B7_SRV_COM_HORECA", "B8_SRV_FIN_B2B_PUB",
    "B4_CON", "B1_AGR",
]


def _quarter_to_float(q_str: str) -> float:
    return int(q_str[:4]) + (int(q_str[-1]) - 1) * 0.25


def _style_clean(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _add_shock_bands(ax: plt.Axes, x_min: float, x_max: float, label_top: bool = False) -> None:
    bands = [
        (2009.0, 2010.75, "#94A3B8", 0.18, "2009–2010\nCriza fin."),
        (2020.25, 2021.50, "#DC2626", 0.12, "COVID-19\n20Q2–21Q2"),
        (2022.0, 2023.25, "#D97706", 0.13, "Șoc energie\n2022–2023"),
        (2025.0, 2025.25, "#0E7C7B", 0.24, "2025Q1\nFiscal/Sch."),
    ]
    y_lo, y_hi = ax.get_ylim()
    for a, b, col, al, lbl in bands:
        if b < x_min or a > x_max:
            continue
        ax.axvspan(max(a, x_min), min(b, x_max), color=col, alpha=al, zorder=0, lw=0)
        if label_top:
            xc = (max(a, x_min) + min(b, x_max)) / 2.0
            ax.text(
                xc, y_hi - 0.04 * (y_hi - y_lo), lbl,
                ha="center", va="top", fontsize=6.4, color="#334155", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none", alpha=0.78),
            )


def make_fig1(ds: pd.DataFrame, out_path: Path) -> None:
    x = np.array([_quarter_to_float(q) for q in ds["trimestru"]])
    fig = plt.figure(figsize=(11.2, 6.8))
    gs = gridspec.GridSpec(3, 3, height_ratios=[1.18, 1.0, 1.0], hspace=0.46, wspace=0.25)

    ax0 = fig.add_subplot(gs[0, :])
    y0 = ds["YOY_VAB_TOTAL"].values
    ax0.plot(x, y0, color=NAVY, lw=2.0, zorder=3)
    ax0.fill_between(x, 0, y0, where=(y0 >= 0), color=TEAL, alpha=0.13, interpolate=True)
    ax0.fill_between(x, 0, y0, where=(y0 < 0), color=CRIMSON, alpha=0.13, interpolate=True)
    ax0.axhline(0, color="#475569", lw=0.8, ls="--")
    ax0.set_xlim(2007.8, 2026.75)
    ax0.set_ylim(-12.5, 17.5)
    _add_shock_bands(ax0, 2007.8, 2026.75, label_top=True)
    ax0.set_title("VAB Total — România (2008Q1–2026Q3, rată reală Laspeyres YoY %)", loc="left", pad=6)
    ax0.set_ylabel("YoY (%)")
    ax0.set_xticks(range(2008, 2027, 2))
    ax0.text(2026.52, y0[-1] + 1.1, f"26Q3:\n{y0[-1]:+.2f}%", fontsize=6.8, color=NAVY, fontweight="bold", ha="right", va="bottom")
    _style_clean(ax0)

    panels = [
        ("YOY_IND", "Industrie (B–E)", STEEL, (-24, 26), gs[1, 0]),
        ("YOY_SRV_TOT", "Servicii (G–U)", TEAL, (-12, 26), gs[1, 1]),
        ("YOY_B6_ITC", "IT&C (J62–J63, derivat)", PURPLE, (-36, 62), gs[1, 2]),
        ("YOY_B5_LOG", "Logistică (H, derivat)", AMBER, (-32, 62), gs[2, 0]),
        ("YOY_B4_CON", "Construcții (F)", "#0369A1", (-38, 60), gs[2, 1]),
        ("YOY_B1_AGR", "Agricultură (A)", GREEN_OK, (-36, 44), gs[2, 2]),
    ]
    for col, title, color, ylim, slot in panels:
        ax = fig.add_subplot(slot)
        yv = ds[col].values
        ax.plot(x, yv, color=color, lw=1.45, zorder=3)
        ax.axhline(0, color="#64748B", lw=0.7, ls="--")
        ax.set_xlim(2007.8, 2026.75)
        ax.set_ylim(*ylim)
        _add_shock_bands(ax, 2007.8, 2026.75, label_top=False)
        ax.set_title(title, fontsize=9.2, loc="left", pad=4)
        ax.set_xticks([2008, 2012, 2016, 2020, 2024])
        ax.tick_params(axis="both", labelsize=7.5)
        ax.text(
            0.98, 0.06, f"σ={np.nanstd(yv, ddof=1):.1f} pp | 26Q3: {yv[-1]:+.1f}%",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=6.6, color="#334155",
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#E2E8F0", alpha=0.9),
        )
        _style_clean(ax)

    fig.suptitle("Figura 1. Dinamica istorică a VAB reale (YoY %) și principalele regimuri de șoc în România", fontsize=11.6, fontweight="bold", color=NAVY, y=0.995)
    fig.text(0.5, 0.005, "Sursă: calcule proprii din Eurostat namq_10_a10 / nama_10_a64 și dezagregare Denton–Cholette + RAS (T = 75 trimestre, 2008Q1–2026Q3; Laspeyres YoY % exact aditiv).", ha="center", fontsize=7.2, color=SLATE, style="italic")
    fig.savefig(out_path, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)


def make_fig2(met_ec: pd.DataFrame, out_path: Path) -> None:
    fig = plt.figure(figsize=(11.4, 5.5))
    gs = gridspec.GridSpec(1, 2, width_ratios=[1.15, 1.05], wspace=0.30)

    ax_hm = fig.add_subplot(gs[0, 0])
    piv_u = met_ec.pivot(index="sector", columns="horizon_Q", values="TheilU_vs_AR4").loc[ALL_ORDER, [1, 4, 8]]
    piv_p = met_ec.pivot(index="sector", columns="horizon_Q", values="DM_p_HLN").loc[ALL_ORDER, [1, 4, 8]]

    norm = TwoSlopeNorm(vmin=0.62, vcenter=1.0, vmax=1.22)
    im = ax_hm.imshow(piv_u.values, cmap=plt.cm.RdYlGn_r, norm=norm, aspect="auto")
    ax_hm.set_xticks([0, 1, 2])
    ax_hm.set_xticklabels(["h = 1Q\n(3 luni)", "h = 4Q\n(12 luni)", "h = 8Q\n(24 luni)"], fontsize=8.4, fontweight="bold")
    ax_hm.set_yticks(range(len(ALL_ORDER)))
    ax_hm.set_yticklabels([SECTOR_LABELS[s] for s in ALL_ORDER], fontsize=8.0)
    ax_hm.grid(False)
    for i in range(piv_u.shape[0]):
        for j in range(piv_u.shape[1]):
            u, p = piv_u.values[i, j], piv_p.values[i, j]
            stars = "**" if (u < 1.0 and p < 0.05) else ("*" if (u < 1.0 and p < 0.10) else "")
            txt_col = "white" if (u < 0.72 or u > 1.15) else DARK
            ax_hm.text(j, i, f"{u:.3f}{stars}", ha="center", va="center", fontsize=8.0, fontweight="bold", color=txt_col)
    cbar = fig.colorbar(im, ax=ax_hm, fraction=0.046, pad=0.04)
    cbar.set_label("Theil-U (ENS / AR4)", fontsize=8.0, color=DARK)
    cbar.ax.tick_params(labelsize=7.5)
    ax_hm.set_title("A. Raport Theil-U (ENS vs. AR4, ex-COVID)\n* p < 0,10  |  ** p < 0,05 (DM-HLN, câștig ENS)", fontsize=9.6, pad=8)

    gs_r = gridspec.GridSpecFromSubplotSpec(2, 1, subplot_spec=gs[0, 1], hspace=0.40)
    models = ["AR4", "BVAR", "DFM", "ENetMIDAS", "FA_GBDT", "ENS"]
    m_labels = ["AR(4)", "BVAR", "DFM", "ENet-MIDAS", "FA-GBDT", "ENS"]
    m_cols = [SLATE, STEEL, TEAL, AMBER, CRIMSON, NAVY]
    for idx_s, (sec, stitle) in enumerate([("VAB_TOTAL", "B. RMSFE — VAB Total (ex-COVID, pp YoY)"),
                                           ("IND", "C. RMSFE — Industrie B–E (ex-COVID, pp YoY)")]):
        ax = fig.add_subplot(gs_r[idx_s, 0])
        sub = met_ec[met_ec["sector"] == sec].set_index("horizon_Q")
        hs = [1, 4, 8]
        x_base = np.arange(len(hs))
        w = 0.13
        for k, (m, ml, mc) in enumerate(zip(models, m_labels, m_cols)):
            vals = [sub.loc[h, f"RMSFE_{m}"] for h in hs]
            bars = ax.bar(x_base + (k - 2.5) * w, vals, width=w * 0.92, color=mc, label=ml if idx_s == 0 else None, zorder=3)
            if m == "ENS":
                for b_rect, v in zip(bars, vals):
                    ax.text(b_rect.get_x() + b_rect.get_width() / 2.0, v + 0.12, f"{v:.2f}", ha="center", va="bottom", fontsize=6.2, fontweight="bold", color=NAVY)
        ax.set_xticks(x_base)
        ax.set_xticklabels(["h = 1Q (3M)", "h = 4Q (12M)", "h = 8Q (24M)"], fontsize=8.0)
        ax.set_ylabel("RMSFE (pp)", fontsize=8.0)
        ax.set_title(stitle, loc="left", fontsize=9.2, pad=4)
        ax.set_ylim(0, max(sub[[f"RMSFE_{m}" for m in models]].to_numpy().max() * 1.18, 1.0))
        _style_clean(ax)
        if idx_s == 0:
            ax.legend(ncol=3, loc="upper right", fontsize=6.7, columnspacing=0.9, handletextpad=0.4)

    fig.suptitle("Figura 2. Performanța backtest-ului pseudo-real-time (ex-COVID, excl. 2020Q2–2021Q2)", fontsize=11.4, fontweight="bold", color=NAVY, y=1.01)
    fig.text(0.5, -0.02, "Sursă: backtest expanding-window (39 origini totale; ex-COVID: n = 34 la h=1Q, n = 31 la h=4Q, n = 27 la h=8Q). Valori < 1,00 indică superioritatea ansamblului ENS față de AR(4).", ha="center", fontsize=7.2, color=SLATE, style="italic")
    fig.savefig(out_path, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)


def make_fig3(met_ec: pd.DataFrame, out_path: Path) -> None:
    fig = plt.figure(figsize=(11.8, 5.4))
    gs = gridspec.GridSpec(1, 2, width_ratios=[1.05, 1.05], wspace=0.45)

    ax_c = fig.add_subplot(gs[0, 0])
    champ_names = ["DFM", "BVAR", "ENetMIDAS", "FA_GBDT", "AR4"]
    champ_colors = [TEAL, STEEL, AMBER, PURPLE, "#94A3B8"]
    c_to_i = {c: i for i, c in enumerate(champ_names)}
    cmap_cat = ListedColormap(champ_colors)

    piv_ch = met_ec.pivot(index="sector", columns="horizon_Q", values="champion").loc[ALL_ORDER, [1, 4, 8]]
    Z = np.array([[c_to_i[piv_ch.values[i, j]] for j in range(3)] for i in range(piv_ch.shape[0])], dtype=float)
    ax_c.imshow(Z, cmap=cmap_cat, vmin=-0.5, vmax=4.5, aspect="auto", alpha=0.88)
    ax_c.set_xticks([0, 1, 2])
    ax_c.set_xticklabels(["h = 1Q (3M)", "h = 4Q (12M)", "h = 8Q (24M)"], fontsize=8.3, fontweight="bold")
    ax_c.set_yticks(range(len(ALL_ORDER)))
    ax_c.set_yticklabels([SECTOR_LABELS[s] for s in ALL_ORDER], fontsize=8.0)
    ax_c.grid(False)
    for x_g in np.arange(-0.5, 3.0, 1.0):
        ax_c.axvline(x_g, color="white", lw=1.4)
    for y_g in np.arange(-0.5, len(ALL_ORDER), 1.0):
        ax_c.axhline(y_g, color="white", lw=1.2)
    for i, sec in enumerate(ALL_ORDER):
        for j, h in enumerate([1, 4, 8]):
            row = met_ec[(met_ec["sector"] == sec) & (met_ec["horizon_Q"] == h)].iloc[0]
            ch = row["champion"]
            rv = row[f"RMSFE_{ch}"]
            ch_short = "ENet" if ch == "ENetMIDAS" else ch
            tcol = "white" if ch in ("DFM", "BVAR", "FA_GBDT") else DARK
            ax_c.text(j, i, f"{ch_short} ({rv:.2f})", ha="center", va="center", fontsize=7.5, fontweight="bold", color=tcol)
    handles = [Patch(facecolor=col, label=("ENet-MIDAS" if nm == "ENetMIDAS" else nm), alpha=0.88) for nm, col in zip(champ_names, champ_colors)]
    ax_c.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.10), ncol=5, fontsize=7.1, handlelength=1.1, columnspacing=0.8)
    ax_c.set_title("A. Model campion per sector × orizont (ex-COVID)\nEticheta indică Model (RMSFE în pp YoY)", fontsize=9.6, pad=8)

    ax_g = fig.add_subplot(gs[0, 1])
    diag_secs = ["VAB_TOTAL", "IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR", "B7_SRV_COM_HORECA"]
    sub4 = met_ec[met_ec["horizon_Q"] == 4].set_index("sector").loc[diag_secs]
    gain_best, gain_ens, gain_gbdt = [], [], []
    for s in diag_secs:
        ar = sub4.loc[s, "RMSFE_AR4"]
        best = min(sub4.loc[s, f"RMSFE_{m}"] for m in ["BVAR", "DFM", "ENetMIDAS", "FA_GBDT", "AR4"])
        gain_best.append(100.0 * (ar - best) / ar)
        gain_ens.append(100.0 * (ar - sub4.loc[s, "RMSFE_ENS"]) / ar)
        gain_gbdt.append(100.0 * (ar - sub4.loc[s, "RMSFE_FA_GBDT"]) / ar)
    y_pos = np.arange(len(diag_secs))[::-1]
    bh = 0.25
    ax_g.barh(y_pos + bh, gain_best, height=bh, color=TEAL, label="Cel mai bun model individual", zorder=3)
    ax_g.barh(y_pos, gain_ens, height=bh, color=NAVY, label="Ansamblu ENS (Inv-MSE)", zorder=3)
    ax_g.barh(y_pos - bh, gain_gbdt, height=bh, color=CRIMSON, alpha=0.88, label="FA-GBDT (izolat)", zorder=3)
    ax_g.axvline(0, color=DARK, lw=0.9)
    ax_g.set_yticks(y_pos)
    ax_g.set_yticklabels([SECTOR_LABELS[s] for s in diag_secs], fontsize=7.9)
    ax_g.set_xlabel("Câștig relativ RMSFE vs. AR(4) (%) — pozitiv = mai bun", fontsize=8.0)
    ax_g.set_xlim(-195, 38)
    ax_g.set_title("B. Diagnostic h = 4Q (12L): câștig vs. AR(4)\nDegradarea FA-GBDT pe Small-T în sectoare volatile", fontsize=9.6, pad=8)
    for yp, vg in zip(y_pos, gain_gbdt):
        if vg < -25:
            ax_g.text(vg - 2.5, yp - bh, f"{vg:.0f}%", va="center", ha="right", fontsize=6.6, color=CRIMSON, fontweight="bold")
    for yp, ve in zip(y_pos, gain_ens):
        if abs(ve) >= 1.5:
            off = 1.8 if ve >= 0 else -1.8
            ax_g.text(ve + off, yp, f"{ve:+.1f}%", va="center", ha=("left" if ve >= 0 else "right"), fontsize=6.2, color=NAVY, fontweight="bold")
    ax_g.legend(loc="upper center", bbox_to_anchor=(0.48, -0.11), ncol=3, fontsize=7.0, columnspacing=0.9)
    _style_clean(ax_g)

    fig.suptitle("Figura 3. Diversitatea modelelor campion și diagnosticul de stabilitate pe eșantioane mici (T = 40..75)", fontsize=11.3, fontweight="bold", color=NAVY, y=1.01)
    fig.text(0.5, -0.07, "Sursă: backtest_metrics_ex_covid.csv. Deși FA-GBDT câștigă B4_CON (h=1Q) și B3_IND_BDE (h=8Q), la h=4Q pierde sever pe SRV_TOT (-178%), Comerț/HoReCa (-77%) și Logistică (-62%).", ha="center", fontsize=7.1, color=SLATE, style="italic")
    fig.savefig(out_path, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)


def make_fig4(ds: pd.DataFrame, fc_q: pd.DataFrame, out_path: Path) -> None:
    sub_h = ds[ds["trimestru"] >= "2018Q1"].copy()
    xh = np.array([_quarter_to_float(q) for q in sub_h["trimestru"]])
    yh = sub_h["YOY_VAB_TOTAL"].values

    sub_f = fc_q[fc_q["sector"] == "VAB_TOTAL"].sort_values("orizont_Q")
    xf = np.array([_quarter_to_float(q) for q in sub_f["trimestru"]])
    yf = sub_f["yoy_reconciliat_pct"].values
    yb = sub_f["yoy_base_pct"].values
    lo = sub_f["conformal90_low_pct"].values
    hi = sub_f["conformal90_high_pct"].values

    fig, ax = plt.subplots(figsize=(10.6, 4.9))
    ax.axvspan(2020.25, 2021.50, color="#DC2626", alpha=0.08, zorder=0)
    ax.text(2020.875, -9.8, "COVID-19", ha="center", va="bottom", fontsize=6.9, color=CRIMSON, alpha=0.90, fontweight="bold")
    ax.axvspan(2026.5, 2028.7, color="#E0F2FE", alpha=0.40, zorder=0)
    ax.axvline(2026.5, color=SLATE, lw=1.1, ls="--", zorder=2)
    ax.text(2026.44, 16.9, "Origine prognoză\n(2026Q3)", ha="right", va="top", fontsize=7.0, color="#334155", fontweight="bold")

    x_conn = np.concatenate([[xh[-1]], xf])
    y_conn = np.concatenate([[yh[-1]], yf])
    lo_conn = np.concatenate([[yh[-1]], lo])
    hi_conn = np.concatenate([[yh[-1]], hi])

    ax.fill_between(x_conn, lo_conn, hi_conn, color=TEAL, alpha=0.18, label="Bandă 90% Split Conformal (ex-COVID)", zorder=1)
    ax.fill_between(x_conn, lo_conn * 0.5 + y_conn * 0.5, hi_conn * 0.5 + y_conn * 0.5, color=TEAL, alpha=0.15, zorder=1)
    ax.plot(xh, yh, color=NAVY, lw=2.1, marker="o", ms=3.2, label="Realizat (Laspeyres YoY %)", zorder=4)
    ax.plot(xf, yb, color=AMBER, lw=1.2, ls=":", marker="s", ms=2.8, label="Prognoză de bază (ne-reconciliată)", zorder=3)
    ax.plot(x_conn, y_conn, color=TEAL, lw=2.3, marker="o", ms=4.2, label="Prognoză reconciliată MinT-Shrink", zorder=5)
    ax.axhline(0, color="#475569", lw=0.85, ls="-", alpha=0.65)

    ann_specs = [
        (0, -1.8, "va_top", "26Q4 (N):\n-0,46%"),
        (1, 1.8, "va_bot", "27Q1:\n+1,15%"),
        (4, 1.8, "va_bot", "27Q4:\n+2,10%"),
        (7, 1.8, "va_bot", "28Q3:\n+2,06%"),
    ]
    for idx_f, dy, va_k, text_lbl in ann_specs:
        ax.annotate(
            text_lbl, xy=(xf[idx_f], yf[idx_f]),
            xytext=(xf[idx_f], yf[idx_f] + dy + (0.6 if dy > 0 else -0.6)),
            ha="center", va=("bottom" if va_k == "va_bot" else "top"),
            fontsize=7.1, fontweight="bold", color=NAVY,
            arrowprops=dict(arrowstyle="-", color="#64748B", lw=0.7),
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#CBD5E1", alpha=0.92),
        )

    ax.text(
        0.41, 0.05,
        "Rate anuale implicite VAB Total:\n• 2025 (realizat): +0,79%   • 2026 (3Q+Q4N): −0,44%\n• 2027 (prognoză): +1,75%   • 2028 (9L prog.): +2,07%",
        transform=ax.transAxes, ha="left", va="bottom", fontsize=7.3, color=NAVY,
        bbox=dict(boxstyle="round,pad=0.38", fc="#F8FAFC", ec="#94A3B8", lw=0.8),
    )

    ax.set_xlim(2017.85, 2028.78)
    ax.set_ylim(-10.8, 17.8)
    xticks = list(range(2018, 2029))
    ax.set_xticks(xticks)
    ax.set_xticklabels([str(t) for t in xticks], fontsize=8.1)
    ax.set_ylabel("Creștere reală YoY (%)", fontsize=9.0)
    ax.set_title("Figura 4. Fan Chart — Prognoza reconciliată MinT-Shrink pentru VAB Total România (2026Q4–2028Q3)", fontsize=11.0, pad=9)
    ax.legend(loc="upper left", fontsize=7.7, ncol=2)
    _style_clean(ax)
    fig.text(0.5, -0.02, "Sursă: forecast_reconciled_quarterly_2026Q4_2028Q3.csv. Banda exterioară reprezintă intervalul Split Conformal 90% (±2,96..4,65 pp YoY); 2026Q4 include nowcast ragged-edge.", ha="center", fontsize=7.2, color=SLATE, style="italic")
    fig.savefig(out_path, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)


def make_fig5(ds: pd.DataFrame, fc_q: pd.DataFrame, out_path: Path) -> None:
    sub_h = ds[ds["trimestru"] >= "2022Q1"].copy()
    xh = np.array([_quarter_to_float(q) for q in sub_h["trimestru"]])
    fig, axes = plt.subplots(2, 3, figsize=(11.4, 6.4), sharex=True)
    plt.subplots_adjust(hspace=0.35, wspace=0.22)
    specs = [
        ("IND", "YOY_IND", "Industrie (B–E)", STEEL),
        ("SRV_TOT", "YOY_SRV_TOT", "Servicii (G–U)", TEAL),
        ("B6_ITC", "YOY_B6_ITC", "IT&C (J62–J63, derivat)", PURPLE),
        ("B5_LOG", "YOY_B5_LOG", "Logistică (H, derivat)", AMBER),
        ("B4_CON", "YOY_B4_CON", "Construcții (F)", "#0369A1"),
        ("B1_AGR", "YOY_B1_AGR", "Agricultură (A)", GREEN_OK),
    ]
    for ax, (sec, ycol, title, col) in zip(axes.flat, specs):
        yh = sub_h[ycol].values
        sf = fc_q[fc_q["sector"] == sec].sort_values("orizont_Q")
        xf = np.array([_quarter_to_float(q) for q in sf["trimestru"]])
        yf = sf["yoy_reconciliat_pct"].values
        yb = sf["yoy_base_pct"].values
        lo = sf["conformal90_low_pct"].values
        hi = sf["conformal90_high_pct"].values
        xc = np.concatenate([[xh[-1]], xf])
        yc = np.concatenate([[yh[-1]], yf])

        ax.axvspan(2026.5, 2028.7, color="#F1F5F9", alpha=0.85, zorder=0)
        ax.axvline(2026.5, color=SLATE, lw=0.8, ls="--")
        ax.axhline(0, color="#64748B", lw=0.7, ls=":")
        ax.fill_between(xf, lo, hi, color=col, alpha=0.14, label="Bandă 90% Conformal", zorder=1)
        ax.plot(xh, yh, color=NAVY, lw=1.6, label="Realizat" if sec == "IND" else None, zorder=3)
        ax.plot(xf, yb, color="#64748B", lw=1.0, ls=":", label="Bază ne-reconciliată" if sec == "IND" else None, zorder=3)
        ax.plot(xc, yc, color=col, lw=2.0, marker="o", ms=3.0, label="Reconciliat MinT" if sec == "IND" else None, zorder=4)
        ax.text(0.97, 0.94, f"26Q4N: {yf[0]:+.1f}%\n28Q3: {yf[-1]:+.1f}%", transform=ax.transAxes, ha="right", va="top", fontsize=6.6, fontweight="bold", color=col, bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#E2E8F0", alpha=0.92))
        ax.set_title(title, loc="left", fontsize=9.3, pad=5)
        ax.set_xlim(2021.9, 2028.75)
        ax.set_xticks([2022, 2024, 2026, 2028])
        ax.tick_params(axis="both", labelsize=7.5)
        _style_clean(ax)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.945), ncol=4, fontsize=8.0, frameon=True)
    fig.suptitle("Figura 5. Traiectorii sectoriale reconciliate MinT-Shrink și benzi Split Conformal 90% (2022Q1–2028Q3)", fontsize=11.3, fontweight="bold", color=NAVY, y=0.995)
    fig.text(0.5, 0.01, "Notă: lățimea benzilor Conformal 90% pe Logistică (±29..52 pp), Construcții (±14..31 pp) și Agricultură (±19..25 pp) reflectă volatilitatea istorică reală (spike-uri 2022–2025).", ha="center", fontsize=7.1, color=SLATE, style="italic")
    fig.savefig(out_path, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)


def make_fig6(ann: pd.DataFrame, out_path: Path) -> None:
    years = [2025, 2026, 2027, 2028]
    x_labels = ["2025\n(Realizat)", "2026\n(3Q Real + Q4N)", "2027\n(Prognoză)", "2028\n(9L Prognoză)"]
    x = np.arange(len(years))

    def _get(yr: int, sec: str) -> float:
        return float(ann[(ann["an"] == yr) & (ann["sector"] == sec)]["contrib_VAB_pp"].iloc[0])

    comps = [
        ("Industrie (B–E)", [_get(y, "IND") for y in years], STEEL),
        ("IT&C (J62–J63)", [_get(y, "B6_ITC") for y in years], PURPLE),
        ("Logistică (H)", [_get(y, "B5_LOG") for y in years], AMBER),
        ("Comerț, HoReCa, Fin./B2B/Pub.", [_get(y, "B7_SRV_COM_HORECA") + _get(y, "B8_SRV_FIN_B2B_PUB") for y in years], TEAL),
        ("Construcții (F)", [_get(y, "B4_CON") for y in years], "#0284C7"),
        ("Agricultură (A)", [_get(y, "B1_AGR") for y in years], GREEN_OK),
    ]
    vab_tot = [float(ann[(ann["an"] == y) & (ann["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0]) for y in years]

    fig, ax = plt.subplots(figsize=(10.4, 5.0))
    pos_bot = np.zeros(len(years))
    neg_bot = np.zeros(len(years))
    for label, vals, col in comps:
        arr = np.asarray(vals, dtype=float)
        pos_vals = np.where(arr > 0, arr, 0.0)
        neg_vals = np.where(arr < 0, arr, 0.0)
        ax.bar(x, pos_vals, bottom=pos_bot, width=0.56, color=col, edgecolor="white", lw=0.6, label=label, zorder=3)
        ax.bar(x, neg_vals, bottom=neg_bot, width=0.56, color=col, edgecolor="white", lw=0.6, zorder=3)
        for i, v in enumerate(arr):
            if abs(v) >= 0.24:
                yc = (pos_bot[i] + v / 2.0) if v > 0 else (neg_bot[i] + v / 2.0)
                if abs(yc - vab_tot[i]) < 0.20:
                    ax.text(i + 0.30, yc, f"{v:+.2f}", ha="left", va="center", fontsize=6.8, color=col, fontweight="bold", zorder=4)
                else:
                    ax.text(i, yc, f"{v:+.2f}", ha="center", va="center", fontsize=6.7, color="white", fontweight="bold", zorder=4)
        pos_bot += pos_vals
        neg_bot += neg_vals

    ax.plot(x, vab_tot, color=NAVY, lw=2.4, marker="D", ms=7.2, mfc="white", mew=2.2, label="VAB Total (YoY %)", zorder=5)
    for i, vt in enumerate(vab_tot):
        y_anc = (max(pos_bot[i], vt) + 0.16) if vt >= 0 else (min(neg_bot[i], vt) - 0.16)
        va_m = "bottom" if vt >= 0 else "top"
        ax.annotate(
            f"{vt:+.2f}%", xy=(i, vt), xytext=(i, y_anc), ha="center", va=va_m,
            fontsize=8.5, fontweight="bold", color=NAVY,
            arrowprops=dict(arrowstyle="-", color=NAVY, lw=0.7, alpha=0.55),
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=NAVY, lw=0.8, alpha=0.96), zorder=6,
        )

    ax.axhline(0, color=DARK, lw=0.9, zorder=2)
    ax.set_xticks(x)
    ax.set_xticklabels(x_labels, fontsize=8.8, fontweight="bold")
    ax.set_xlim(-0.55, 3.62)
    ax.set_ylabel("Contribuție la creșterea VAB Total (pp) / Rată reală (%)", fontsize=8.8)
    ax.set_ylim(-2.15, 3.35)
    ax.legend(loc="upper left", ncol=3, fontsize=7.6, frameon=True)
    ax.set_title("Figura 6. Descompunerea creșterii reale anuale VAB Total pe contribuții sectoriale (2025–2028)", fontsize=11.0, pad=10)
    _style_clean(ax)
    fig.text(0.5, -0.02, "Sursă: forecast_reconciled_annual_2026_2028.csv. Reziduu anual de înlănțuire Laspeyres între VAB Total și suma contribuțiilor: 0,0004–0,0161 pp.", ha="center", fontsize=7.2, color=SLATE, style="italic")
    fig.savefig(out_path, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)


def _latest_res_dir(root: Path) -> Path:
    cands = sorted(
        p for p in root.iterdir()
        if p.is_dir()
        and re.match(r"^results_real_backtest_\d{4}-\d{2}-\d{2}$", p.name)
        and (p / "backtest_metrics_ex_covid.csv").exists()
    )
    if not cands:
        raise FileNotFoundError(f"Nu exista niciun folder results_real_backtest_YYYY-MM-DD in {root}")
    return cands[-1]


def _pick_csv(res_dir: Path, pattern: str) -> Path:
    matches = sorted(p for p in res_dir.glob(pattern) if "-Desktop-" not in p.name)
    if not matches:
        raise FileNotFoundError(f"CSV lipsa ({pattern}) in {res_dir}")
    return matches[-1]


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Genereaza 6 figuri 300 DPI din rezultatele backtest-ului real RO")
    parser.add_argument("--res-dir", type=str, default=None, help="Folder rezultate (default: cel mai recent)")
    parser.add_argument("--out-dir", type=str, default=None, help="Folder destinatie PNG (default: research_paper/figures)")
    args = parser.parse_args()

    res_dir = Path(args.res_dir) if args.res_dir else _latest_res_dir(root)
    if not res_dir.is_absolute():
        res_dir = (root / res_dir).resolve()
    dest_dir = Path(args.out_dir) if args.out_dir else (root / "research_paper" / "figures")
    if not dest_dir.is_absolute():
        dest_dir = (root / dest_dir).resolve()

    fig_dir = Path("/tmp/ro_paper_build/figures")
    fig_dir.mkdir(parents=True, exist_ok=True)
    dest_dir.mkdir(parents=True, exist_ok=True)

    ds = pd.read_csv(_pick_csv(res_dir, "ro_real_quarterly_dataset_*.csv"))
    met_ec = pd.read_csv(_pick_csv(res_dir, "backtest_metrics_ex_covid.csv"))
    fc_q = pd.read_csv(_pick_csv(res_dir, "forecast_reconciled_quarterly_*.csv"))
    ann = pd.read_csv(_pick_csv(res_dir, "forecast_reconciled_annual_*.csv"))

    jobs = [
        ("fig1_historical_yoy_regimes.png", lambda p: make_fig1(ds, p)),
        ("fig2_backtest_theil_u_heatmap.png", lambda p: make_fig2(met_ec, p)),
        ("fig3_champion_model_matrix.png", lambda p: make_fig3(met_ec, p)),
        ("fig4_reconciled_fan_chart_vab.png", lambda p: make_fig4(ds, fc_q, p)),
        ("fig5_sectoral_trajectories_6.png", lambda p: make_fig5(ds, fc_q, p)),
        ("fig6_annual_contributions_waterfall.png", lambda p: make_fig6(ann, p)),
    ]
    for fname, fn in jobs:
        out_p = fig_dir / fname
        fn(out_p)
        shutil.copy2(out_p, dest_dir / fname)
        print(f"[FIG] {fname}: {out_p.stat().st_size / 1024:.1f} KB -> {dest_dir}")


if __name__ == "__main__":
    main()
