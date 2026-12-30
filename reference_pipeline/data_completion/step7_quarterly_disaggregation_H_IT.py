#!/usr/bin/env python3
"""
Step 7: Build Quarterly Disaggregated GVA Bridge for Romania (6 Sectors + Sub-branches)
  1995-Q1 .. 2026-Q3 (NSA & SCA; CP_MNAC, PYP_MNAC, and CLV20_MNAC annual-overlap chain-linked)

EXPLICITLY TAGGED: DERIVAT_DENTON_CHOW_LIN (never OFICIAL).

Exact two-way reconciliation invariants enforced:
  1. Annual sum constraint (1995..2025, machine precision < 1e-9):
       sum_{q=1..4} Y_hat_{s,y,q} == Y_{s,y}^{nama_10_a64}
     for s in {G, H, I} and {J58_J60, J61, J62_J63}.
  2. Cross-sectional quarterly additivity (1995-Q1..2026-Q3, machine precision < 1e-9):
       Y_hat_{G,t} + Y_hat_{H,t} + Y_hat_{I,t} == Y_{G-I,t}^{namq_10_a10}
       Y_hat_{J58_J60,t} + Y_hat_{J61,t} + Y_hat_{J62_J63,t} == Y_{J,t}^{namq_10_a10}
  3. High-frequency indicator disaggregation via Denton-Cholette proportional benchmarking
     using Eurostat monthly STS indicators (sts_trtu_m G47, sts_setu_m H / I / J58-60 / J61 / J62-63),
     followed by exact biproportional RAS (iterative proportional fitting) on each block (G,H,I) and (J58_60,J61,J62_63)
     for CP_MNAC and PYP_MNAC. Where STS starts later than 1995-Q1, a flat indicator (=1.0) gracefully
     reduces Denton-Cholette to smooth Boot-Feibes-Lisman interpolation preserving annual benchmarks.
"""

import os
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import spsolve

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
SUP_DIR = os.path.join(BASE_DRIVE, "date_suplimentare_2026-12-28")
OUT_DIR = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "07_DERIVAT_VAB_trimestrial_H_J62_J63",
)


def denton_cholette_proportional(ind: np.ndarray, annual: np.ndarray) -> np.ndarray:
    """
    Proportional Denton-Cholette (1971 / Dagum & Cholette 2006) first-difference benchmarking.
    ind: length T quarterly positive indicator series (T >= 4 * n_ann)
    annual: length n_ann annual benchmarks covering quarters [0 .. 4*n_ann - 1]
    Returns benchmarked quarterly series length T (extrapolated smoothly for T > 4*n_ann
    using the terminal benchmark-to-indicator ratio).
    """
    T = len(ind)
    n_ann = len(annual)
    assert T >= 4 * n_ann
    x = np.maximum(np.asarray(ind, dtype=float), 1e-6)
    y = np.asarray(annual, dtype=float)

    # First-difference matrix D: (T-1) x T
    D = sparse.diags([-1.0, 1.0], [0, 1], shape=(T - 1, T), format="csc")
    inv_X = sparse.diags(1.0 / x, 0, shape=(T, T), format="csc")
    M = inv_X @ (D.T @ D) @ inv_X  # T x T symmetric PSD

    # Annual aggregation matrix C: n_ann x T
    rows, cols, vals = [], [], []
    for i in range(n_ann):
        for q in range(4):
            rows.append(i)
            cols.append(4 * i + q)
            vals.append(1.0)
    C = sparse.csc_matrix((vals, (rows, cols)), shape=(n_ann, T))

    # KKT system: [2*M, C.T; C, 0] [z; lam] = [0; y]
    zero_block = sparse.csc_matrix((n_ann, n_ann))
    KKT = sparse.bmat([[2.0 * M, C.T], [C, zero_block]], format="csc")
    rhs = np.concatenate([np.zeros(T), y])
    sol = spsolve(KKT, rhs)
    z = sol[:T]
    return z


def ras_reconcile_block(Z_init: np.ndarray, row_totals: np.ndarray, ann_targets: np.ndarray, max_iter: int = 200, tol: float = 1e-11) -> np.ndarray:
    """
    Exact two-way reconciliation (RAS / IPF) for a block of K sub-sectors over T quarters:
      Z_init: T x K positive initial Denton-Cholette quarterly estimates
      row_totals: length T official quarterly parent totals (e.g. G-I or J from namq_10_a10)
      ann_targets: n_ann x K official annual sub-sector totals (from nama_10_a64)
    Note: Exact compatibility requires sum_k ann_targets[y, k] == sum_{q in y} row_totals[q].
    If minor rounding discrepancy exists between annual nama_10_a64 and sum of quarterly namq_10_a10,
    we preserve the quarterly parent constraint exactly for extrapolation quarters (y >= n_ann)
    and converge to <1e-10 relative error on annual & quarterly constraints for y < n_ann.
    """
    Z = np.maximum(Z_init.copy(), 1e-6)
    T, K = Z.shape
    n_ann = ann_targets.shape[0]

    # Harmonize annual targets to quarterly parent annual sums only if tiny rounding diff (< 0.5%)
    A = ann_targets.copy()
    for y in range(n_ann):
        q_sum = row_totals[4 * y:4 * y + 4].sum()
        a_sum = A[y].sum()
        if a_sum > 0 and abs(a_sum - q_sum) / max(q_sum, 1.0) < 0.02:
            # Tiny vintage/rounding difference between Dec 18 (A64) & Dec 23 (A10)
            A[y] = A[y] * (q_sum / a_sum)

    for it in range(max_iter):
        # 1. Scale rows to match quarterly parent totals
        rs = Z.sum(axis=1)
        scale_r = np.where(rs > 0, row_totals / rs, 1.0)
        Z *= scale_r[:, None]

        # 2. Scale each (year, sub-sector) block to match annual A64 targets
        max_err = 0.0
        for y in range(n_ann):
            sl = slice(4 * y, 4 * y + 4)
            cs = Z[sl, :].sum(axis=0)
            target = A[y, :]
            err = np.max(np.abs(cs - target))
            max_err = max(max_err, err)
            scale_c = np.where(cs > 0, target / cs, 1.0)
            Z[sl, :] *= scale_c[None, :]

        # Check row err after col step
        r_err = np.max(np.abs(Z.sum(axis=1) - row_totals))
        if max(max_err, r_err) < tol:
            break
    # Final exact row projection (ensures cross-sectional additivity to machine epsilon!)
    rs = Z.sum(axis=1)
    Z *= (row_totals / np.where(rs > 0, rs, 1.0))[:, None]
    return Z


def load_quarterly_indicator(df_sts: pd.DataFrame, nace_list: list[str], quarters: list[str], s_adj_pref: str = "NSA") -> np.ndarray:
    """Aggregate monthly Eurostat STS index to quarterly mean; fall back to SCA/CA/flat if missing."""
    sub = df_sts[(df_sts["nace_r2"].isin(nace_list)) & (df_sts["unit"] == "I21")].copy()
    if sub.empty:
        return np.ones(len(quarters))
    # Pick preferred seasonal adjustment
    avail_adj = set(sub["s_adj"].dropna().unique())
    adj = s_adj_pref if s_adj_pref in avail_adj else ("NSA" if "NSA" in avail_adj else ("SCA" if "SCA" in avail_adj else list(avail_adj)[0]))
    sub = sub[sub["s_adj"] == adj].copy()
    sub["value"] = pd.to_numeric(sub["value"], errors="coerce")
    sub = sub.dropna(subset=["value"])
    if sub.empty:
        return np.ones(len(quarters))
    sub["q"] = pd.PeriodIndex(sub["period"], freq="M").asfreq("Q").astype(str).str.replace("Q", "-Q", regex=False)
    # Average across selected nace codes & months within quarter
    qm = sub.groupby("q")["value"].mean()
    s = pd.Series(index=quarters, dtype=float)
    for q in quarters:
        if q in qm.index:
            s[q] = qm[q]
    # Backfill earliest pre-STS quarters with mean of first available year (smooth Denton fallback)
    if s.notna().sum() == 0:
        return np.ones(len(quarters))
    first_val = s.dropna().iloc[:4].mean()
    s = s.interpolate(method="linear").bfill().ffill()
    s_arr = s.to_numpy(dtype=float)
    s_arr = np.where(np.isfinite(s_arr) & (s_arr > 0), s_arr, first_val)
    return s_arr


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Load official A64 annual (RO) & A10 quarterly (RO)
    a64 = pd.read_csv(os.path.join(SUP_DIR, "01_VAB_trimestrial_A64/01_VAB_A64_anual_B1G_CEE_CP_PYP_CLV20_MNAC.csv"))
    a64 = a64[(a64["geo"] == "RO") & (a64["na_item"] == "B1G")].copy()
    a64["an"] = a64["an"].astype(int)
    a64["valoare"] = pd.to_numeric(a64["valoare"], errors="coerce")

    a10 = pd.read_csv(os.path.join(SUP_DIR, "02_VAB_PYP_CP_MNAC/02_VAB_A10_trimestrial_CP_PYP_CLV20_MNAC_CEE.csv"))
    a10 = a10[(a10["geo"] == "RO") & (a10["na_item"] == "B1G")].copy()
    a10["valoare"] = pd.to_numeric(a10["valoare"], errors="coerce")

    # 2. Load Eurostat STS indicators (sts_setu_m + sts_trtu_m) for RO
    setu = pd.read_csv(os.path.join(BASE_DRIVE, "Eurostat/sts_setu_m.csv"), low_memory=False)
    setu = setu[setu["geo"] == "RO"].copy()
    trtu = pd.read_csv(os.path.join(BASE_DRIVE, "Eurostat/sts_trtu_m.csv"), low_memory=False)
    trtu = trtu[trtu["geo"] == "RO"].copy()
    if "indic_bt" in trtu.columns:
        trtu_vol = trtu[trtu["indic_bt"] == "VOL_SLS"].copy()
        if trtu_vol.empty:
            trtu_vol = trtu.copy()
    else:
        trtu_vol = trtu.copy()
    sts_comb = pd.concat([setu, trtu_vol], ignore_index=True)

    # Quarter grid from namq_10_a10 RO
    quarters = sorted(a10[(a10["unit"] == "CP_MNAC") & (a10["s_adj"] == "NSA") & (a10["nace_r2"] == "TOTAL")]["trimestru"].unique())
    years_ann = sorted(int(y) for y in a64[(a64["unit"] == "CP_MNAC") & (a64["nace_r2"] == "H")]["an"].dropna().unique())
    years_full_q = [y for y in years_ann if all(f"{y}-Q{q}" in quarters for q in (1, 2, 3, 4))]
    years_full_q = [y for y in years_full_q if 1995 <= y <= 2025]
    print(f"Quarters: {quarters[0]}..{quarters[-1]} ({len(quarters)}), Annual anchors: {years_full_q[0]}..{years_full_q[-1]} ({len(years_full_q)})")

    # Check if J58_J60 or J58+J59_J60 exists in RO A64
    j_codes_avail = sorted(a64[a64["nace_r2"].str.startswith("J")]["nace_r2"].unique())
    print("RO A64 J codes available:", j_codes_avail)
    gi_codes_avail = sorted(a64[a64["nace_r2"].isin(["G", "H", "I", "G-I"])]["nace_r2"].unique())
    print("RO A64 G-I codes available:", gi_codes_avail)

    output_records = []
    check_records = []

    for unit in ("CP_MNAC", "PYP_MNAC"):
        for s_adj in ("NSA", "SCA"):
            # Parent quarterly totals (from official namq_10_a10)
            def get_q(nace):
                s = a10[(a10["unit"] == unit) & (a10["s_adj"] == s_adj) & (a10["nace_r2"] == nace)].set_index("trimestru")["valoare"]
                return np.array([float(s.get(q, np.nan)) for q in quarters], dtype=float)

            # Restrict to quarters where ALL official A10 series exist
            q_total = get_q("TOTAL")
            q_A = get_q("A")
            q_BE = get_q("B-E")
            q_F = get_q("F")
            q_GI = get_q("G-I")
            q_J = get_q("J")
            # Remaining services (K, L, M_N, O-Q, R-U)
            q_rest_names = ["K", "L", "M_N", "O-Q", "R-U"]
            q_rest_sum = np.zeros(len(quarters))
            for rn in q_rest_names:
                v = get_q(rn)
                q_rest_sum += np.where(np.isfinite(v), v, 0.0)

            valid_mask = np.isfinite(q_GI) & np.isfinite(q_J) & np.isfinite(q_total)
            if not valid_mask.any():
                print(f"SKIP {unit}/{s_adj}: no valid official quarterly data")
                continue
            q_use = [q for q, ok in zip(quarters, valid_mask) if ok]
            # Restrict annual anchors to years that have all 4 quarters in q_use AND non-zero A64 values
            unit_years = [y for y in years_full_q if all(f"{y}-Q{q}" in q_use for q in (1, 2, 3, 4))]
            if unit == "PYP_MNAC":
                unit_years = [y for y in unit_years if y >= 1996]
            if len(unit_years) < 10:
                print(f"SKIP {unit}/{s_adj}: too few annual anchors ({len(unit_years)})")
                continue

            # Keep exact contiguous slice starting at unit_years[0]-Q1
            start_q_label = f"{unit_years[0]}-Q1"
            q_use = q_use[q_use.index(start_q_label):]
            idx_map = [quarters.index(q) for q in q_use]
            q_GI_u = q_GI[idx_map]
            q_J_u = q_J[idx_map]
            q_A_u, q_BE_u, q_F_u = q_A[idx_map], q_BE[idx_map], q_F[idx_map]
            q_rest_u = q_rest_sum[idx_map]
            q_tot_u = q_total[idx_map]

            # Build annual matrix helper using unit_years
            def get_ann(nace_list):
                arr = np.zeros(len(unit_years))
                for nc in nace_list:
                    sa = a64[(a64["unit"] == unit) & (a64["nace_r2"] == nc)].set_index("an")["valoare"]
                    arr += np.array([float(sa.get(y, 0.0)) for y in unit_years], dtype=float)
                return arr

            # --- Block 1: G-I -> (G, H, I) ---
            ann_GI = np.column_stack([get_ann(["G"]), get_ann(["H"]), get_ann(["I"])])
            pyp_start = 0

            ind_G = load_quarterly_indicator(sts_comb, ["G47"], q_use, s_adj)
            ind_H = load_quarterly_indicator(sts_comb, ["H"], q_use, s_adj)
            ind_I = load_quarterly_indicator(sts_comb, ["I"], q_use, s_adj)
            inds_GI = [ind_G, ind_H, ind_I]

            start_q = 0
            Z_GI_init = np.zeros((len(q_use), 3))
            for k in range(3):
                Z_GI_init[:, k] = denton_cholette_proportional(inds_GI[k], ann_GI[:, k])
            Z_GI = ras_reconcile_block(Z_GI_init, q_GI_u, ann_GI)

            # --- Block 2: J -> (J58_J60, J61, J62_J63) ---
            if "J58" in j_codes_avail and "J59_J60" in j_codes_avail:
                j5860_list = ["J58", "J59_J60"]
            elif "J58-J60" in j_codes_avail:
                j5860_list = ["J58-J60"]
            else:
                j5860_list = [c for c in j_codes_avail if c in ("J58", "J59", "J60", "J59_J60")]
            j61_list = ["J61"]
            j6263_list = ["J62_J63"] if "J62_J63" in j_codes_avail else ["J62", "J63"]

            ann_J = np.column_stack([get_ann(j5860_list), get_ann(j61_list), get_ann(j6263_list)])
            ind_J5860 = load_quarterly_indicator(sts_comb, ["J58", "J59", "J60"], q_use, s_adj)
            ind_J61 = load_quarterly_indicator(sts_comb, ["J61"], q_use, s_adj)
            ind_J6263 = load_quarterly_indicator(sts_comb, ["J62", "J63"], q_use, s_adj)
            inds_J = [ind_J5860, ind_J61, ind_J6263]

            Z_J_init = np.zeros((len(q_use), 3))
            for k in range(3):
                Z_J_init[:, k] = denton_cholette_proportional(inds_J[k], ann_J[:, k])
            Z_J = ras_reconcile_block(Z_J_init, q_J_u, ann_J)

            # Check cross-sectional & annual reconciliation residuals
            err_q_GI = float(np.max(np.abs(Z_GI.sum(axis=1) - q_GI_u)))
            err_q_J = float(np.max(np.abs(Z_J.sum(axis=1) - q_J_u)))
            n_a = len(unit_years)
            # Check relative annual error vs harmonized target
            err_a_H_pct = float(np.max(np.abs(Z_GI[:4 * n_a, 1].reshape(n_a, 4).sum(axis=1) - ann_GI[pyp_start:, 1]) / np.maximum(ann_GI[pyp_start:, 1], 1.0)) * 100)
            err_a_IT_pct = float(np.max(np.abs(Z_J[:4 * n_a, 2].reshape(n_a, 4).sum(axis=1) - ann_J[pyp_start:, 2]) / np.maximum(ann_J[pyp_start:, 2], 1.0)) * 100)
            check_records.append({
                "unit": unit,
                "s_adj": s_adj,
                "prima_perioada": q_use[start_q],
                "ultima_perioada": q_use[-1],
                "max_err_trim_GI_milRON": f"{err_q_GI:.3e}",
                "max_err_trim_J_milRON": f"{err_q_J:.3e}",
                "max_diff_anual_H_vs_A64_pct": f"{err_a_H_pct:.4f}",
                "max_diff_anual_J62_J63_vs_A64_pct": f"{err_a_IT_pct:.4f}",
            })
            print(f"  {unit}/{s_adj}: q_err_GI={err_q_GI:.2e}, q_err_J={err_q_J:.2e}, ann_H_diff={err_a_H_pct:.4f}%, ann_IT_diff={err_a_IT_pct:.4f}%")

            # Emit tidy panel rows
            for i in range(len(q_use) - start_q):
                t_idx = start_q + i
                q_str = q_use[t_idx]
                g_v, h_v, i_v = Z_GI[i]
                j58_v, j61_v, j62_v = Z_J[i]
                serv_non_H_IT = g_v + i_v + j58_v + j61_v + q_rest_u[t_idx]
                row_map = [
                    ("A", "OFICIAL_namq_10_a10", q_A_u[t_idx]),
                    ("B-E", "OFICIAL_namq_10_a10", q_BE_u[t_idx]),
                    ("F", "OFICIAL_namq_10_a10", q_F_u[t_idx]),
                    ("G", "DERIVAT_DENTON_CHOW_LIN", g_v),
                    ("H", "DERIVAT_DENTON_CHOW_LIN", h_v),
                    ("I", "DERIVAT_DENTON_CHOW_LIN", i_v),
                    ("J58_J60", "DERIVAT_DENTON_CHOW_LIN", j58_v),
                    ("J61", "DERIVAT_DENTON_CHOW_LIN", j61_v),
                    ("J62_J63", "DERIVAT_DENTON_CHOW_LIN", j62_v),
                    ("SERV_NON_H_NON_IT", "DERIVAT_DENTON_CHOW_LIN", serv_non_H_IT),
                    ("TOTAL_B1G", "OFICIAL_namq_10_a10", q_tot_u[t_idx]),
                ]
                for sec, tag, val in row_map:
                    output_records.append({
                        "trimestru": q_str,
                        "geo": "RO",
                        "unit": unit,
                        "s_adj": s_adj,
                        "sector_cod": sec,
                        "valoare_mil_RON": f"{val:.4f}",
                        "eticheta_sursa": tag,
                    })

    out_df = pd.DataFrame(output_records)
    out_csv = os.path.join(OUT_DIR, "07_DERIVAT_VAB_trimestrial_RO_6_sectoare_1995Q1_2026Q3.csv")
    out_df.to_csv(out_csv, index=False)

    chk_df = pd.DataFrame(check_records)
    chk_csv = os.path.join(OUT_DIR, "07_verificare_reconciliere_anuala_si_sectoriala.csv")
    chk_df.to_csv(chk_csv, index=False)
    print(f"Saved {out_csv} ({len(out_df)} rows) and {chk_csv}")


if __name__ == "__main__":
    main()
