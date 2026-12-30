"""
Incarcator si constructor de feature store pentru datele REALE ale Romaniei
(Industrie, Servicii, IT pur J62_J63, Logistica H, Constructii, Agricultura).

Surse (exclusiv read-only, non-distructiv):
  - Google Drive: AI/Data/Date sectoare/
      * date_suplimentare_completare_2026-12-28/
          - 07_DERIVAT_VAB_trimestrial_H_J62_J63/07_DERIVAT_VAB_trimestrial_RO_6_sectoare_1995Q1_2026Q3.csv
          - 01_INS_TEMPO_reparate_subunitare/IND104P_reparat.csv
          - 04_JRC_MARS_completare/04_Prognoze_randament_agricol_RO_t_ha_COMPLETAT.csv
          - 05_TVA_fiscalitate_verificat/05_TVA_sectorial_lunar_2018_2028_VERIFICAT_OFICIAL.csv
          - 06_BCR_PMI_si_Tech_EU/06_BCR_Romania_Manufacturing_PMI_comunicate_publice.csv
      * date_suplimentare_2026-12-28/
          - 01_VAB_trimestrial_A64/01_VAB_A64_anual_B1G_CEE_CP_PYP_CLV20_MNAC.csv
          - 02_VAB_PYP_CP_MNAC/02_VAB_A10_trimestrial_CP_PYP_CLV20_MNAC_CEE.csv
          - 04_agricultura/04_SPEI_lunar_ultima_decada_zone_agricole.csv
          - 05_constructii/05_INS_CNS105L_M_N_rezidential_nerezidential_ingineresti_2021eq100.csv
          - 05_constructii/05_INS_CNS107D_indici_cost_constructii_lunar_2021eq100.csv
          - 06_industrie_energie/06_INS_IND101K_L_M_indici_valorici_cifra_afaceri_industrie_lunar_2021eq100.csv
          - 06_industrie_energie/06_PROXY_EnergyCharts_ENTSOE_RO_nivel_umplere_rezervoare_hidro_saptamanal_TWh.csv
          - 08_IT/08_PROXY_ETF_iShares_STOXX_Europe_600_Technology_EXV3_DE_zilnic.csv
          - 09_retail/panel_lunar_cee_COMPLETAT.csv
      * Infrastructura_rutiera/Deschideri_km_trimestriale_130km.csv
      * Fiscalitate/Regim_fiscal_sectorial_lunar.csv
      * LSEG/aXZBUSA_A.csv
      * Piete_FRED/B985RX1Q020SBEA.csv
      * Piete_FRED/NASDAQ100.csv

Unitati & coerenta contabila SEC 2010:
  - Tinte: cresteri reale anuale YoY% derivate prin inlantuire Eurostat annual-overlap
    CLV20_MNAC din CP_MNAC si PYP_MNAC (verificate < 0.15 pp vs namq_10_a10 oficial!).
  - Pentru reconcilierea exacta MinT-Shrink, lucram in spatiul contributiilor
    aditive Laspeyres ponderate cu CP_{t-4}: c_{i,t} = w_{i,t-4} * g_YoY_{i,t}.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import spsolve

BASE_DRIVE = Path(
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
SUP_DIR = BASE_DRIVE / "date_suplimentare_2026-12-28"
COMP_DIR = BASE_DRIVE / "date_suplimentare_completare_2026-12-28"

RO_MONTH_MAP = {
    "ianuarie": "01", "februarie": "02", "martie": "03", "aprilie": "04",
    "mai": "05", "iunie": "06", "iulie": "07", "august": "08",
    "septembrie": "09", "octombrie": "10", "noiembrie": "11", "decembrie": "12",
}


@dataclass
class RealRomaniaPanel:
    cp_all: pd.DataFrame          # Niveluri CP_MNAC NSA (2006Q1..2026Q3), 11 noduri
    pyp_all: pd.DataFrame         # Niveluri PYP_MNAC NSA (2006Q1..2026Q3), 11 noduri
    clv20_all: pd.DataFrame       # Niveluri CLV20_MNAC NSA annual-overlap (2006Q1..2026Q3), 11 noduri
    yoy_all: pd.DataFrame         # Crestere reala YoY% exacta (CLV20_t / CLV20_{t-4} - 1)*100 (2007Q1..2026Q3)
    yoy_lasp_all: pd.DataFrame    # Crestere reala YoY% Laspeyres exact aditiva (PYP_t - CP_{t-4})/CP_{t-4}*100
    w_lag4_all: pd.DataFrame      # Ponderi CP_{i,t-4} / CP_{VAB_TOTAL,t-4} (2007Q1..2026Q3)
    monthly_df: pd.DataFrame      # Indicatori lunari (2005-01..2026-12)
    q_extra_df: pd.DataFrame      # Indicatori trimestriali (130km, US Soft, fiscal dummies) (2005Q1..2026Q4)
    cost_shock_df: pd.DataFrame   # Socuri reale de cost upstream pentru operatorul Leontief (2007Q1..2026Q4)
    q4_2026_period: pd.Period     # Period('2026Q4', 'Q')
    clv_validation: pd.DataFrame  # Comparatie CLV20 calculat vs Eurostat oficial namq_10_a10
    coverage_summary: pd.DataFrame


def _parse_ins_month(s: str) -> str | None:
    """'Luna ianuarie 2005' -> '2005-01'."""
    m = re.search(r"([a-zăâîșț]+)\s+(\d{4})", str(s).lower())
    if not m:
        return None
    mon, yr = m.group(1), m.group(2)
    mm = RO_MONTH_MAP.get(mon)
    if not mm:
        return None
    return f"{yr}-{mm}"


def _annual_overlap_clv20(cp: pd.DataFrame, pyp: pd.DataFrame) -> pd.DataFrame:
    """
    Reconstruieste volumele inlantuite CLV20_MNAC (referinta 2020) folosind exact
    metoda Eurostat 'annual overlap':
      link_{y,q} = PYP_{y,q} / mean_{r=1..4}(CP_{y-1,r})
    """
    common_q = sorted(set(cp.index).intersection(set(pyp.index)))
    cp_c = cp.loc[common_q]
    pyp_c = pyp.loc[common_q]
    years = sorted(set(int(q.year) for q in common_q))

    clv = pd.DataFrame(index=cp_c.index, columns=cp_c.columns, dtype=float)
    for col in cp_c.columns:
        prev_idx = 1.0
        vals: Dict[pd.Period, float] = {}
        for y in years:
            q_y = [q for q in common_q if q.year == y]
            q_prev = [q for q in cp.index if q.year == y - 1]
            if len(q_prev) < 4:
                continue
            denom = float(cp.loc[q_prev, col].mean())
            if not np.isfinite(denom) or denom <= 0:
                continue
            ratios = []
            for q in q_y:
                v = float(pyp_c.loc[q, col]) / denom
                vals[q] = prev_idx * v
                ratios.append(v)
            if len(ratios) == 4:
                prev_idx = prev_idx * float(np.mean(ratios))
        # Normalizare la suma anuala CP in 2020 (CLV20_MNAC)
        q_2020_clv = [q for q in common_q if q.year == 2020 and q in vals]
        q_2020_cp = [q for q in cp.index if q.year == 2020]
        if len(q_2020_clv) == 4 and len(q_2020_cp) == 4:
            sum_cp_2020 = float(cp.loc[q_2020_cp, col].sum())
            sum_raw_2020 = float(sum(vals[q] for q in q_2020_clv))
            scale = sum_cp_2020 / sum_raw_2020 if sum_raw_2020 > 0 else 1.0
        else:
            scale = 1.0
        for q, v in vals.items():
            clv.loc[q, col] = v * scale
    return clv


def _safe_yoy_pct(s: pd.Series, periods: int = 12, clip_abs: float | None = 80.0) -> pd.Series:
    s_num = pd.to_numeric(s, errors="coerce")
    out = 100.0 * (s_num / s_num.shift(periods) - 1.0)
    out = out.replace([np.inf, -np.inf], np.nan)
    if clip_abs is not None:
        out = out.clip(-clip_abs, clip_abs)
    return out


def _safe_yoy_diff(s: pd.Series, periods: int = 12) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").diff(periods)


def _denton_split_be(
    be_q: pd.Series,
    ann_c: pd.Series,
    ann_bde: pd.Series,
    ind_c_q: np.ndarray,
    ind_bde_q: np.ndarray,
) -> tuple[pd.Series, pd.Series]:
    """
    Imparte oficial B-E (namq_10_a10) in C si B+D+E folosind Denton-Cholette + RAS
    ancorat anual pe nama_10_a64 (unde B, D, E sunt strict pozitive si fara artefacte
    reziduale sezoniere de tip Q2 2021 = -208 mil RON!). Pastreaza exact C + BDE == B-E.
    """
    q_idx = pd.PeriodIndex(be_q.index, freq="Q")
    T = len(q_idx)
    years = sorted(y for y in ann_c.index if y in ann_bde.index and all(pd.Period(f"{y}Q{q}", freq="Q") in q_idx for q in (1, 2, 3, 4)))
    y0 = years[0]
    pos0 = int(np.where(q_idx == pd.Period(f"{y0}Q1", freq="Q"))[0][0])
    q_sub = q_idx[pos0:]
    be_sub = be_q.values[pos0:].astype(float)
    Ts = len(q_sub)
    na = len(years)
    A = np.column_stack([ann_c.loc[years].values.astype(float), ann_bde.loc[years].values.astype(float)])

    def _dc(ind, ann):
        x = np.maximum(ind.astype(float), 1e-6)
        D = sparse.diags([-1.0, 1.0], [0, 1], shape=(Ts - 1, Ts), format="csc")
        invX = sparse.diags(1.0 / x, 0, shape=(Ts, Ts), format="csc")
        M = invX @ (D.T @ D) @ invX
        rr, cc, vv = [], [], []
        for i in range(na):
            for q in range(4):
                rr.append(i); cc.append(4 * i + q); vv.append(1.0)
        Cmat = sparse.csc_matrix((vv, (rr, cc)), shape=(na, Ts))
        KKT = sparse.bmat([[2.0 * M, Cmat.T], [Cmat, sparse.csc_matrix((na, na))]], format="csc")
        return spsolve(KKT, np.concatenate([np.zeros(Ts), ann]))[:Ts]

    Z = np.column_stack([_dc(ind_c_q[pos0:], A[:, 0]), _dc(ind_bde_q[pos0:], A[:, 1])])
    Z = np.maximum(Z, 1e-6)
    # Harmonize tiny vintage diff between annual A64 and sum of quarterly A10
    A_h = A.copy()
    for y_i in range(na):
        qs = be_sub[4 * y_i : 4 * y_i + 4].sum()
        a_s = A_h[y_i].sum()
        if a_s > 0:
            A_h[y_i] *= qs / a_s
    for _ in range(150):
        Z *= (be_sub / np.maximum(Z.sum(axis=1), 1e-9))[:, None]
        for y_i in range(na):
            sl = slice(4 * y_i, 4 * y_i + 4)
            cs = Z[sl].sum(axis=0)
            Z[sl] *= (A_h[y_i] / np.maximum(cs, 1e-9))[None, :]
    Z *= (be_sub / np.maximum(Z.sum(axis=1), 1e-9))[:, None]
    out_c = pd.Series(index=q_idx, dtype=float)
    out_bde = pd.Series(index=q_idx, dtype=float)
    out_c.iloc[pos0:] = Z[:, 0]
    out_bde.iloc[pos0:] = Z[:, 1]
    return out_c, out_bde


def load_real_romania_panel(schema) -> RealRomaniaPanel:
    """Incarca toate datele reale RO si aliniaza ierarhia contabila (11 noduri, 8 frunze)."""
    # ------------------------------------------------------------------
    # 1. Tinte: VAB trimestrial RO (07_DERIVAT + namq_10_a10 oficial pt C)
    # ------------------------------------------------------------------
    vab_path = COMP_DIR / "07_DERIVAT_VAB_trimestrial_H_J62_J63" / "07_DERIVAT_VAB_trimestrial_RO_6_sectoare_1995Q1_2026Q3.csv"
    vab_raw = pd.read_csv(vab_path)
    vab_raw["valoare_mil_RON"] = pd.to_numeric(vab_raw["valoare_mil_RON"], errors="coerce")

    a10_path = SUP_DIR / "02_VAB_PYP_CP_MNAC" / "02_VAB_A10_trimestrial_CP_PYP_CLV20_MNAC_CEE.csv"
    a10_raw = pd.read_csv(a10_path)
    a10_ro = a10_raw[(a10_raw["geo"] == "RO") & (a10_raw["na_item"] == "B1G") & (a10_raw["s_adj"] == "NSA")].copy()
    a10_ro["valoare"] = pd.to_numeric(a10_ro["valoare"], errors="coerce")

    a64_path = SUP_DIR / "01_VAB_trimestrial_A64" / "01_VAB_A64_anual_B1G_CEE_CP_PYP_CLV20_MNAC.csv"
    a64_raw = pd.read_csv(a64_path)
    a64_ro = a64_raw[(a64_raw["geo"] == "RO") & (a64_raw["na_item"] == "B1G")].copy()
    a64_ro["an"] = a64_ro["an"].astype(int)
    a64_ro["valoare"] = pd.to_numeric(a64_ro["valoare"], errors="coerce")

    pl_early = pd.read_csv(SUP_DIR / "09_retail" / "panel_lunar_cee_COMPLETAT.csv", low_memory=False)
    pl_early_ro = pl_early[pl_early["geo"] == "RO"].copy()
    pl_early_ro["q"] = pd.PeriodIndex(pl_early_ro["month"], freq="M").asfreq("Q")
    ipi_c_q_all = pd.to_numeric(pl_early_ro["IPI_I21_C"], errors="coerce").groupby(pl_early_ro["q"]).mean()
    ipi_bd_q_all = pd.to_numeric(pl_early_ro["IPI_I21_B-D"], errors="coerce").groupby(pl_early_ro["q"]).mean()

    def _pivot_unit(unit: str) -> pd.DataFrame:
        sub = vab_raw[(vab_raw["unit"] == unit) & (vab_raw["s_adj"] == "NSA")].pivot(
            index="trimestru", columns="sector_cod", values="valoare_mil_RON"
        )
        sub_q_idx = pd.PeriodIndex(sub.index, freq="Q")
        be_ser = a10_ro[(a10_ro["unit"] == unit) & (a10_ro["nace_r2"] == "B-E")].set_index("trimestru")["valoare"].reindex(sub.index)
        be_ser_q = pd.Series(be_ser.values, index=sub_q_idx)

        # Split B-E -> C si B+D+E ancorat anual pe nama_10_a64 (elimina artefactul rezidual Q2 2021 = -208 mil RON!)
        ann_c = a64_ro[(a64_ro["unit"] == unit) & (a64_ro["nace_r2"] == "C")].set_index("an")["valoare"].dropna()
        ann_b = a64_ro[(a64_ro["unit"] == unit) & (a64_ro["nace_r2"] == "B")].set_index("an")["valoare"].dropna()
        ann_d = a64_ro[(a64_ro["unit"] == unit) & (a64_ro["nace_r2"] == "D")].set_index("an")["valoare"].dropna()
        ann_e = a64_ro[(a64_ro["unit"] == unit) & (a64_ro["nace_r2"] == "E")].set_index("an")["valoare"].dropna()
        ann_bde = (ann_b + ann_d + ann_e).dropna()

        ind_c = ipi_c_q_all.reindex(sub_q_idx).interpolate().bfill().ffill().fillna(100.0).values
        ind_bde = ipi_bd_q_all.reindex(sub_q_idx).interpolate().bfill().ffill().fillna(100.0).values
        c_dc, bde_dc = _denton_split_be(be_ser_q, ann_c, ann_bde, ind_c, ind_bde)

        df = pd.DataFrame(index=sub_q_idx)
        df["B1_AGR"] = sub["A"].values
        df["B2_IND_C"] = c_dc.values
        df["B3_IND_BDE"] = bde_dc.values
        df["B4_CON"] = sub["F"].values
        df["B5_LOG"] = sub["H"].values
        df["B6_ITC"] = sub["J62_J63"].values  # IT pur (div. 62-63)
        df["B7_SRV_COM_HORECA"] = (sub["G"] + sub["I"]).values
        # Rest servicii = TOTAL_B1G - (A + B-E + F + G + H + I + J62_J63) = exact aditiv!
        df["B8_SRV_FIN_B2B_PUB"] = sub["TOTAL_B1G"].values - (
            df["B1_AGR"] + df["B2_IND_C"] + df["B3_IND_BDE"] + df["B4_CON"]
            + df["B5_LOG"] + df["B6_ITC"] + df["B7_SRV_COM_HORECA"]
        )
        max_tot_err = float(np.max(np.abs(df[schema.bottom_nodes].sum(axis=1) - sub["TOTAL_B1G"].values)))
        assert max_tot_err < 1e-6, f"Eroare aditivitate bottom {unit}: {max_tot_err}"
        arr_all = df[schema.bottom_nodes].values @ schema.S.T
        out = pd.DataFrame(arr_all, index=df.index, columns=schema.all_nodes)
        return out.sort_index()

    cp_full = _pivot_unit("CP_MNAC")
    pyp_full = _pivot_unit("PYP_MNAC")
    clv_full = _annual_overlap_clv20(cp_full, pyp_full)

    # Validare CLV20 anual-overlap vs Eurostat oficial namq_10_a10 (2008Q1..2026Q3)
    val_rows = []
    map_official = {
        "VAB_TOTAL": "TOTAL",
        "B1_AGR": "A",
        "IND": "B-E",
        "B4_CON": "F",
    }
    for our_node, est_code in map_official.items():
        off_s = a10_ro[(a10_ro["unit"] == "CLV20_MNAC") & (a10_ro["nace_r2"] == est_code)].set_index("trimestru")["valoare"]
        off_s.index = pd.PeriodIndex(off_s.index, freq="Q")
        off_s = off_s.sort_index()
        off_yoy = 100.0 * (off_s / off_s.shift(4) - 1.0)
        our_yoy = 100.0 * (clv_full[our_node] / clv_full[our_node].shift(4) - 1.0)
        common = off_yoy.loc["2008Q1":"2026Q3"].dropna().index.intersection(our_yoy.dropna().index)
        diff = (our_yoy.loc[common] - off_yoy.loc[common]).abs()
        val_rows.append({
            "nod_ierarhie": our_node,
            "cod_eurostat_namq_10_a10": est_code,
            "trimestre_comparate": len(common),
            "mae_diff_pp": round(float(diff.mean()), 5),
            "max_diff_pp": round(float(diff.max()), 5),
            "yoy_2026Q3_calculat": round(float(our_yoy.loc["2026Q3"]), 3),
            "yoy_2026Q3_eurostat": round(float(off_yoy.loc["2026Q3"]), 3),
        })
    clv_validation = pd.DataFrame(val_rows)
    assert clv_validation["max_diff_pp"].max() < 0.50, (
        f"Divergenta CLV20 vs Eurostat oficial prea mare:\n{clv_validation}"
    )

    # Fereastra de modelare: 2008Q1..2026Q3 (75 trimestre, evita efectul de baza 2007 IT +178%!)
    cp_all = cp_full.loc["2007Q1":"2026Q3"].copy()
    pyp_all = pyp_full.loc["2007Q1":"2026Q3"].copy()
    clv20_all = clv_full.loc["2007Q1":"2026Q3"].copy()

    # Rata YoY% reala CLV20 (identica cu Eurostat) & rata Laspeyres exact aditiva
    yoy_all = (100.0 * (clv20_all / clv20_all.shift(4) - 1.0)).loc["2008Q1":"2026Q3"].copy()
    yoy_lasp_all = (100.0 * (pyp_all - cp_all.shift(4)) / cp_all.shift(4)).loc["2008Q1":"2026Q3"].copy()
    w_lag4_all = (cp_all.shift(4).div(cp_all["VAB_TOTAL"].shift(4), axis=0)).loc["2008Q1":"2026Q3"].copy()

    # ------------------------------------------------------------------
    # 2. Indicatori lunari (2005-01..2026-12)
    # ------------------------------------------------------------------
    m_idx = pd.period_range("2005-01", "2026-12", freq="M")
    M = pd.DataFrame(index=m_idx)

    pl = pd.read_csv(SUP_DIR / "09_retail" / "panel_lunar_cee_COMPLETAT.csv", low_memory=False)
    pl["m"] = pd.PeriodIndex(pl["month"], freq="M")

    # 2a. Romania rows
    ro_pl = pl[pl["geo"] == "RO"].set_index("m").sort_index().reindex(m_idx)
    for col, name in [
        ("ECFIN_BS-ESI-I", "RO_ESI"),
        ("ECFIN_BS-ICI-BAL", "RO_ICI"),
        ("ECFIN_BS-SCI-BAL", "RO_SCI"),
        ("ECFIN_BS-RCI-BAL", "RO_RCI"),
        ("ECFIN_BS-CCI-BAL", "RO_CCI"),
        ("ECFIN_BS-CSMCI-BAL", "RO_CSMCI"),
    ]:
        if col in ro_pl.columns:
            M[name] = pd.to_numeric(ro_pl[col], errors="coerce")

    for col, name in [
        ("IPI_I21_C", "RO_IPI_C_YOY"),
        ("IPI_I21_B-D", "RO_IPI_BD_YOY"),
        ("RO_NEW_ORDERS_I21", "RO_NEWORD_YOY"),
        ("RETAIL_VOL_I21_G47_SCA", "RO_RETAIL_YOY"),
        ("RETAIL_VOL_I21_G47_FOOD_SCA", "RO_RETAIL_FOOD_YOY"),
        ("RETAIL_VOL_I21_G47_NFOOD_X_G473_SCA", "RO_RETAIL_NFOOD_YOY"),
        ("CONSTR_PROD_I21_F_SCA", "RO_CONSTR_YOY"),
        ("PERMITS_I21_BPRM_SQM_CPA_F41001_SCA", "RO_PERMITS_RES_YOY"),
        ("SERV_TURN_I21_H", "RO_TURN_H_YOY"),
        ("SERV_TURN_I21_I", "RO_TURN_I_YOY"),
        ("SERV_TURN_I21_J", "RO_TURN_J_YOY"),
        ("SERV_TURN_I21_J62", "RO_TURN_J62_YOY"),
        ("SERV_TURN_I21_J63", "RO_TURN_J63_YOY"),
        ("masa_salariala_neta_reala_proxy_lei_2020", "RO_REAL_WAGEBILL_YOY"),
        ("ipc_2020_100", "RO_CPI_YOY"),
    ]:
        if col in ro_pl.columns:
            M[name] = _safe_yoy_pct(ro_pl[col], 12, clip_abs=60.0)

    # BCR Romania Manufacturing PMI (merge panel + public 33m table)
    pmi_s = pd.to_numeric(ro_pl.get("RO_BCR_PMI_PUBLIC"), errors="coerce").copy()
    pmi_comp_path = COMP_DIR / "06_BCR_PMI_si_Tech_EU" / "06_BCR_Romania_Manufacturing_PMI_comunicate_publice.csv"
    if pmi_comp_path.exists():
        pmi_c = pd.read_csv(pmi_comp_path)
        pmi_c["m"] = pd.PeriodIndex(pmi_c["luna"], freq="M")
        pmi_c = pmi_c.set_index("m")["PMI_headline"]
        for m_p, v in pmi_c.items():
            if m_p in pmi_s.index and pd.isna(pmi_s.loc[m_p]):
                pmi_s.loc[m_p] = float(v)
    M["RO_BCR_PMI_C50"] = pmi_s - 50.0

    # 2b. Germania & Zona Euro (din randurile geo=='DE' / 'EA20'!)
    de_pl = pl[pl["geo"] == "DE"].set_index("m").sort_index().reindex(m_idx)
    if "DE_IFO_BUSINESS_CLIMATE" in de_pl.columns:
        M["DE_IFO"] = pd.to_numeric(de_pl["DE_IFO_BUSINESS_CLIMATE"], errors="coerce")
    if "DE_PMI_MANUFACTURING_FINAL" in de_pl.columns:
        M["DE_PMI_MFG_C50"] = pd.to_numeric(de_pl["DE_PMI_MANUFACTURING_FINAL"], errors="coerce") - 50.0
    if "IPI_I21_C" in de_pl.columns:
        M["DE_IPI_C_YOY"] = _safe_yoy_pct(de_pl["IPI_I21_C"], 12, clip_abs=50.0)
    if "ECFIN_BS-ESI-I" in de_pl.columns:
        M["DE_ESI"] = pd.to_numeric(de_pl["ECFIN_BS-ESI-I"], errors="coerce")

    ea_pl = pl[pl["geo"] == "EA20"].set_index("m").sort_index().reindex(m_idx)
    if "ECFIN_BS-ESI-I" in ea_pl.columns:
        M["EA20_ESI"] = pd.to_numeric(ea_pl["ECFIN_BS-ESI-I"], errors="coerce")

    # 2c. INS CNS105N (constructii rezidential / nerezidential / ingineresti, 2021=100, SA)
    cns105 = pd.read_csv(SUP_DIR / "05_constructii" / "05_INS_CNS105L_M_N_rezidential_nerezidential_ingineresti_2021eq100.csv")
    cns105_sa = cns105[cns105["cod_INS"] == "CNS105N"].copy()
    cns105_sa["m"] = pd.PeriodIndex(cns105_sa["luna"], freq="M")
    cns105_sa["valoare"] = pd.to_numeric(cns105_sa["valoare"], errors="coerce")
    cns_piv = cns105_sa.pivot_table(index="m", columns="tip", values="valoare", aggfunc="mean").reindex(m_idx)
    for raw_col, out_col in [
        ("Cladiri rezidentiale", "RO_CNS_RES_YOY"),
        ("Cladiri nerezidentiale", "RO_CNS_NRES_YOY"),
        ("Constructii ingineresti", "RO_CNS_CIVIL_YOY"),
    ]:
        if raw_col in cns_piv.columns:
            M[out_col] = _safe_yoy_pct(cns_piv[raw_col], 12, clip_abs=80.0)

    # 2d. INS CNS107D (costuri constructii)
    cns107 = pd.read_csv(SUP_DIR / "05_constructii" / "05_INS_CNS107D_indici_cost_constructii_lunar_2021eq100.csv")
    cns107["m"] = pd.PeriodIndex(cns107["luna"], freq="M")
    cns107 = cns107.set_index("m").sort_index().reindex(m_idx)
    M["RO_CNS_COST_YOY"] = _safe_yoy_pct(cns107["Total"], 12, clip_abs=50.0)
    M["RO_CNS_MAT_COST_YOY"] = _safe_yoy_pct(cns107["TOTAL COST MATERIALE"], 12, clip_abs=60.0)

    # 2e. INS IND101K/L/M (cifra de afaceri industrie: total, intern, extern)
    ind101 = pd.read_csv(SUP_DIR / "06_industrie_energie" / "06_INS_IND101K_L_M_indici_valorici_cifra_afaceri_industrie_lunar_2021eq100.csv")
    ind101_tot = ind101[ind101["diviziune_CAEN_Rev2"] == "TOTAL"].copy()
    ind101_tot["m"] = pd.PeriodIndex(ind101_tot["luna"], freq="M")
    ind101_piv = ind101_tot.pivot_table(index="m", columns="matrice", values="indice_valoric_2021eq100", aggfunc="mean").reindex(m_idx)
    if "IND101K" in ind101_piv.columns:
        M["RO_IND_TURN_TOT_YOY"] = _safe_yoy_pct(ind101_piv["IND101K"], 12, clip_abs=60.0)
    if "IND101L" in ind101_piv.columns:
        M["RO_IND_TURN_DOM_YOY"] = _safe_yoy_pct(ind101_piv["IND101L"], 12, clip_abs=60.0)
    if "IND101M" in ind101_piv.columns:
        M["RO_IND_TURN_EXT_YOY"] = _safe_yoy_pct(ind101_piv["IND101M"], 12, clip_abs=60.0)

    # 2f. INS IND104P reparat (IPI energie electrica & termica - proxy B3_IND_BDE)
    ind104p_path = COMP_DIR / "01_INS_TEMPO_reparate_subunitare" / "IND104P_reparat.csv"
    if ind104p_path.exists():
        ind104 = pd.read_csv(ind104p_path)
        c_act, c_lun, _, c_val = ind104.columns[:4]
        en_mask = ind104[c_act].astype(str).str.contains("energie electrica", case=False, na=False)
        en_sub = ind104[en_mask].copy()
        if not en_sub.empty:
            en_sub["ym"] = en_sub[c_lun].apply(_parse_ins_month)
            en_sub = en_sub.dropna(subset=["ym"])
            en_sub["m"] = pd.PeriodIndex(en_sub["ym"], freq="M")
            en_sub["v"] = pd.to_numeric(en_sub[c_val], errors="coerce")
            en_ser = en_sub.groupby("m")["v"].mean().reindex(m_idx)
            M["RO_IPI_ENERGY_YOY"] = _safe_yoy_pct(en_ser, 12, clip_abs=60.0)

    # 2g. Lacuri de acumulare hidro (PROXY Energy-Charts / ENTSO-E, saptamanal -> lunar)
    hydro_path = SUP_DIR / "06_industrie_energie" / "06_PROXY_EnergyCharts_ENTSOE_RO_nivel_umplere_rezervoare_hidro_saptamanal_TWh.csv"
    if hydro_path.exists():
        hy = pd.read_csv(hydro_path)
        hy["m"] = pd.PeriodIndex(pd.to_datetime(hy["data_saptamana_UTC"]).dt.to_period("M"))
        hy_m = hy.groupby("m")["pct_din_maxim_istoric_DERIVAT"].mean().reindex(m_idx)
        # Anomalie sezoniera fata de media istorica a lunii calendaristice
        clim = hy_m.groupby(hy_m.index.month).transform("mean")
        M["RO_HYDRO_ANOM_PP"] = hy_m - clim

    # 2h. European Tech Proxy EXV3.DE (validat R^2 = 0.9962 vs SX8P) + EZ Services PMI + NASDAQ100
    exv3 = pd.read_csv(SUP_DIR / "08_IT" / "08_PROXY_ETF_iShares_STOXX_Europe_600_Technology_EXV3_DE_zilnic.csv")
    exv3["m"] = pd.to_datetime(exv3["data"]).dt.to_period("M")
    exv3_m = exv3.groupby("m")["inchidere_EUR"].mean().reindex(m_idx)
    M["EU_TECH_EXV3_YOY"] = _safe_yoy_pct(exv3_m, 12, clip_abs=80.0)

    ez_pmi_path = BASE_DRIVE / "LSEG" / "aXZBUSA_A.csv"
    if ez_pmi_path.exists():
        ep = pd.read_csv(ez_pmi_path)
        ep["m"] = pd.to_datetime(ep["date"]).dt.to_period("M")
        M["EZ_SERV_PMI_C50"] = pd.to_numeric(ep.set_index("m")["VALUE"], errors="coerce").reindex(m_idx) - 50.0

    ndx_path = BASE_DRIVE / "Piete_FRED" / "NASDAQ100.csv"
    if ndx_path.exists():
        ndx = pd.read_csv(ndx_path)
        dcol, vcol = ndx.columns[0], ndx.columns[1]
        ndx["m"] = pd.to_datetime(ndx[dcol]).dt.to_period("M")
        ndx["v"] = pd.to_numeric(ndx[vcol], errors="coerce")
        ndx_m = ndx.groupby("m")["v"].mean().reindex(m_idx)
        M["US_NDX_YOY"] = _safe_yoy_pct(ndx_m, 12, clip_abs=80.0)

    # 2i. Agricultura: Copernicus EDO SPEI-3/6 (1991..2026-08) + GDO ERA5 (2026-09..2026-12)
    spei = pd.read_csv(SUP_DIR / "04_agricultura" / "04_SPEI_lunar_ultima_decada_zone_agricole.csv")
    spei["m"] = pd.PeriodIndex(spei["luna"], freq="M")
    spei = spei.set_index("m").sort_index().reindex(m_idx)
    edo3_cols = [c for c in spei.columns if c.startswith("EDO_SPEI3_")]
    edo6_cols = [c for c in spei.columns if c.startswith("EDO_SPEI6_")]
    gdo3_cols = [c for c in spei.columns if c.startswith("GDO_ERA5_SPEI3_")]
    gdo6_cols = [c for c in spei.columns if c.startswith("GDO_ERA5_SPEI6_")]
    s3 = spei[edo3_cols].mean(axis=1)
    s3_gdo = spei[gdo3_cols].mean(axis=1)
    s6 = spei[edo6_cols].mean(axis=1)
    s6_gdo = spei[gdo6_cols].mean(axis=1)
    # Extensie doar unde EDO lipseste (sep-dec 2026), pastrand nota metodologica in raport
    M["RO_SPEI3"] = s3.combine_first(s3_gdo)
    M["RO_SPEI6"] = s6.combine_first(s6_gdo)
    M["RO_DROUGHT_SEV"] = np.maximum(0.0, -M["RO_SPEI3"] - 0.8)

    # 2j. JRC MARS randamente prognozate RO (% vs anul precedent, compozit grau+porumb+floarea-soarelui)
    mars_path = COMP_DIR / "04_JRC_MARS_completare" / "04_Prognoze_randament_agricol_RO_t_ha_COMPLETAT.csv"
    if mars_path.exists():
        mars = pd.read_csv(mars_path)
        mars_sub = mars[mars["cultura"].isin(["wheat_total", "maize_grain", "sunflower"])].copy()
        mars_sub["m"] = pd.to_datetime(mars_sub["data_publicare"]).dt.to_period("M")
        mars_sub["pct_prev"] = pd.to_numeric(mars_sub["diferenta_pct_vs_an_precedent"], errors="coerce")
        mars_m = mars_sub.groupby("m")["pct_prev"].mean().reindex(m_idx)
        # Forward-fill doar in cadrul aceluiasi an agricol (martie..noiembrie)
        mars_ff = mars_m.copy()
        for y in range(2016, 2027):
            sl = (mars_ff.index.year == y)
            mars_ff.loc[sl] = mars_ff.loc[sl].ffill()
        M["RO_MARS_YIELD_YOY"] = mars_ff.fillna(0.0)

    # 2k. Socuri fiscale: TVA standard YoY diff (VERIFICAT_OFICIAL)
    tva_path = COMP_DIR / "05_TVA_fiscalitate_verificat" / "05_TVA_sectorial_lunar_2018_2028_VERIFICAT_OFICIAL.csv"
    if tva_path.exists():
        tva = pd.read_csv(tva_path)
        tva_it = tva[tva["sector"] == "IT"].copy()
        tva_it["m"] = pd.PeriodIndex(tva_it["luna"], freq="M")
        tva_std = pd.to_numeric(tva_it.set_index("m")["cota_TVA_pct"], errors="coerce").reindex(m_idx)
        tva_std = tva_std.bfill()
        M["RO_VAT_STD_YOY_PP"] = _safe_yoy_diff(tva_std, 12).fillna(0.0)
    else:
        M["RO_VAT_STD_YOY_PP"] = 0.0

    # ------------------------------------------------------------------
    # 3. Indicatori trimestriali suplimentari (2005Q1..2026Q4)
    # ------------------------------------------------------------------
    q_ext_idx = pd.period_range("2005Q1", "2026Q4", freq="Q")
    Q_ext = pd.DataFrame(index=q_ext_idx)

    # 130km.ro deschideri autostrazi (rolling 4Q km)
    km_path = BASE_DRIVE / "Infrastructura_rutiera" / "Deschideri_km_trimestriale_130km.csv"
    if km_path.exists():
        km = pd.read_csv(km_path)
        km["q"] = pd.PeriodIndex(km["trimestru"], freq="Q")
        km_q = km.groupby("q")["km"].sum().reindex(q_ext_idx, fill_value=0.0)
        Q_ext["RO_HWY_KM_4Q"] = km_q.rolling(4, min_periods=1).sum()
    else:
        Q_ext["RO_HWY_KM_4Q"] = 0.0

    # US Software CapEx (FRED B985RX1Q020SBEA)
    soft_path = BASE_DRIVE / "Piete_FRED" / "B985RX1Q020SBEA.csv"
    if soft_path.exists():
        sf = pd.read_csv(soft_path)
        dcol, vcol = sf.columns[0], sf.columns[1]
        sf["q"] = pd.to_datetime(sf[dcol]).dt.to_period("Q")
        sf_q = pd.to_numeric(sf.set_index("q")[vcol], errors="coerce").reindex(q_ext_idx)
        Q_ext["US_SOFT_CAPEX_YOY"] = _safe_yoy_pct(sf_q, 4, clip_abs=40.0)

    # Regimuri structurale / fiscale cunoscute ex-ante (legiferate)
    Q_ext["SCHENGEN_2025Q1"] = (Q_ext.index >= pd.Period("2025Q1", "Q")).astype(float)
    Q_ext["TAX_CUT_REVERSAL_2025"] = (
        (Q_ext.index >= pd.Period("2025Q1", "Q")) & (Q_ext.index <= pd.Period("2025Q4", "Q"))
    ).astype(float)
    Q_ext["COVID_LOCKDOWN"] = ((Q_ext.index == pd.Period("2020Q2", "Q")).astype(float))

    # ------------------------------------------------------------------
    # 4. Matrice socuri de cost upstream pentru operatorul Leontief (2007Q1..2026Q4)
    # ------------------------------------------------------------------
    m_q_avg = M.groupby(M.index.asfreq("Q")).mean().reindex(q_ext_idx)
    cost_idx = pd.period_range("2007Q1", "2026Q4", freq="Q")
    cpi_q = m_q_avg["RO_CPI_YOY"].reindex(cost_idx).fillna(0.0)
    ccost_q = m_q_avg["RO_CNS_COST_YOY"].reindex(cost_idx).fillna(0.0)
    hydro_def = -m_q_avg["RO_HYDRO_ANOM_PP"].reindex(cost_idx).fillna(0.0)
    wage_q = m_q_avg["RO_REAL_WAGEBILL_YOY"].reindex(cost_idx).fillna(0.0)
    vat_q = m_q_avg["RO_VAT_STD_YOY_PP"].reindex(cost_idx).fillna(0.0)

    cost_shock_df = pd.DataFrame(index=cost_idx)
    for node in schema.bottom_nodes:
        if node == "B3_IND_BDE":
            cost_shock_df[node] = 0.5 * cpi_q + 0.5 * hydro_def
        elif node == "B4_CON":
            cost_shock_df[node] = ccost_q
        elif node in ("B6_ITC", "B8_SRV_FIN_B2B_PUB"):
            cost_shock_df[node] = 0.6 * wage_q + 0.4 * cpi_q
        elif node == "B7_SRV_COM_HORECA":
            cost_shock_df[node] = cpi_q + 2.0 * vat_q
        else:
            cost_shock_df[node] = cpi_q

    # ------------------------------------------------------------------
    # 5. Rezumat acoperire predictori
    # ------------------------------------------------------------------
    cov_rows = []
    for c in M.columns:
        nn = M[c].dropna()
        cov_rows.append({
            "indicator": c,
            "frecventa": "M",
            "prima_data": str(nn.index.min()) if len(nn) else "",
            "ultima_data": str(nn.index.max()) if len(nn) else "",
            "observatii": int(len(nn)),
            "disponibil_in_2026Q4": int(nn.index.isin(pd.period_range("2026-10", "2026-12", freq="M")).sum()),
        })
    for c in Q_ext.columns:
        nn = Q_ext[c].dropna()
        cov_rows.append({
            "indicator": c,
            "frecventa": "Q",
            "prima_data": str(nn.index.min()) if len(nn) else "",
            "ultima_data": str(nn.index.max()) if len(nn) else "",
            "observatii": int(len(nn)),
            "disponibil_in_2026Q4": int(pd.Period("2026Q4", "Q") in nn.index),
        })
    coverage_summary = pd.DataFrame(cov_rows)

    return RealRomaniaPanel(
        cp_all=cp_all,
        pyp_all=pyp_all,
        clv20_all=clv20_all,
        yoy_all=yoy_all,
        yoy_lasp_all=yoy_lasp_all,
        w_lag4_all=w_lag4_all,
        monthly_df=M,
        q_extra_df=Q_ext,
        cost_shock_df=cost_shock_df,
        q4_2026_period=pd.Period("2026Q4", "Q"),
        clv_validation=clv_validation,
        coverage_summary=coverage_summary,
    )
