"""
Pipeline Python de referinta pentru prognoza sectoriala pe termen scurt (12-24 luni)
a economiei Romaniei: Industrie, Servicii, IT, Logistica, Constructii, Agricultura.

Implementeaza end-to-end:
  1. Validarea schemei ierarhice (11 noduri, 8 frunze) din config/ro_sectoral_schema.json
  2. Operatorul Input-Output Leontief (spillover-uri downstream demand si upstream cost)
  3. Aliniere cu frecventa mixta (lunar -> trimestrial U-MIDAS & Beta-MIDAS)
  4. Pilonul econometric: MinnesotaBVAR (conjugat NIW) si DynamicFactorForecaster (SVD + VAR)
  5. Pilonul ML / hibrid: StructuredElasticNetMIDAS si FactorAugmentedGBDT (2 trepte)
  6. Combinare dependenta de orizont (Inverse-MSE Shrinkage) + Split Conformal Prediction
  7. Reconciliere contabila ierarhica MinT-Shrink (Ledoit-Wolf) pe niveluri PYP
  8. Evaluare pseudo-real-time expanding-window cu testul Diebold-Mariano (corectie HLN)

Dependente: exclusiv biblioteca standard + numpy, scipy, pandas, scikit-learn.
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.covariance import LedoitWolf
from sklearn.decomposition import PCA
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNetCV, RidgeCV
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=ConvergenceWarning)


# ---------------------------------------------------------------------------
# 1. Schema si utilitare contabile
# ---------------------------------------------------------------------------

@dataclass
class SectoralSchema:
    all_nodes: List[str]
    bottom_nodes: List[str]
    target_6_sectors: Dict[str, str]
    S: np.ndarray
    A: np.ndarray
    shares_pct: Dict[str, float]


def load_sectoral_schema(schema_path: Path) -> SectoralSchema:
    """Incarca si valideaza schema ierarhica si matricea tehnica Leontief."""
    with schema_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    all_nodes = raw["hierarchy"]["all_nodes"]
    bottom_nodes = raw["hierarchy"]["bottom_nodes"]
    target_6 = raw["hierarchy"]["target_6_sectors_mapping"]
    S = np.asarray(raw["hierarchy"]["summing_matrix_S"], dtype=float)
    A = np.asarray(raw["leontief_technical_matrix_A"]["matrix"], dtype=float)

    if S.shape != (len(all_nodes), len(bottom_nodes)):
        raise ValueError(f"Dimensiune invalida pentru S: {S.shape}")
    if A.shape != (len(bottom_nodes), len(bottom_nodes)):
        raise ValueError(f"Dimensiune invalida pentru A: {A.shape}")

    shares_pct = {
        node: float(raw["nodes_metadata"][node]["approx_gva_share_pct"])
        for node in bottom_nodes
    }
    return SectoralSchema(
        all_nodes=all_nodes,
        bottom_nodes=bottom_nodes,
        target_6_sectors=target_6,
        S=S,
        A=A,
        shares_pct=shares_pct,
    )


# ---------------------------------------------------------------------------
# 2. Operatorul de spillover Input-Output Leontief
# ---------------------------------------------------------------------------

class LeontiefSpilloverBuilder:
    """Calculeaza inversa Leontief L = (I - A)^(-1) si feature-uri cauzale de retea."""

    def __init__(self, A: np.ndarray, sector_names: List[str]) -> None:
        self.sector_names = sector_names
        n = A.shape[0]
        self.L = np.linalg.inv(np.eye(n) - A)
        L_off = self.L.copy()
        np.fill_diagonal(L_off, 0.0)

        row_sums = np.where(L_off.sum(axis=1, keepdims=True) > 0, L_off.sum(axis=1, keepdims=True), 1.0)
        col_sums = np.where(L_off.sum(axis=0, keepdims=True) > 0, L_off.sum(axis=0, keepdims=True), 1.0)

        self.W_downstream = L_off / row_sums
        self.W_upstream = (L_off / col_sums).T

    def build_features(
        self,
        growth_bottom_df: pd.DataFrame,
        cost_shock_df: pd.DataFrame,
    ) -> pd.DataFrame:
        """Construieste predictori de cerere downstream si cost upstream (cu lag 1 trimestru)."""
        g = growth_bottom_df[self.sector_names].values
        c = cost_shock_df[self.sector_names].values

        s_down = g @ self.W_downstream.T
        s_up = c @ self.W_upstream.T

        out = {}
        for i, name in enumerate(self.sector_names):
            out[f"sp_down_{name}"] = s_down[:, i]
            out[f"sp_up_{name}"] = s_up[:, i]
        return pd.DataFrame(out, index=growth_bottom_df.index).shift(1)


# ---------------------------------------------------------------------------
# 3. Aliniere cu frecventa mixta (lunar -> trimestrial U-MIDAS / Beta-MIDAS)
# ---------------------------------------------------------------------------

class MixedFrequencyAligner:
    """Aliniaza indicatori lunari (inclusiv ragged-edge) la frecventa trimestriala."""

    @staticmethod
    def beta_weights(K: int, theta1: float = 1.0, theta2: float = 2.0) -> np.ndarray:
        """Ponderi polinomiale Beta normalizate pentru K+1 lag-uri lunare."""
        u = (np.arange(K + 1) + 1.0) / (K + 2.0)
        w = stats.beta.pdf(u, theta1, theta2)
        return w / w.sum()

    @classmethod
    def to_quarterly_features(
        cls,
        monthly_df: pd.DataFrame,
        quarterly_index: pd.PeriodIndex,
        use_beta_midas: bool = True,
    ) -> pd.DataFrame:
        """Extrage feature-uri skip-sampled (M1, M2, M3) si Beta-MIDAS (K=5) fara leakage."""
        w_beta = cls.beta_weights(5, theta1=1.2, theta2=2.4)
        rows: Dict[str, List[float]] = {f"{col}_m3": [] for col in monthly_df.columns}
        for col in monthly_df.columns:
            rows[f"{col}_m2"] = []
            rows[f"{col}_m1"] = []
            if use_beta_midas:
                rows[f"{col}_bmidas"] = []

        for q in quarterly_index:
            m_end = q.asfreq("M", how="end")
            idx_vals = [m_end - k for k in range(6)]
            for col in monthly_df.columns:
                vals = []
                for m in idx_vals:
                    if m in monthly_df.index and pd.notna(monthly_df.loc[m, col]):
                        vals.append(float(monthly_df.loc[m, col]))
                    else:
                        vals.append(np.nan)
                arr = np.asarray(vals, dtype=float)
                rows[f"{col}_m3"].append(arr[0])
                rows[f"{col}_m2"].append(arr[1])
                rows[f"{col}_m1"].append(arr[2])
                if use_beta_midas:
                    mask = ~np.isnan(arr)
                    if mask.any():
                        w_eff = w_beta[mask]
                        rows[f"{col}_bmidas"].append(float(np.dot(arr[mask], w_eff / w_eff.sum())))
                    else:
                        rows[f"{col}_bmidas"].append(np.nan)

        return pd.DataFrame(rows, index=quarterly_index)


# ---------------------------------------------------------------------------
# 4. Pilonul Econometric: Minnesota BVAR & Dynamic Factor Model
# ---------------------------------------------------------------------------

class MinnesotaBVAR:
    """VAR Bayesian cu prior Minnesota/Litterman estimat prin observatii dummy."""

    def __init__(
        self,
        lags: int = 2,
        lam1: float = 0.25,
        lam2: float = 0.50,
        lam3: float = 1.50,
        prior_mean_ar1: float = 0.0,
    ) -> None:
        self.lags = lags
        self.lam1 = lam1
        self.lam2 = lam2
        self.lam3 = lam3
        self.prior_mean_ar1 = prior_mean_ar1
        self.B_: np.ndarray | None = None
        self.n_vars_: int = 0

    def fit(self, Y: np.ndarray) -> "MinnesotaBVAR":
        T, n = Y.shape
        self.n_vars_ = n
        p = self.lags

        # Scalele reziduale univariate AR(1) pentru standardizarea priorului
        sigmas = np.zeros(n)
        for i in range(n):
            yi = Y[1:, i]
            xi = np.column_stack([np.ones(T - 1), Y[:-1, i]])
            beta_i, *_ = np.linalg.lstsq(xi, yi, rcond=None)
            resid_i = yi - xi @ beta_i
            sigmas[i] = max(float(np.std(resid_i, ddof=2)), 1e-4)

        # Matricele de regresie VAR: X = [1, Y_{t-1}, ..., Y_{t-p}]
        Y_dep = Y[p:, :]
        X = np.ones((T - p, 1 + n * p))
        for lag in range(1, p + 1):
            X[:, 1 + (lag - 1) * n : 1 + lag * n] = Y[p - lag : T - lag, :]

        # Estimare Ridge pe fiecare ecuatie cu matricea de precizie Minnesota exacta
        k = X.shape[1]
        B = np.zeros((k, n))
        for i in range(n):
            prior_mean = np.zeros(k)
            prior_mean[1 + i] = self.prior_mean_ar1

            prior_var = np.zeros(k)
            prior_var[0] = (100.0 * sigmas[i]) ** 2  # intercept slab informativ
            for lag in range(1, p + 1):
                decay = lag ** (2.0 * self.lam3)
                for j in range(n):
                    idx = 1 + (lag - 1) * n + j
                    if i == j:
                        prior_var[idx] = (self.lam1 ** 2) / decay
                    else:
                        prior_var[idx] = (
                            (self.lam1 ** 2) * (self.lam2 ** 2) / decay
                        ) * ((sigmas[i] / sigmas[j]) ** 2)

            inv_V0 = np.diag((sigmas[i] ** 2) / np.maximum(prior_var, 1e-12))
            XtX = X.T @ X
            Xty = X.T @ Y_dep[:, i]
            B[:, i] = np.linalg.solve(XtX + inv_V0, Xty + inv_V0 @ prior_mean)

        self.B_ = B
        return self

    def forecast(self, Y_hist: np.ndarray, horizon: int) -> np.ndarray:
        """Prognoza iterativa multi-pas (horizon x n_vars)."""
        assert self.B_ is not None
        p = self.lags
        n = self.n_vars_
        buf = Y_hist[-p:, :].copy()
        preds = np.zeros((horizon, n))

        for h in range(horizon):
            x_t = np.ones(1 + n * p)
            for lag in range(1, p + 1):
                x_t[1 + (lag - 1) * n : 1 + lag * n] = buf[-lag, :]
            y_next = x_t @ self.B_
            preds[h, :] = y_next
            buf = np.vstack([buf[1:], y_next])
        return preds


class DynamicFactorForecaster:
    """Factori comuni PCA/SVD + tranzitie VAR(1) + ecuatie punte pe fiecare serie tinta."""

    def __init__(self, n_factors: int = 3) -> None:
        self.n_factors = n_factors
        self.scaler_ = StandardScaler()
        self.pca_ = PCA(n_components=n_factors)
        self.factor_var_ = MinnesotaBVAR(lags=1, lam1=0.35, lam2=0.60, lam3=1.0)
        self.bridges_: List[RidgeCV] = []
        self.F_hist_: np.ndarray | None = None

    def fit(self, X_macro: np.ndarray, Y_target: np.ndarray) -> "DynamicFactorForecaster":
        X_clean = np.nan_to_num(X_macro, nan=0.0)
        X_std = self.scaler_.fit_transform(X_clean)
        n_comp = min(self.n_factors, X_std.shape[1], max(1, X_std.shape[0] - 2))
        self.pca_ = PCA(n_components=n_comp)
        F = self.pca_.fit_transform(X_std)
        self.F_hist_ = F
        self.factor_var_.fit(F)

        self.bridges_ = []
        for i in range(Y_target.shape[1]):
            y_dep = Y_target[1:, i]
            X_br = np.column_stack([F[1:, :], Y_target[:-1, i]])
            reg = RidgeCV(alphas=np.logspace(-1, 3, 15))
            reg.fit(X_br, y_dep)
            self.bridges_.append(reg)
        return self

    def forecast(self, Y_last: np.ndarray, horizon: int) -> np.ndarray:
        assert self.F_hist_ is not None
        F_fut = self.factor_var_.forecast(self.F_hist_, horizon)
        n_targets = len(self.bridges_)
        preds = np.zeros((horizon, n_targets))
        y_curr = Y_last.copy()

        for h in range(horizon):
            for i in range(n_targets):
                x_br = np.hstack([F_fut[h, :], y_curr[i]]).reshape(1, -1)
                preds[h, i] = float(self.bridges_[i].predict(x_br)[0])
            y_curr = preds[h, :].copy()
        return preds


# ---------------------------------------------------------------------------
# 5. Pilonul ML / Hibrid: ElasticNet-MIDAS & Factor-Augmented GBDT
# ---------------------------------------------------------------------------

class StructuredElasticNetMIDAS:
    """Model direct multi-orizont cu penalizare combinata L1 + L2 (proxy sg-LASSO)."""

    def __init__(self) -> None:
        self.scaler_ = StandardScaler()
        self.model_: ElasticNetCV | None = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "StructuredElasticNetMIDAS":
        X_std = self.scaler_.fit_transform(np.nan_to_num(X, nan=0.0))
        self.model_ = ElasticNetCV(
            l1_ratio=[0.2, 0.5, 0.8],
            alphas=np.logspace(-2.5, 0.5, 10),
            cv=3,
            max_iter=2000,
            tol=1e-3,
            random_state=42,
        )
        self.model_.fit(X_std, y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        assert self.model_ is not None
        X_std = self.scaler_.transform(np.nan_to_num(X, nan=0.0))
        return self.model_.predict(X_std)


class FactorAugmentedGBDT:
    """
    Arhitectura hibrida recomandata pentru orizontul 12-24 luni (FA-GBDT):
      Treapta 1: componenta liniara regularizata (RidgeCV) pentru trend & extrapolare
      Treapta 2: GBDT regularizat (GradientBoostingRegressor pe Small-T sau
                 HistGradientBoostingRegressor pe paneluri mari) pe reziduul OOF.
    """

    def __init__(self, eta: float = 0.65, random_state: int = 42) -> None:
        self.eta = eta
        self.random_state = random_state
        self.scaler_lin_ = StandardScaler()
        self.lin_model_: RidgeCV | None = None
        self.nl_model_: GradientBoostingRegressor | HistGradientBoostingRegressor | None = None

    def fit(self, X_lin: np.ndarray, X_nl: np.ndarray, y: np.ndarray) -> "FactorAugmentedGBDT":
        X_lin_s = self.scaler_lin_.fit_transform(np.nan_to_num(X_lin, nan=0.0))
        self.lin_model_ = RidgeCV(alphas=np.logspace(-1, 3.5, 20))
        self.lin_model_.fit(X_lin_s, y)

        # Reziduuri pseudo-out-of-fold pe blocuri temporale (fara random shuffle!)
        n = len(y)
        resid_oof = np.zeros(n)
        min_train = max(12, n // 3)
        alphas_lin = np.logspace(-1, 3.5, 10)
        step = max(1, (n - min_train) // 8)
        for t in range(min_train, n, step):
            t_end = min(n, t + step)
            tmp_lin = RidgeCV(alphas=alphas_lin)
            tmp_lin.fit(X_lin_s[:t], y[:t])
            resid_oof[t:t_end] = y[t:t_end] - tmp_lin.predict(X_lin_s[t:t_end])

        X_nl_c = np.nan_to_num(X_nl[min_train:], nan=0.0)
        y_res = resid_oof[min_train:]

        if len(y_res) >= 12 and np.std(y_res) > 1e-6:
            min_leaf = max(6, min(12, len(y_res) // 5))
            if len(y_res) < 1000:
                self.nl_model_ = GradientBoostingRegressor(
                    max_depth=3,
                    n_estimators=40,
                    learning_rate=0.05,
                    min_samples_leaf=min_leaf,
                    subsample=0.8,
                    random_state=self.random_state,
                )
            else:
                self.nl_model_ = HistGradientBoostingRegressor(
                    max_depth=3,
                    max_iter=80,
                    learning_rate=0.04,
                    min_samples_leaf=min_leaf,
                    l2_regularization=2.0,
                    random_state=self.random_state,
                )
            self.nl_model_.fit(X_nl_c, y_res)
        else:
            self.nl_model_ = None
        return self

    def predict(self, X_lin: np.ndarray, X_nl: np.ndarray) -> np.ndarray:
        assert self.lin_model_ is not None
        X_lin_s = self.scaler_lin_.transform(np.nan_to_num(X_lin, nan=0.0))
        y_lin = self.lin_model_.predict(X_lin_s)
        if self.nl_model_ is None:
            return y_lin
        y_nl = self.nl_model_.predict(np.nan_to_num(X_nl, nan=0.0))
        return y_lin + self.eta * y_nl


# ---------------------------------------------------------------------------
# 6. Ensemble dependent de orizont & Split Conformal Prediction
# ---------------------------------------------------------------------------

class HorizonEnsembleForecaster:
    """Combina modelele prin Inverse-MSE cu shrinkage spre 1/M + intervale Conformal."""

    @staticmethod
    def compute_weights(mses: np.ndarray, shrinkage: float = 0.35, psi: float = 1.5) -> np.ndarray:
        M = len(mses)
        safe_mse = np.maximum(mses, 1e-8)
        inv = safe_mse ** (-psi)
        w_opt = inv / inv.sum()
        w_eq = np.full(M, 1.0 / M)
        w = (1.0 - shrinkage) * w_opt + shrinkage * w_eq
        return w / w.sum()

    @staticmethod
    def conformal_halfwidth(abs_residuals: np.ndarray, alpha: float = 0.10) -> float:
        """Cuantila finita Split Conformal Prediction pentru nivel 1 - alpha."""
        n = len(abs_residuals)
        if n == 0:
            return 0.0
        level = min(1.0, math.ceil((n + 1) * (1.0 - alpha)) / n)
        return float(np.quantile(abs_residuals, level))


# ---------------------------------------------------------------------------
# 7. Reconcilierea ierarhica MinT-Shrink (Ledoit-Wolf)
# ---------------------------------------------------------------------------

class MinTShrinkReconciler:
    """Reconciliere contabila Minimum Trace cu estimator de covarianta Ledoit-Wolf."""

    def __init__(self, S: np.ndarray) -> None:
        self.S = S

    def fit_projection(self, residuals_matrix: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        residuals_matrix: (T_cal x N_all_nodes) erori ne-reconciliate.
        Returneaza matricea de proiectie P = S (S' W^(-1) S)^(-1) S' W^(-1) si W_shrink.
        """
        if residuals_matrix.shape[0] < 8:
            W = np.diag(np.maximum(np.var(residuals_matrix, axis=0, ddof=1), 1e-6))
        else:
            lw = LedoitWolf().fit(residuals_matrix)
            W = lw.covariance_
            W = W + np.eye(W.shape[0]) * 1e-6

        W_inv = np.linalg.inv(W)
        St_Winv = self.S.T @ W_inv
        P = self.S @ np.linalg.solve(St_Winv @ self.S, St_Winv)
        return P, W

    def reconcile(self, base_forecasts: np.ndarray, residuals_matrix: np.ndarray) -> np.ndarray:
        """base_forecasts: vector (N,) sau matrice (H x N)."""
        P, _ = self.fit_projection(residuals_matrix)
        if base_forecasts.ndim == 1:
            return P @ base_forecasts
        return (P @ base_forecasts.T).T


# ---------------------------------------------------------------------------
# 8. Testul Diebold-Mariano cu corecția Harvey-Leybourne-Newbold (HLN)
# ---------------------------------------------------------------------------

def diebold_mariano_hln(e1: np.ndarray, e2: np.ndarray, h: int) -> Tuple[float, float]:
    """
    Testeaza H0: E[e1^2 - e2^2] = 0 folosind Newey-West HAC (lag h-1) + corectia HLN.
    Valori negative ale statisticii arata ca modelul 1 are eroare mai mica decat modelul 2.
    """
    d = np.asarray(e1, dtype=float) ** 2 - np.asarray(e2, dtype=float) ** 2
    T = len(d)
    if T < 6:
        return 0.0, 1.0

    d_mean = float(np.mean(d))
    d_c = d - d_mean
    gamma0 = float(np.dot(d_c, d_c) / T)

    max_lag = max(0, h - 1)
    hac_var = gamma0
    for k in range(1, min(max_lag, T - 2) + 1):
        weight = 1.0 - k / (max_lag + 1.0)  # Bartlett kernel
        gammak = float(np.dot(d_c[k:], d_c[:-k]) / T)
        hac_var += 2.0 * weight * gammak

    hac_var = max(hac_var, 1e-12)
    dm_stat = d_mean / math.sqrt(hac_var / T)
    hln_factor = math.sqrt(max((T + 1 - 2 * h + h * (h - 1) / T) / T, 1e-6))
    stat_hln = dm_stat * hln_factor
    p_value = float(2.0 * stats.t.sf(abs(stat_hln), df=max(T - 1, 1)))
    return float(stat_hln), p_value


# ---------------------------------------------------------------------------
# 9. Panel sintetic calibrat pe Romania (2008Q1 - 2026Q4) si executie end-to-end
# ---------------------------------------------------------------------------

def generate_calibrated_romania_panel(
    schema: SectoralSchema, seed: int = 2026
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Genereaza un set sintetic realist calibrat pe economia Romaniei (76 trimestre, 228 luni):
      - include soc pandemic 2020Q2, soc energetic 2022, seceta agricola 2024Q3,
        eliminare facilitati fiscale IT/Constructii/Agri 2025Q1 si salt Schengen in Logistica 2025Q1.
    Returneaza:
      - pyp_levels_all: niveluri PYP exact aditive pentru toate cele 11 noduri
      - growth_all: cresteri trimestriale (%) pentru cele 11 noduri
      - monthly_df: indicatori lunari (PMI, EZ_PMI, IPI, Retail, IT_Export, SPEI, CapEx_PNRR, IRCC)
      - cost_shock_df: socuri de cost pentru spillover-uri upstream Leontief
    """
    rng = np.random.default_rng(seed)
    q_idx = pd.period_range("2008Q1", "2026Q4", freq="Q")
    m_idx = pd.period_range("2008-01", "2026-12", freq="M")
    T, Tm = len(q_idx), len(m_idx)

    # Factori lunari exogeni / ciclici
    ez_pmi = np.zeros(Tm)
    ircc = np.zeros(Tm)
    energy_shock = np.zeros(Tm)
    spei_agri = np.zeros(Tm)
    pnrr_impulse = np.zeros(Tm)
    tech_capex = np.zeros(Tm)

    for t in range(1, Tm):
        ez_pmi[t] = 0.85 * ez_pmi[t - 1] + rng.normal(0, 0.45)
        tech_capex[t] = 0.80 * tech_capex[t - 1] + rng.normal(0, 0.50)
        ircc[t] = 0.90 * ircc[t - 1] + rng.normal(0, 0.20)
        spei_agri[t] = 0.35 * spei_agri[t - 1] + rng.normal(0, 0.85)
        energy_shock[t] = 0.72 * energy_shock[t - 1] + rng.normal(0, 0.35)

    # Socuri istorice specifice Romaniei
    for i, m in enumerate(m_idx):
        if pd.Period("2020-03", "M") <= m <= pd.Period("2020-05", "M"):
            ez_pmi[i] -= 3.2
        if pd.Period("2022-03", "M") <= m <= pd.Period("2023-01", "M"):
            energy_shock[i] += 2.2
            ircc[i] += 1.4
        if pd.Period("2024-06", "M") <= m <= pd.Period("2024-08", "M"):
            spei_agri[i] -= 2.4
        if pd.Period("2023-01", "M") <= m <= pd.Period("2026-08", "M"):
            pnrr_impulse[i] = 1.6 if m <= pd.Period("2026-06", "M") else 0.7

    # Indicatori lunari observabili
    monthly_df = pd.DataFrame(
        {
            "EZ_PMI": ez_pmi,
            "RO_PMI": 0.70 * ez_pmi - 0.15 * energy_shock + rng.normal(0, 0.35, Tm),
            "RO_IPI": 0.65 * ez_pmi - 0.20 * energy_shock + rng.normal(0, 0.45, Tm),
            "RO_RETAIL": -0.35 * ircc - 0.25 * energy_shock + rng.normal(0, 0.50, Tm),
            "IT_EXPORT": 0.75 * tech_capex + 0.30 * ez_pmi + rng.normal(0, 0.40, Tm),
            "AGRI_SPEI": spei_agri,
            "PNRR_CAPEX": pnrr_impulse + rng.normal(0, 0.25, Tm),
            "RATE_IRCC": ircc,
            "ENERGY_COST": energy_shock,
        },
        index=m_idx,
    )

    # Agregare simpla pentru generarea adevarului subteran trimestrial
    m_q = monthly_df.groupby(monthly_df.index.asfreq("Q")).mean()

    # Initializare cresteri (%) pe cele 8 noduri frunza
    bottom = schema.bottom_nodes
    G = np.zeros((T, len(bottom)))
    trends = np.array([0.45, 0.65, 0.30, 0.90, 0.95, 2.20, 0.85, 0.65])
    L_off = np.linalg.inv(np.eye(8) - schema.A) - np.eye(8)
    W_gen = L_off / np.maximum(L_off.sum(axis=1, keepdims=True), 1.0)

    for t in range(T):
        q = q_idx[t]
        covid = -1.0 if q == pd.Period("2020Q2", "Q") else (0.6 if q == pd.Period("2020Q3", "Q") else 0.0)
        tax_2025 = 1.0 if q >= pd.Period("2025Q1", "Q") else 0.0
        schengen = 1.0 if q == pd.Period("2025Q1", "Q") else (0.35 if q >= pd.Period("2025Q2", "Q") else 0.0)

        ez = m_q.loc[q, "EZ_PMI"]
        en = m_q.loc[q, "ENERGY_COST"]
        rt = m_q.loc[q, "RATE_IRCC"]
        sp = m_q.loc[q, "AGRI_SPEI"]
        pn = m_q.loc[q, "PNRR_CAPEX"]
        tc = m_q.loc[q, "IT_EXPORT"]

        prev = G[t - 1, :] if t > 0 else trends
        spill = W_gen @ prev

        # Efecte neliniare realiste (prag seceta, prag energie, prag dobândă)
        drought_nl = -3.8 * max(0.0, -sp - 1.0) ** 1.3
        energy_nl = -0.65 * max(0.0, en - 0.8) ** 1.2
        rate_nl = -0.50 * max(0.0, rt - 0.5)

        G[t, 0] = trends[0] + 0.25 * prev[0] + 1.45 * sp + drought_nl - 0.35 * tax_2025 + rng.normal(0, 1.4)
        G[t, 1] = trends[1] + 0.30 * prev[1] + 0.90 * ez + energy_nl + 0.22 * spill[1] + 4.5 * covid + rng.normal(0, 0.55)
        G[t, 2] = trends[2] + 0.25 * prev[2] + 0.35 * ez - 0.55 * en + 0.30 * spill[2] + 2.5 * covid + rng.normal(0, 0.70)
        G[t, 3] = trends[3] + 0.32 * prev[3] + 1.10 * pn + 0.85 * rate_nl - 0.70 * tax_2025 + 0.18 * spill[3] + 2.0 * covid + rng.normal(0, 0.80)
        G[t, 4] = trends[4] + 0.28 * prev[4] + 0.55 * ez + 0.48 * spill[4] - 0.35 * en + 1.35 * schengen + 5.5 * covid + rng.normal(0, 0.60)
        G[t, 5] = trends[5] + 0.35 * prev[5] + 1.05 * tc - 1.05 * tax_2025 + 1.5 * covid + rng.normal(0, 0.65)
        G[t, 6] = trends[6] + 0.30 * prev[6] - 0.40 * rt - 0.45 * en + 0.20 * spill[6] + 7.5 * covid + rng.normal(0, 0.60)
        G[t, 7] = trends[7] + 0.40 * prev[7] - 0.18 * rt + 0.15 * spill[7] + 2.0 * covid + rng.normal(0, 0.40)

    growth_bottom = pd.DataFrame(G, index=q_idx, columns=bottom)

    # Constructie niveluri PYP exact aditive (baza 2008Q1 = ponderile din schema * 100 mld. RON)
    total_base = 100.0
    levels_b = np.zeros((T, len(bottom)))
    levels_b[0, :] = [total_base * (schema.shares_pct[c] / 100.0) for c in bottom]
    for t in range(1, T):
        levels_b[t, :] = levels_b[t - 1, :] * np.exp(G[t, :] / 100.0)

    levels_all = levels_b @ schema.S.T
    pyp_levels_all = pd.DataFrame(levels_all, index=q_idx, columns=schema.all_nodes)

    growth_all = 100.0 * np.log(pyp_levels_all / pyp_levels_all.shift(1))
    growth_all.iloc[0, :] = np.nan

    cost_shock_df = pd.DataFrame(
        {
            node: m_q["ENERGY_COST"].values * (1.5 if node == "B3_IND_BDE" else 0.7)
            + rng.normal(0, 0.25, T)
            for node in bottom
        },
        index=q_idx,
    )

    return pyp_levels_all, growth_all.dropna(), monthly_df, cost_shock_df


def run_backtest_and_forecast() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    schema_path = repo_root / "config" / "ro_sectoral_schema.json"
    schema = load_sectoral_schema(schema_path)

    pyp_levels_all, growth_all, monthly_df, cost_shock_df = generate_calibrated_romania_panel(schema)
    growth_bottom = growth_all[schema.bottom_nodes]

    # Construirea predictorilor Leontief si a feature-urilor cu frecventa mixta
    leontief = LeontiefSpilloverBuilder(schema.A, schema.bottom_nodes)
    sp_df = leontief.build_features(growth_bottom, cost_shock_df.loc[growth_bottom.index])
    mf_df = MixedFrequencyAligner.to_quarterly_features(monthly_df, growth_bottom.index, use_beta_midas=True)

    # Feature store comun (strict cauzal: valori din trimestrul t pentru prognoza t+h)
    m_q_mean = monthly_df.groupby(monthly_df.index.asfreq("Q")).mean().loc[growth_bottom.index]
    X_common = pd.concat([m_q_mean, sp_df], axis=1).bfill().ffill()
    X_bmidas = mf_df[[c for c in mf_df.columns if c.endswith("_bmidas")]].bfill().ffill()

    q_index = growth_all.index
    T = len(q_index)
    all_nodes = schema.all_nodes
    N_all = len(all_nodes)
    horizons = list(range(1, 9))  # 1..8 trimestre (3..24 luni)

    model_names = ["AR4", "BVAR", "DFM", "ENetMIDAS", "FA_GBDT"]
    M = len(model_names)

    # Expanding-window pseudo-real-time backtest (t0 de la indicele 36 pana la T-1)
    t0_start = 36
    errs_by_h: Dict[int, Dict[str, List[np.ndarray]]] = {
        h: {m: [] for m in model_names} for h in horizons
    }
    errs_ens_by_h: Dict[int, List[np.ndarray]] = {h: [] for h in horizons}
    actuals_by_h: Dict[int, List[np.ndarray]] = {h: [] for h in horizons}
    abs_res_ens_by_h: Dict[int, List[np.ndarray]] = {h: [] for h in horizons}
    naive_mae_accum: Dict[int, List[np.ndarray]] = {h: [] for h in horizons}

    print(f"[INFO] Schema validata: {N_all} noduri ierarhice ({len(schema.bottom_nodes)} frunze), matrix S={schema.S.shape}")
    print(f"[INFO] Rulare expanding-window backtest pe {T} trimestre ({q_index[0]} -> {q_index[-1]})...")

    # Colectare erori istorice pentru backtest pe h = 1..8Q
    for t0 in range(t0_start, T - 1):
        Y_tr_all = growth_all.iloc[: t0 + 1].values
        Y_tr_bot = growth_bottom.iloc[: t0 + 1].values
        X_tr_lin = X_common.iloc[: t0 + 1].values
        X_tr_midas = X_bmidas.iloc[: t0 + 1].values

        # 1) BVAR pe cele 8 noduri frunza + agregare PONDERATA pe nivelurile PYP curente
        bvar = MinnesotaBVAR(lags=2, lam1=0.25, lam2=0.45, lam3=1.40).fit(Y_tr_bot)
        bvar_fut_bot = bvar.forecast(Y_tr_bot, horizon=8)
        cur_bot_pyp = pyp_levels_all.loc[q_index[t0], schema.bottom_nodes].values
        w_agg = schema.S * cur_bot_pyp[None, :]
        w_agg = w_agg / w_agg.sum(axis=1, keepdims=True)
        bvar_fut_all = bvar_fut_bot @ w_agg.T

        # 2) DFM pe cele 11 noduri folosind factori extrasi din X_common
        dfm = DynamicFactorForecaster(n_factors=3).fit(X_tr_lin, Y_tr_all)
        dfm_fut_all = dfm.forecast(Y_tr_all[-1, :], horizon=8)

        for h in horizons:
            target_idx = t0 + h
            if target_idx >= T:
                continue

            y_true = growth_all.iloc[target_idx].values
            preds_h = np.zeros((M, N_all))

            # AR(4) benchmark direct
            # ENetMIDAS si FA-GBDT direct multi-horizon pe (t -> t+h)
            preds_h[1, :] = bvar_fut_all[h - 1, :]
            preds_h[2, :] = dfm_fut_all[h - 1, :]

            n_pairs = t0 + 1 - h
            if n_pairs < 18:
                continue

            # Construim X_dir(t) -> y(t+h) strict fara leakage
            X_dir_midas = np.hstack([X_tr_midas[:n_pairs], Y_tr_bot[:n_pairs]])
            X_test_midas = np.hstack([X_tr_midas[t0 : t0 + 1], Y_tr_bot[t0 : t0 + 1]])
            X_dir_nl = X_tr_lin[:n_pairs]
            X_test_nl = X_tr_lin[t0 : t0 + 1]

            for j in range(N_all):
                y_dir = Y_tr_all[h : t0 + 1, j]

                # AR(4) benchmark (lag-uri 0..3 ale seriei curente)
                if n_pairs > 6:
                    ar_lags = [
                        np.array([Y_tr_all[max(0, r - lag), j] for r in range(n_pairs)])
                        for lag in range(4)
                    ]
                    X_ar_tr = np.column_stack(ar_lags)
                    X_ar_te = np.array([[Y_tr_all[max(0, t0 - lag), j] for lag in range(4)]])
                    ar_mod = RidgeCV(alphas=np.logspace(-1, 2, 8)).fit(X_ar_tr, y_dir)
                    preds_h[0, j] = float(ar_mod.predict(X_ar_te)[0])
                else:
                    preds_h[0, j] = float(np.mean(y_dir))

                # ENet-MIDAS
                enet = StructuredElasticNetMIDAS().fit(X_dir_midas, y_dir)
                preds_h[3, j] = float(enet.predict(X_test_midas)[0])

                # FA-GBDT hibrid (Ridge liniar + HistGBDT pe reziduu OOF)
                fag = FactorAugmentedGBDT(eta=0.55).fit(X_dir_nl, X_dir_nl, y_dir)
                preds_h[4, j] = float(fag.predict(X_test_nl, X_test_nl)[0])

            # Stocare erori
            for m_idx, m_name in enumerate(model_names):
                errs_by_h[h][m_name].append(y_true - preds_h[m_idx, :])

            # Ensemble cu ponderi egale-shrunk pe istoricul disponibil (fara look-ahead!)
            ens_pred = np.zeros(N_all)
            if len(errs_by_h[h]["AR4"]) > 6:
                for j in range(N_all):
                    mses = np.array([
                        np.mean([e[j] ** 2 for e in errs_by_h[h][mn][:-1]])
                        for mn in model_names
                    ])
                    w = HorizonEnsembleForecaster.compute_weights(mses, shrinkage=0.35, psi=1.5)
                    ens_pred[j] = float(np.dot(w, preds_h[:, j]))
            else:
                ens_pred = preds_h.mean(axis=0)

            ens_err = y_true - ens_pred
            errs_ens_by_h[h].append(ens_err)
            abs_res_ens_by_h[h].append(np.abs(ens_err))
            actuals_by_h[h].append(y_true)
            # Benchmark sezonier pentru MASE
            if target_idx >= 4:
                naive_mae_accum[h].append(np.abs(y_true - growth_all.iloc[target_idx - 4].values))

    # -----------------------------------------------------------------------
    # Afisare rezultate Backtest (h = 4Q / 12 luni si h = 8Q / 24 luni)
    # -----------------------------------------------------------------------
    report_nodes = ["VAB_TOTAL", "IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR"]
    node_to_pos = {n: i for i, n in enumerate(all_nodes)}

    for h in (4, 8):
        print(f"\n=== BACKTEST PSEUDO-REAL-TIME: Orizont h = {h} trimestre ({h * 3} luni) ===")
        header = f"{'Sector':<12} {'RMSFE_AR4':>10} {'BVAR':>8} {'DFM':>8} {'ENet':>8} {'FA_GBDT':>9} {'ENS':>8} {'TheilU':>8} {'MASE':>7} {'DM_p(ENS<AR4)':>14}"
        print(header)
        print("-" * len(header))

        for node in report_nodes:
            j = node_to_pos[node]
            e_ar = np.array([e[j] for e in errs_by_h[h]["AR4"]])
            e_bvar = np.array([e[j] for e in errs_by_h[h]["BVAR"]])
            e_dfm = np.array([e[j] for e in errs_by_h[h]["DFM"]])
            e_enet = np.array([e[j] for e in errs_by_h[h]["ENetMIDAS"]])
            e_fag = np.array([e[j] for e in errs_by_h[h]["FA_GBDT"]])
            e_ens = np.array([e[j] for e in errs_ens_by_h[h]])
            n_mae = float(np.mean([e[j] for e in naive_mae_accum[h]]))

            r_ar = float(np.sqrt(np.mean(e_ar ** 2)))
            r_bvar = float(np.sqrt(np.mean(e_bvar ** 2)))
            r_dfm = float(np.sqrt(np.mean(e_dfm ** 2)))
            r_enet = float(np.sqrt(np.mean(e_enet ** 2)))
            r_fag = float(np.sqrt(np.mean(e_fag ** 2)))
            r_ens = float(np.sqrt(np.mean(e_ens ** 2)))
            theil_u = r_ens / max(r_ar, 1e-8)
            mase = float(np.mean(np.abs(e_ens))) / max(n_mae, 1e-8)
            dm_stat, dm_p = diebold_mariano_hln(e_ens, e_ar, h=h)

            print(
                f"{node:<12} {r_ar:10.3f} {r_bvar:8.3f} {r_dfm:8.3f} {r_enet:8.3f} "
                f"{r_fag:9.3f} {r_ens:8.3f} {theil_u:8.3f} {mase:7.3f} {dm_p:14.4f}"
            )

    # -----------------------------------------------------------------------
    # Prognoza finala pe 8 trimestre (2027Q1 - 2028Q4) + Reconciliere MinT-Shrink
    # -----------------------------------------------------------------------
    Y_full_all = growth_all.values
    Y_full_bot = growth_bottom.values
    X_full_lin = X_common.values
    X_full_midas = X_bmidas.values
    last_pyp = pyp_levels_all.iloc[-1].values

    bvar_f = MinnesotaBVAR(lags=2, lam1=0.25, lam2=0.45, lam3=1.40).fit(Y_full_bot)
    last_bot_pyp = pyp_levels_all.loc[q_index[-1], schema.bottom_nodes].values
    w_agg_full = schema.S * last_bot_pyp[None, :]
    w_agg_full = w_agg_full / w_agg_full.sum(axis=1, keepdims=True)
    bvar_proj_all = bvar_f.forecast(Y_full_bot, horizon=8) @ w_agg_full.T

    dfm_f = DynamicFactorForecaster(n_factors=3).fit(X_full_lin, Y_full_all)
    dfm_proj_all = dfm_f.forecast(Y_full_all[-1, :], horizon=8)

    reconciler = MinTShrinkReconciler(schema.S)
    fut_periods = pd.period_range(q_index[-1] + 1, periods=8, freq="Q")

    base_yoy_path = np.zeros((8, N_all))
    reconciled_pyp_path = np.zeros((8, N_all))
    halfwidth_90_path = np.zeros((8, N_all))
    prev_pyp_base = last_pyp.copy()
    prev_pyp_rec = last_pyp.copy()

    for h in horizons:
        n_pairs = T - h
        X_dir_midas = np.hstack([X_full_midas[:n_pairs], Y_full_bot[:n_pairs]])
        X_last_midas = np.hstack([X_full_midas[-1:], Y_full_bot[-1:]])
        X_dir_nl = X_full_lin[:n_pairs]
        X_last_nl = X_full_lin[-1:]

        ens_g_h = np.zeros(N_all)
        for j in range(N_all):
            y_dir = Y_full_all[h:, j]
            p_bvar = bvar_proj_all[h - 1, j]
            p_dfm = dfm_proj_all[h - 1, j]
            p_enet = float(StructuredElasticNetMIDAS().fit(X_dir_midas, y_dir).predict(X_last_midas)[0])
            p_fag = float(FactorAugmentedGBDT(eta=0.55).fit(X_dir_nl, X_dir_nl, y_dir).predict(X_last_nl, X_last_nl)[0])

            ar_lags = [np.array([Y_full_all[max(0, r - lag), j] for r in range(n_pairs)]) for lag in range(4)]
            X_ar_tr = np.column_stack(ar_lags)
            X_ar_te = np.array([[Y_full_all[max(0, T - 1 - lag), j] for lag in range(4)]])
            p_ar = float(RidgeCV(alphas=np.logspace(-1, 2, 8)).fit(X_ar_tr, y_dir).predict(X_ar_te)[0])

            mses = np.array([np.mean([e[j] ** 2 for e in errs_by_h[h][mn]]) for mn in model_names])
            w = HorizonEnsembleForecaster.compute_weights(mses, shrinkage=0.35, psi=1.5)
            ens_g_h[j] = float(np.dot(w, [p_ar, p_bvar, p_dfm, p_enet, p_fag]))

            abs_res = np.array([e[j] for e in abs_res_ens_by_h[h]])
            halfwidth_90_path[h - 1, j] = HorizonEnsembleForecaster.conformal_halfwidth(abs_res, alpha=0.10)

        # Conversie in niveluri PYP exact aditive -> reconciliere MinT-Shrink
        raw_pyp_h = prev_pyp_base * np.exp(ens_g_h / 100.0)
        res_mat = np.vstack(errs_ens_by_h[h])
        # Scalam erorile procentuale in unitati PYP curente pentru covarianta MinT
        res_mat_pyp = res_mat * (raw_pyp_h / 100.0)
        rec_pyp_h = reconciler.reconcile(raw_pyp_h, res_mat_pyp)

        base_yoy_path[h - 1, :] = raw_pyp_h
        reconciled_pyp_path[h - 1, :] = rec_pyp_h
        prev_pyp_base = raw_pyp_h
        prev_pyp_rec = rec_pyp_h

    # Verificare stricta a coerentei contabile (eroare < 1e-9)
    max_err_vab = float(
        np.max(
            np.abs(
                reconciled_pyp_path[:, node_to_pos["VAB_TOTAL"]]
                - reconciled_pyp_path[:, 3:].sum(axis=1)
            )
        )
    )
    srv_cols = [node_to_pos[n] for n in ("B5_LOG", "B6_ITC", "B7_SRV_COM_HORECA", "B8_SRV_FIN_B2B_PUB")]
    max_err_srv = float(
        np.max(
            np.abs(
                reconciled_pyp_path[:, node_to_pos["SRV_TOT"]]
                - reconciled_pyp_path[:, srv_cols].sum(axis=1)
            )
        )
    )
    ind_cols = [node_to_pos[n] for n in ("B2_IND_C", "B3_IND_BDE")]
    max_err_ind = float(
        np.max(
            np.abs(
                reconciled_pyp_path[:, node_to_pos["IND"]]
                - reconciled_pyp_path[:, ind_cols].sum(axis=1)
            )
        )
    )

    assert max_err_vab < 1e-9, f"Eroare aditivitate VAB_TOTAL prea mare: {max_err_vab}"
    assert max_err_srv < 1e-9, f"Eroare aditivitate SRV_TOT prea mare: {max_err_srv}"
    assert max_err_ind < 1e-9, f"Eroare aditivitate IND prea mare: {max_err_ind}"

    print("\n=== VERIFICARE COERENTA CONTABILA MinT-Shrink (PYP) ===")
    print(f"Max |VAB_TOTAL - sum(B1..B8)| = {max_err_vab:.3e}  [OK]")
    print(f"Max |SRV_TOT   - sum(B5..B8)| = {max_err_srv:.3e}  [OK]")
    print(f"Max |IND       - (B2 + B3)  | = {max_err_ind:.3e}  [OK]")

    # Calcul rate QoQ% reconciliate pentru cele 6 sectoare cerute + VAB_TOTAL
    prev_ref = np.vstack([last_pyp, reconciled_pyp_path[:-1, :]])
    rec_qoq_pct = 100.0 * np.log(reconciled_pyp_path / prev_ref)

    print("\n=== PROGNOZA RECONCILIATA 24 LUNI (QoQ% log + interval 90% Conformal la h=4Q / h=8Q) ===")
    hdr = f"{'Trimestru':<10} {'VAB_TOT':>8} {'Industrie':>10} {'Servicii':>9} {'IT':>8} {'Logistica':>10} {'Constr.':>9} {'Agric.':>8}"
    print(hdr)
    print("-" * len(hdr))
    for i, q in enumerate(fut_periods):
        print(
            f"{str(q):<10} "
            f"{rec_qoq_pct[i, node_to_pos['VAB_TOTAL']]:8.2f} "
            f"{rec_qoq_pct[i, node_to_pos['IND']]:10.2f} "
            f"{rec_qoq_pct[i, node_to_pos['SRV_TOT']]:9.2f} "
            f"{rec_qoq_pct[i, node_to_pos['B6_ITC']]:8.2f} "
            f"{rec_qoq_pct[i, node_to_pos['B5_LOG']]:10.2f} "
            f"{rec_qoq_pct[i, node_to_pos['B4_CON']]:9.2f} "
            f"{rec_qoq_pct[i, node_to_pos['B1_AGR']]:8.2f}"
        )

    print("\n=== BANDA SPLIT CONFORMAL 90% (± p.p. QoQ) ===")
    for idx_h, label_h in ((3, "12 luni (h=4Q)"), (7, "24 luni (h=8Q)")):
        vals = " | ".join(
            f"{label}: ±{halfwidth_90_path[idx_h, node_to_pos[code]]:.2f}"
            for label, code in schema.target_6_sectors.items()
        )
        print(f"  {label_h}: {vals}")


# ---------------------------------------------------------------------------
# 10. Pipeline pe DATE REALE ROMANIA (2007Q1 - 2026Q3 -> prognoza 2026Q4-2028Q3)
# ---------------------------------------------------------------------------

def _get_sector_feature_map(available_cols: List[str], node: str) -> List[str]:
    """Selectie curata de predictori specifici fiecarui sector (evita overfitting pe T=40..79)."""
    common_macro = [
        "RO_ESI", "RO_CPI_YOY", "RO_REAL_WAGEBILL_YOY", "DE_IFO", "EA20_ESI", "RO_VAT_STD_YOY_PP",
    ]
    specific: Dict[str, List[str]] = {
        "VAB_TOTAL": ["RO_IPI_C_YOY", "RO_RETAIL_YOY", "RO_CONSTR_YOY", "RO_SCI", "RO_TURN_H_YOY", "RO_SPEI3"],
        "IND": ["RO_IPI_C_YOY", "RO_IPI_BD_YOY", "RO_NEWORD_YOY", "RO_IND_TURN_TOT_YOY", "RO_IND_TURN_EXT_YOY", "RO_ICI", "DE_IPI_C_YOY", "RO_BCR_PMI_C50", "RO_IPI_ENERGY_YOY", "sp_down_B2_IND_C", "sp_up_B2_IND_C"],
        "B2_IND_C": ["RO_IPI_C_YOY", "RO_NEWORD_YOY", "RO_IND_TURN_TOT_YOY", "RO_IND_TURN_EXT_YOY", "RO_ICI", "DE_IPI_C_YOY", "RO_BCR_PMI_C50", "sp_down_B2_IND_C", "sp_up_B2_IND_C"],
        "B3_IND_BDE": ["RO_IPI_BD_YOY", "RO_IPI_ENERGY_YOY", "RO_HYDRO_ANOM_PP", "RO_IND_TURN_DOM_YOY", "RO_ICI", "sp_down_B3_IND_BDE", "sp_up_B3_IND_BDE"],
        "B1_AGR": ["RO_SPEI3", "RO_SPEI6", "RO_DROUGHT_SEV", "RO_MARS_YIELD_YOY", "sp_down_B1_AGR"],
        "B4_CON": ["RO_CONSTR_YOY", "RO_CNS_RES_YOY", "RO_CNS_NRES_YOY", "RO_CNS_CIVIL_YOY", "RO_PERMITS_RES_YOY", "RO_CNS_COST_YOY", "RO_CNS_MAT_COST_YOY", "RO_CCI", "RO_HWY_KM_4Q", "TAX_CUT_REVERSAL_2025", "sp_down_B4_CON", "sp_up_B4_CON"],
        "B5_LOG": ["RO_TURN_H_YOY", "RO_IPI_C_YOY", "RO_IND_TURN_EXT_YOY", "RO_RETAIL_YOY", "RO_HWY_KM_4Q", "SCHENGEN_2025Q1", "DE_IPI_C_YOY", "sp_down_B5_LOG", "sp_up_B5_LOG"],
        "B6_ITC": ["RO_TURN_J62_YOY", "RO_TURN_J63_YOY", "RO_TURN_J_YOY", "EU_TECH_EXV3_YOY", "EZ_SERV_PMI_C50", "US_NDX_YOY", "US_SOFT_CAPEX_YOY", "TAX_CUT_REVERSAL_2025", "sp_down_B6_ITC", "sp_up_B6_ITC"],
        "B7_SRV_COM_HORECA": ["RO_RETAIL_YOY", "RO_RETAIL_FOOD_YOY", "RO_RETAIL_NFOOD_YOY", "RO_TURN_I_YOY", "RO_RCI", "RO_CSMCI", "sp_down_B7_SRV_COM_HORECA", "sp_up_B7_SRV_COM_HORECA"],
        "B8_SRV_FIN_B2B_PUB": ["RO_SCI", "RO_CSMCI", "RO_TURN_J_YOY", "RO_RETAIL_YOY", "sp_down_B8_SRV_FIN_B2B_PUB", "sp_up_B8_SRV_FIN_B2B_PUB"],
        "SRV_TOT": ["RO_SCI", "RO_RCI", "RO_CSMCI", "RO_RETAIL_YOY", "RO_TURN_H_YOY", "RO_TURN_J62_YOY", "RO_TURN_I_YOY", "EU_TECH_EXV3_YOY"],
    }
    raw_list = common_macro + specific.get(node, [])
    seen = set()
    return [c for c in raw_list if c in available_cols and not (c in seen or seen.add(c))]


def _clip_training_targets(Y_tr: np.ndarray, all_nodes: List[str]) -> np.ndarray:
    """Clipare blanda doar pe esantionul de antrenament (nu atinge y_true OOS!)."""
    Yc = Y_tr.copy()
    for j, name in enumerate(all_nodes):
        lim = 45.0 if name == "B1_AGR" else 25.0
        Yc[:, j] = np.clip(Yc[:, j], -lim, lim)
    return Yc


def _safe_fold_impute(X_tr: np.ndarray, X_te: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Imputare mediana strict pe fold-ul de antrenament (0 leakage)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(X_tr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    tr_out = np.where(np.isfinite(X_tr), X_tr, med[None, :])
    te_out = np.where(np.isfinite(X_te), X_te, med[None, :])
    return tr_out, te_out


def run_real_romania_backtest_and_forecast(
    schema: SectoralSchema,
    out_dir: Path,
    t0_start_label: str = "2016Q4",
) -> None:
    from ro_real_data_loader import load_real_romania_panel

    out_dir.mkdir(parents=True, exist_ok=True)
    panel = load_real_romania_panel(schema)
    all_nodes = schema.all_nodes
    bottom_nodes = schema.bottom_nodes
    node_to_pos = {n: i for i, n in enumerate(all_nodes)}
    N_all = len(all_nodes)

    print("[REAL] Validare CLV20 anual-overlap vs Eurostat oficial namq_10_a10:")
    print(panel.clv_validation.to_string(index=False))

    # Tinta: crestere reala YoY% EXACT ADITIVA (Laspeyres): c_{i,t} = w_{i,t-4} * g_{i,t}
    y_df = panel.yoy_lasp_all[all_nodes].copy()
    q_index = y_df.index  # 2007Q1..2026Q3 (79 trimestre)
    T = len(q_index)
    q_ext_index = pd.period_range(q_index[0], panel.q4_2026_period, freq="Q")  # incl. 2026Q4

    # Constructie predictori trimestriali + Beta-MIDAS (fara leakage!)
    m_q_mean = panel.monthly_df.groupby(panel.monthly_df.index.asfreq("Q")).mean().reindex(q_ext_index)
    mf_df = MixedFrequencyAligner.to_quarterly_features(panel.monthly_df, q_ext_index, use_beta_midas=True)
    bmidas_cols = [c for c in mf_df.columns if c.endswith("_bmidas")]
    X_bmidas_ext = mf_df[bmidas_cols].copy()
    X_bmidas_ext.columns = [c.replace("_bmidas", "") for c in bmidas_cols]

    # Spillover-uri Leontief (cu lag 1 trimestru -> cauzale la t)
    leontief = LeontiefSpilloverBuilder(schema.A, bottom_nodes)
    y_bot_ext = y_df[bottom_nodes].reindex(q_ext_index)
    sp_ext = leontief.build_features(y_bot_ext, panel.cost_shock_df.reindex(q_ext_index))

    # Feature store comun aliniat la q_ext_index (2007Q1..2026Q4)
    q_extra_ext = panel.q_extra_df.reindex(q_ext_index)
    X_lin_ext = pd.concat([m_q_mean, q_extra_ext, sp_ext], axis=1)
    # Remove duplicated columns if any
    X_lin_ext = X_lin_ext.loc[:, ~X_lin_ext.columns.duplicated()]

    # Feature store Beta-MIDAS (utilizat pentru ENet-MIDAS si nowcast 2026Q4)
    X_mid_ext = pd.concat([X_bmidas_ext, q_extra_ext, sp_ext], axis=1)
    X_mid_ext = X_mid_ext.loc[:, ~X_mid_ext.columns.duplicated()]

    # Salvare dataset real asamblat
    ds_save = pd.concat([y_df.add_prefix("YOY_"), X_lin_ext.loc[q_index]], axis=1)
    ds_save.to_csv(out_dir / "ro_real_quarterly_dataset_2008Q1_2026Q3.csv")
    panel.clv_validation.to_csv(out_dir / "ro_real_clv20_validation.csv", index=False)
    panel.coverage_summary.to_csv(out_dir / "ro_real_predictor_coverage.csv", index=False)
    X_mid_ext.loc[[panel.q4_2026_period]].to_csv(out_dir / "ro_real_q4_2026_nowcast_features.csv")

    # Coloane DFM macro curate (acoperire buna din 2007-2008)
    dfm_cols = [
        c for c in [
            "RO_ESI", "RO_ICI", "RO_SCI", "RO_RCI", "RO_CCI", "RO_CSMCI",
            "RO_IPI_C_YOY", "RO_NEWORD_YOY", "RO_RETAIL_YOY", "RO_CONSTR_YOY",
            "RO_PERMITS_RES_YOY", "RO_REAL_WAGEBILL_YOY", "RO_CPI_YOY",
            "DE_IFO", "DE_IPI_C_YOY", "EA20_ESI", "EU_TECH_EXV3_YOY",
            "EZ_SERV_PMI_C50", "RO_SPEI3", "RO_CNS_COST_YOY",
        ] if c in X_lin_ext.columns
    ]
    sector_feats = {n: _get_sector_feature_map(list(X_lin_ext.columns), n) for n in all_nodes}

    # Expanding-window pseudo-real-time backtest (t0: 2016Q4 -> 2026Q2)
    t0_start_q = pd.Period(t0_start_label, freq="Q")
    t0_start = int(np.where(q_index == t0_start_q)[0][0])
    horizons = list(range(1, 9))
    model_names = ["AR4", "BVAR", "DFM", "ENetMIDAS", "FA_GBDT"]
    M = len(model_names)
    covid_window = set(pd.period_range("2020Q2", "2021Q2", freq="Q"))

    errs_by_h: Dict[int, Dict[str, List[np.ndarray]]] = {h: {m: [] for m in model_names} for h in horizons}
    errs_ens_by_h: Dict[int, List[np.ndarray]] = {h: [] for h in horizons}
    abs_res_ens_by_h: Dict[int, List[np.ndarray]] = {h: [] for h in horizons}
    naive_mae_by_h: Dict[int, List[np.ndarray]] = {h: [] for h in horizons}
    target_periods_by_h: Dict[int, List[pd.Period]] = {h: [] for h in horizons}

    print(f"\n[REAL] Rulare expanding-window backtest: T={T} ({q_index[0]}..{q_index[-1]}), t0_start={q_index[t0_start]} ({T - 1 - t0_start} origini)")

    for t0 in range(t0_start, T - 1):
        Y_tr_all_raw = y_df.iloc[: t0 + 1].values
        Y_tr_all = _clip_training_targets(Y_tr_all_raw, all_nodes)
        Y_tr_bot = Y_tr_all[:, 3:]

        # Ponderi curente pentru agregarea BVAR bottom -> total
        cur_bot_cp = panel.cp_all.loc[q_index[t0], bottom_nodes].values
        w_agg = schema.S * cur_bot_cp[None, :]
        w_agg = w_agg / w_agg.sum(axis=1, keepdims=True)

        # 1) BVAR pe cele 8 frunze (clipate doar in train)
        bvar = MinnesotaBVAR(lags=2, lam1=0.22, lam2=0.40, lam3=1.50).fit(Y_tr_bot)
        bvar_fut_bot = np.clip(bvar.forecast(Y_tr_bot, horizon=8), -35.0, 35.0)
        bvar_fut_all = bvar_fut_bot @ w_agg.T

        # 2) DFM (PCA strict pe <= t0)
        X_dfm_tr, X_dfm_te = _safe_fold_impute(
            X_lin_ext.loc[q_index[: t0 + 1], dfm_cols].values,
            X_lin_ext.loc[q_index[t0 : t0 + 1], dfm_cols].values,
        )
        dfm = DynamicFactorForecaster(n_factors=3).fit(X_dfm_tr, Y_tr_all)
        dfm_fut_all = np.clip(dfm.forecast(Y_tr_all[-1, :], horizon=8), -35.0, 35.0)

        for h in horizons:
            target_idx = t0 + h
            if target_idx >= T:
                continue
            y_true = y_df.iloc[target_idx].values  # OOS REAL neclipat!
            n_pairs = t0 + 1 - h
            if n_pairs < 20:
                continue

            preds_h = np.zeros((M, N_all))
            preds_h[1, :] = bvar_fut_all[h - 1, :]
            preds_h[2, :] = dfm_fut_all[h - 1, :]

            for j, node in enumerate(all_nodes):
                y_dir = Y_tr_all[h : t0 + 1, j]
                cols_j = sector_feats[node]

                # AR(4) benchmark direct
                ar_tr = np.column_stack([
                    np.array([Y_tr_all[max(0, r - lag), j] for r in range(n_pairs)])
                    for lag in range(4)
                ])
                ar_te = np.array([[Y_tr_all[max(0, t0 - lag), j] for lag in range(4)]])
                ar_mod = RidgeCV(alphas=np.logspace(-0.5, 2.5, 10)).fit(ar_tr, y_dir)
                preds_h[0, j] = float(ar_mod.predict(ar_te)[0])

                # Curated features + lag 0 al seriei tinta
                X_m_tr_raw = np.hstack([
                    X_mid_ext.loc[q_index[:n_pairs], cols_j].values,
                    Y_tr_all[:n_pairs, j : j + 1],
                ])
                X_m_te_raw = np.hstack([
                    X_mid_ext.loc[q_index[t0 : t0 + 1], cols_j].values,
                    Y_tr_all[t0 : t0 + 1, j : j + 1],
                ])
                X_m_tr, X_m_te = _safe_fold_impute(X_m_tr_raw, X_m_te_raw)

                X_l_tr_raw = np.hstack([
                    X_lin_ext.loc[q_index[:n_pairs], cols_j].values,
                    Y_tr_all[:n_pairs, j : j + 1],
                ])
                X_l_te_raw = np.hstack([
                    X_lin_ext.loc[q_index[t0 : t0 + 1], cols_j].values,
                    Y_tr_all[t0 : t0 + 1, j : j + 1],
                ])
                X_l_tr, X_l_te = _safe_fold_impute(X_l_tr_raw, X_l_te_raw)

                enet = StructuredElasticNetMIDAS().fit(X_m_tr, y_dir)
                preds_h[3, j] = float(enet.predict(X_m_te)[0])

                fag = FactorAugmentedGBDT(eta=0.50).fit(X_l_tr, X_l_tr, y_dir)
                preds_h[4, j] = float(fag.predict(X_l_te, X_l_te)[0])

                # Siguranta numerica
                lim = 45.0 if node == "B1_AGR" else 30.0
                preds_h[:, j] = np.clip(preds_h[:, j], -lim, lim)

            # Ensemble Inverse-MSE Shrinkage strict fara look-ahead
            ens_pred = np.zeros(N_all)
            if len(errs_by_h[h]["AR4"]) >= 6:
                for j in range(N_all):
                    mses = np.array([
                        np.mean([e[j] ** 2 for e in errs_by_h[h][mn]])
                        for mn in model_names
                    ])
                    w = HorizonEnsembleForecaster.compute_weights(mses, shrinkage=0.35, psi=1.5)
                    ens_pred[j] = float(np.dot(w, preds_h[:, j]))
            else:
                ens_pred = preds_h.mean(axis=0)

            for m_idx, m_name in enumerate(model_names):
                errs_by_h[h][m_name].append(y_true - preds_h[m_idx, :])
            ens_err = y_true - ens_pred
            errs_ens_by_h[h].append(ens_err)
            abs_res_ens_by_h[h].append(np.abs(ens_err))
            target_periods_by_h[h].append(q_index[target_idx])
            naive_mae_by_h[h].append(np.abs(y_true - y_df.iloc[target_idx - 4].values))

    # Calcul & salvare metrici Backtest (Full OOS & Ex-COVID)
    def _build_metrics_table(excl_covid: bool) -> pd.DataFrame:
        rows = []
        for h in (1, 4, 8):
            t_ps = target_periods_by_h[h]
            mask = np.array([p not in covid_window for p in t_ps]) if excl_covid else np.ones(len(t_ps), dtype=bool)
            if mask.sum() < 5:
                continue
            for j, node in enumerate(all_nodes):
                rmses = {}
                for mn in model_names:
                    ev = np.array([e[j] for e in errs_by_h[h][mn]])[mask]
                    rmses[mn] = float(np.sqrt(np.mean(ev ** 2)))
                e_ar = np.array([e[j] for e in errs_by_h[h]["AR4"]])[mask]
                e_ens = np.array([e[j] for e in errs_ens_by_h[h]])[mask]
                n_mae = float(np.mean(np.array([e[j] for e in naive_mae_by_h[h]])[mask]))
                r_ens = float(np.sqrt(np.mean(e_ens ** 2)))
                theil_u = r_ens / max(rmses["AR4"], 1e-8)
                mase = float(np.mean(np.abs(e_ens))) / max(n_mae, 1e-8)
                dm_stat, dm_p = diebold_mariano_hln(e_ens, e_ar, h=h)
                champ = min(rmses, key=rmses.get)
                rows.append({
                    "horizon_Q": h,
                    "horizon_L": h * 3,
                    "sector": node,
                    "n_oos": int(mask.sum()),
                    "RMSFE_AR4": round(rmses["AR4"], 3),
                    "RMSFE_BVAR": round(rmses["BVAR"], 3),
                    "RMSFE_DFM": round(rmses["DFM"], 3),
                    "RMSFE_ENetMIDAS": round(rmses["ENetMIDAS"], 3),
                    "RMSFE_FA_GBDT": round(rmses["FA_GBDT"], 3),
                    "RMSFE_ENS": round(r_ens, 3),
                    "TheilU_vs_AR4": round(theil_u, 3),
                    "MASE": round(mase, 3),
                    "DM_stat": round(dm_stat, 3),
                    "DM_p_HLN": round(dm_p, 4),
                    "champion": champ,
                })
        return pd.DataFrame(rows)

    met_full = _build_metrics_table(excl_covid=False)
    met_exc = _build_metrics_table(excl_covid=True)
    met_full.to_csv(out_dir / "backtest_metrics_full_oos.csv", index=False)
    met_exc.to_csv(out_dir / "backtest_metrics_ex_covid.csv", index=False)

    report_nodes = ["VAB_TOTAL", "IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR"]
    for label, df_m in [("FULL OOS (2017Q1-2026Q3)", met_full), ("EX-COVID (excl. 2020Q2-2021Q2)", met_exc)]:
        for h in (1, 4, 8):
            sub = df_m[(df_m["horizon_Q"] == h) & (df_m["sector"].isin(report_nodes))]
            sub = sub.set_index("sector").loc[[n for n in report_nodes if n in sub["sector"].values]].reset_index()
            print(f"\n=== BACKTEST REAL RO [{label}] | h = {h}Q ({h*3} luni) | n_oos={sub['n_oos'].iloc[0]} ===")
            print(f"{'Sector':<12} {'AR4':>7} {'BVAR':>7} {'DFM':>7} {'ENet':>7} {'FA_GBDT':>8} {'ENS':>7} {'TheilU':>7} {'MASE':>6} {'DM_p':>7}  {'Champion'}")
            print("-" * 92)
            for _, r in sub.iterrows():
                print(
                    f"{r['sector']:<12} {r['RMSFE_AR4']:7.2f} {r['RMSFE_BVAR']:7.2f} {r['RMSFE_DFM']:7.2f} "
                    f"{r['RMSFE_ENetMIDAS']:7.2f} {r['RMSFE_FA_GBDT']:8.2f} {r['RMSFE_ENS']:7.2f} "
                    f"{r['TheilU_vs_AR4']:7.3f} {r['MASE']:6.3f} {r['DM_p_HLN']:7.4f}  {r['champion']}"
                )

    # ------------------------------------------------------------------
    # Prognoza finala 2026Q4 .. 2028Q3 (8 trimestre) + Nowcast Q4 2026 + MinT-Shrink
    # ------------------------------------------------------------------
    Y_full_raw = y_df.values
    Y_full = _clip_training_targets(Y_full_raw, all_nodes)
    Y_full_bot = Y_full[:, 3:]

    last_cp_bot = panel.cp_all.loc[q_index[-1], bottom_nodes].values
    w_agg_f = schema.S * last_cp_bot[None, :]
    w_agg_f = w_agg_f / w_agg_f.sum(axis=1, keepdims=True)
    bvar_f = MinnesotaBVAR(lags=2, lam1=0.22, lam2=0.40, lam3=1.50).fit(Y_full_bot)
    bvar_proj_all = np.clip(bvar_f.forecast(Y_full_bot, horizon=8), -35.0, 35.0) @ w_agg_f.T

    X_dfm_full, _ = _safe_fold_impute(X_lin_ext.loc[q_index, dfm_cols].values, X_lin_ext.loc[q_index[-1:], dfm_cols].values)
    dfm_f = DynamicFactorForecaster(n_factors=3).fit(X_dfm_full, Y_full)
    dfm_proj_all = np.clip(dfm_f.forecast(Y_full[-1, :], horizon=8), -35.0, 35.0)

    fut_periods = pd.period_range(q_index[-1] + 1, periods=8, freq="Q")  # 2026Q4..2028Q3
    reconciler = MinTShrinkReconciler(schema.S)

    base_yoy_path = np.zeros((8, N_all))
    rec_yoy_path = np.zeros((8, N_all))
    rec_contrib_path = np.zeros((8, N_all))
    hw90_path = np.zeros((8, N_all))
    w_path = np.zeros((8, N_all))

    for h in horizons:
        fq = fut_periods[h - 1]
        # Pondere lag 4Q (daca fq-4 > 2026Q3, folosim cel mai recent trimestru calendaristic corespunzator!)
        ref_w_q = fq - 4
        while ref_w_q > q_index[-1]:
            ref_w_q = ref_w_q - 4
        w_h = panel.w_lag4_all.loc[ref_w_q, all_nodes].values
        w_path[h - 1, :] = w_h

        n_pairs = T - h
        for j, node in enumerate(all_nodes):
            y_dir = Y_full[h:, j]
            cols_j = sector_feats[node]
            lim = 45.0 if node == "B1_AGR" else 30.0

            ar_tr = np.column_stack([np.array([Y_full[max(0, r - lag), j] for r in range(n_pairs)]) for lag in range(4)])
            ar_te = np.array([[Y_full[max(0, T - 1 - lag), j] for lag in range(4)]])
            p_ar = float(RidgeCV(alphas=np.logspace(-0.5, 2.5, 10)).fit(ar_tr, y_dir).predict(ar_te)[0])
            p_bvar = float(bvar_proj_all[h - 1, j])
            p_dfm = float(dfm_proj_all[h - 1, j])

            X_m_tr, X_m_te = _safe_fold_impute(
                np.hstack([X_mid_ext.loc[q_index[:n_pairs], cols_j].values, Y_full[:n_pairs, j : j + 1]]),
                np.hstack([X_mid_ext.loc[q_index[-1:], cols_j].values, Y_full[-1:, j : j + 1]]),
            )
            p_enet = float(StructuredElasticNetMIDAS().fit(X_m_tr, y_dir).predict(X_m_te)[0])

            X_l_tr, X_l_te = _safe_fold_impute(
                np.hstack([X_lin_ext.loc[q_index[:n_pairs], cols_j].values, Y_full[:n_pairs, j : j + 1]]),
                np.hstack([X_lin_ext.loc[q_index[-1:], cols_j].values, Y_full[-1:, j : j + 1]]),
            )
            p_fag = float(FactorAugmentedGBDT(eta=0.50).fit(X_l_tr, X_l_tr, y_dir).predict(X_l_te, X_l_te)[0])

            # Ragged-edge Q4 2026 Nowcast bridge (doar la h=1, folosind lunile observate din 2026Q4)
            preds_vec = np.clip([p_ar, p_bvar, p_dfm, p_enet, p_fag], -lim, lim)
            mses = np.array([np.mean([e[j] ** 2 for e in errs_by_h[h][mn]]) for mn in model_names])
            w_ens = HorizonEnsembleForecaster.compute_weights(mses, shrinkage=0.35, psi=1.5)
            p_ens = float(np.dot(w_ens, preds_vec))

            if h == 1:
                X_now_tr, X_now_te = _safe_fold_impute(
                    X_mid_ext.loc[q_index, cols_j].values,
                    X_mid_ext.loc[[panel.q4_2026_period], cols_j].values,
                )
                now_bridge = RidgeCV(alphas=np.logspace(0, 3, 12)).fit(X_now_tr, Y_full[:, j])
                p_now = float(np.clip(now_bridge.predict(X_now_te)[0], -lim, lim))
                # Blend 50% ensemble h=1 + 50% nowcast contemporaneous 2026Q4
                p_ens = 0.50 * p_ens + 0.50 * p_now

            base_yoy_path[h - 1, j] = p_ens
            # Conformal band pe erorile ex-COVID pt. calibrare realista (fallback full daca prea putine)
            t_ps = target_periods_by_h[h]
            mask_ec = np.array([p not in covid_window for p in t_ps])
            abs_res_all = np.array([e[j] for e in abs_res_ens_by_h[h]])
            abs_res_use = abs_res_all[mask_ec] if mask_ec.sum() >= 15 else abs_res_all
            hw90_path[h - 1, j] = HorizonEnsembleForecaster.conformal_halfwidth(abs_res_use, alpha=0.10)

        # Reconciliere MinT-Shrink in spatiul contributiilor aditive c = w * g_YoY
        c_base_h = base_yoy_path[h - 1, :] * w_h
        res_mat_g = np.vstack(errs_ens_by_h[h])
        res_mat_c = res_mat_g * w_h[None, :]
        c_rec_h = reconciler.reconcile(c_base_h, res_mat_c)
        rec_contrib_path[h - 1, :] = c_rec_h
        rec_yoy_path[h - 1, :] = c_rec_h / np.maximum(w_h, 1e-6)

    # Verificare stricta coerenta contabila MinT-Shrink (< 1e-11)
    max_err_vab = float(np.max(np.abs(rec_contrib_path[:, node_to_pos["VAB_TOTAL"]] - rec_contrib_path[:, 3:].sum(axis=1))))
    ind_cols = [node_to_pos[n] for n in ("B2_IND_C", "B3_IND_BDE")]
    srv_cols = [node_to_pos[n] for n in ("B5_LOG", "B6_ITC", "B7_SRV_COM_HORECA", "B8_SRV_FIN_B2B_PUB")]
    max_err_ind = float(np.max(np.abs(rec_contrib_path[:, node_to_pos["IND"]] - rec_contrib_path[:, ind_cols].sum(axis=1))))
    max_err_srv = float(np.max(np.abs(rec_contrib_path[:, node_to_pos["SRV_TOT"]] - rec_contrib_path[:, srv_cols].sum(axis=1))))
    assert max_err_vab < 1e-11 and max_err_ind < 1e-11 and max_err_srv < 1e-11, (
        f"Eroare reconciliere contributii: VAB={max_err_vab}, IND={max_err_ind}, SRV={max_err_srv}"
    )

    print("\n=== VERIFICARE COERENTA CONTABILA MinT-Shrink (spatiul contributiilor pp YoY) ===")
    print(f"Max |c_VAB_TOTAL - sum(c_B1..B8)| = {max_err_vab:.3e}  [OK]")
    print(f"Max |c_SRV_TOT   - sum(c_B5..B8)| = {max_err_srv:.3e}  [OK]")
    print(f"Max |c_IND       - (c_B2 + c_B3)| = {max_err_ind:.3e}  [OK]")

    # Salvare prognoze trimestriale reconciliate
    fc_rows = []
    for i, fq in enumerate(fut_periods):
        for j, node in enumerate(all_nodes):
            g_r = float(rec_yoy_path[i, j])
            hw = float(hw90_path[i, j])
            fc_rows.append({
                "trimestru": str(fq),
                "orizont_Q": i + 1,
                "tip": "NOWCAST_RAGGED_EDGE" if i == 0 else "PROGNOZA_RECONCILIATA",
                "sector": node,
                "pondere_CP_lag4_pct": round(float(w_path[i, j] * 100.0), 3),
                "yoy_base_pct": round(float(base_yoy_path[i, j]), 3),
                "yoy_reconciliat_pct": round(g_r, 3),
                "conformal90_low_pct": round(g_r - hw, 3),
                "conformal90_high_pct": round(g_r + hw, 3),
                "contrib_VAB_pp": round(float(rec_contrib_path[i, j]), 4),
            })
    fc_df = pd.DataFrame(fc_rows)
    fc_df.to_csv(out_dir / "forecast_reconciled_quarterly_2026Q4_2028Q3.csv", index=False)

    # Afisare tabel trimestrial
    print("\n=== PROGNOZA RECONCILIATA ROMANIA (Real YoY%, 2026Q4 = Nowcast + 2027Q1-2028Q3) ===")
    hdr = f"{'Trimestru':<10} {'VAB_TOT':>8} {'Industrie':>10} {'Servicii':>9} {'IT_J62_63':>10} {'Logist_H':>9} {'Constr_F':>9} {'Agric_A':>8}"
    print(hdr)
    print("-" * len(hdr))
    for i, fq in enumerate(fut_periods):
        print(
            f"{str(fq):<10} "
            f"{rec_yoy_path[i, node_to_pos['VAB_TOTAL']]:8.2f} "
            f"{rec_yoy_path[i, node_to_pos['IND']]:10.2f} "
            f"{rec_yoy_path[i, node_to_pos['SRV_TOT']]:9.2f} "
            f"{rec_yoy_path[i, node_to_pos['B6_ITC']]:10.2f} "
            f"{rec_yoy_path[i, node_to_pos['B5_LOG']]:9.2f} "
            f"{rec_yoy_path[i, node_to_pos['B4_CON']]:9.2f} "
            f"{rec_yoy_path[i, node_to_pos['B1_AGR']]:8.2f}"
        )

    # Calcul rate anuale implicite (2025 realizat, 2026 = 3Q realizat + Q4 nowcast, 2027, 2028 Q1-Q3)
    ann_rows = []
    # Reconstruim CP/PYP anual pentru 2026..2028 din ponderile nominale lag4
    def _annual_agg(year: int, q_nums: List[int]) -> Dict[str, float]:
        num_v = np.zeros(N_all)
        den_v = np.zeros(N_all)
        for qn in q_nums:
            per = pd.Period(f"{year}Q{qn}", freq="Q")
            if per in panel.yoy_lasp_all.index:
                cp_l4 = panel.cp_all.loc[per - 4, all_nodes].values
                pyp_t = panel.pyp_all.loc[per, all_nodes].values
                num_v += pyp_t - cp_l4
                den_v += cp_l4
            else:
                i_f = list(fut_periods).index(per)
                ref_q = per - 4
                while ref_q > q_index[-1]:
                    ref_q = ref_q - 4
                cp_l4 = panel.cp_all.loc[ref_q, all_nodes].values
                num_v += cp_l4 * (rec_yoy_path[i_f, :] / 100.0)
                den_v += cp_l4
        yoy_a = 100.0 * num_v / np.maximum(den_v, 1e-6)
        tot_den = den_v[node_to_pos["VAB_TOTAL"]]
        contrib_a = 100.0 * num_v / max(tot_den, 1e-6)
        return {all_nodes[j]: (float(yoy_a[j]), float(contrib_a[j])) for j in range(N_all)}

    print("\n=== PROGNOZA ANUALA IMPLICITA (Real YoY% si contributie pp la VAB_TOTAL) ===")
    for yr, qlist, tag in [
        (2025, [1, 2, 3, 4], "REALIZAT"),
        (2026, [1, 2, 3, 4], "3Q_REAL+Q4_NOWCAST"),
        (2027, [1, 2, 3, 4], "PROGNOZA_2027"),
        (2028, [1, 2, 3], "PROGNOZA_2028_9L"),
    ]:
        res = _annual_agg(yr, qlist)
        line = " | ".join(
            f"{n}:{res[n][0]:+.2f}%({res[n][1]:+.2f}pp)" for n in ["VAB_TOTAL", "IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR"]
        )
        print(f"  {yr} [{tag:<18}]: {line}")
        for n, (gv, cv) in res.items():
            ann_rows.append({"an": yr, "acoperire": tag, "sector": n, "yoy_anual_pct": round(gv, 3), "contrib_VAB_pp": round(cv, 4)})
    pd.DataFrame(ann_rows).to_csv(out_dir / "forecast_reconciled_annual_2026_2028.csv", index=False)

    print("\n=== BANDA SPLIT CONFORMAL 90% (± pp YoY, ex-COVID) ===")
    for idx_h, label_h in ((0, "Nowcast (h=1Q)"), (3, "12 luni (h=4Q)"), (7, "24 luni (h=8Q)")):
        vals = " | ".join(f"{n}: ±{hw90_path[idx_h, node_to_pos[n]]:.2f}" for n in report_nodes)
        print(f"  {label_h}: {vals}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline prognoza sectoriala Romania (12-24 luni)")
    parser.add_argument("--mode", choices=["real", "synthetic"], default="real")
    parser.add_argument("--out-dir", type=str, default="results_real_backtest_2026-12-28")
    parser.add_argument("--t0-start", type=str, default="2016Q4")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    schema_path = repo_root / "config" / "ro_sectoral_schema.json"
    schema = load_sectoral_schema(schema_path)

    if args.mode == "synthetic":
        run_backtest_and_forecast()
    else:
        run_real_romania_backtest_and_forecast(schema, repo_root / args.out_dir, t0_start_label=args.t0_start)


if __name__ == "__main__":
    main()
