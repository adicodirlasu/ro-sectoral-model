# Raport de Execuție: Backtest Pseudo-Real-Time & Prognoză Sectorială Reconciliată România (2026Q4–2028Q3)

**Data rulării:** 2026-12-28  
**Orizont date istorice:** `2008Q1–2026Q3` (`T = 75` trimestre) + *ragged-edge* `2026Q4` (50 predictori lunari/trimestriali)  
**Orizont prognoză:** `2026Q4` (nowcast) + `2027Q1–2028Q3` (8 trimestre / 24 luni)  
**Pipeline:** [ro_real_data_loader.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/reference_pipeline/ro_real_data_loader.py) → [sectoral_forecaster_ro.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/reference_pipeline/sectoral_forecaster_ro.py) (`--mode real --t0-start 2016Q4`)

---

## 1. Rezumat Executiv

1. **Validare metodologică și contabilă (SEC 2010 / Eurostat):**
   - Înlănțuirea volumelor reale **CLV20 (annual-overlap)** din seriile reale `CP` și `PYP` reproduce exact ratele oficiale Eurostat `namq_10_a10` pe toate cele 75 de trimestre (`2008Q1–2026Q3`): `MAE <= 0,00051 pp` și diferență maximă `<= 0,00239 pp` pe nodurile agregate (`VAB_TOTAL`, `IND`, `B1_AGR`, `B4_CON`).
   - Reconcilierea ierarhică **MinT-Shrink** în spațiul aditiv al contribuțiilor YoY ponderate cu `CP_{t-4}` atinge precizie de mașină în memorie (`<= 8,88e-16 pp`; după rotunjirea la 4 zecimale în CSV: `VAB_TOTAL <= 0,0004 pp`, `IND <= 5,55e-17 pp`, `SRV_TOT <= 0,0001 pp`).
   - Dezavantajul numeric identificat în rularea inițială (`B3_IND_BDE` negativ din scăderea brută `(B-E) - C` în `2007Q1` și `2021Q2`, precum și efectul de bază IT din `2007`) a fost eliminat prin **dezaregere Denton–Cholette + RAS** ancorată anual pe `nama_10_a64` și prin începerea ferestrei de modelare la `2008Q1`. `YOY_B3_IND_BDE` este acum curat și mărginit (`-35,67%` → `+31,34%`, `std = 14,84%`).

2. **Performanță backtest pseudo-real-time (`39` origini expanding `2016Q4–2026Q2`, fără look-ahead leakage):**
   - **Ex-COVID** (excluzând `2020Q2–2021Q2`), ansamblul egal-ponderat (`ENS`) bate benchmark-ul `AR(4)` pe `VAB_TOTAL` la toate orizonturile cheie:
     - `h = 1Q` (3M): `RMSFE = 1,960` vs `2,340` (**Theil-U = `0,838`**, `MASE = 0,521`, campion `ENetMIDAS = 1,867`).
     - `h = 4Q` (12M): `RMSFE = 2,492` vs `3,234` (**Theil-U = `0,770`**, `MASE = 0,744`, campion `DFM = 2,439`).
     - `h = 8Q` (24M): `RMSFE = 1,747` vs `2,674` (**Theil-U = `0,653`**, `MASE = 0,570`, `DM_p_HLN = 0,0859`, campion `DFM = 1,960`).
   - Sectorial, **DFM și BVAR domină clar la `h = 4Q–8Q`**, în timp ce **ENetMIDAS excelează la `h = 1Q–4Q`** pentru `VAB_TOTAL`, `IND` (`h=4Q`: `ENS = 7,955` vs `AR4 = 9,669`, `Theil-U = 0,823`, `DM_p_HLN = 0,0880`) și `B1_AGR` (`h=1Q`: `ENS = 11,522` vs `AR4 = 12,827`, `Theil-U = 0,898`, **`DM_p_HLN = 0,0428`**; pe *full OOS*: **`DM_p_HLN = 0,0127`**).

3. **Scenariu central reconciliat (`VAB_TOTAL`, creștere reală YoY):**
   - **2025 (realizat):** `+0,79%`
   - **2026 (`3Q realizat + Q4 nowcast`):** **`-0,44%`** (Industrie `-3,85%`, Servicii `-1,40%`, Construcții `+8,05%`, Agricultură `+8,53%`)
   - **2027 (prognoză):** **`+1,75%`** (rebound condus de Servicii `+2,28%`, IT `+8,20%`, Construcții `+4,12%` și revenirea `B2_IND_C` la `+1,13%`)
   - **2028 (9 luni, prognoză):** **`+2,07%`** (Servicii `+3,29%`, IT `+9,32%`, Logistică `+3,28%`, Construcții `+2,49%`, Industrie `-1,85%` trasă în jos de `B3_IND_BDE`)

---

## 2. Arhitectura Datelor Reale și Validarea CLV20

### 2.1 Structura setului de date
- **Fișier țintă & predictori:** [ro_real_quarterly_dataset_2008Q1_2026Q3.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/results_real_backtest_2026-12-28/ro_real_quarterly_dataset_2008Q1_2026Q3.csv) (`75` trimestre × `78` coloane, `0` valori `inf`).
- **Acoperire predictori (`50` indicatori):** [ro_real_predictor_coverage.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/results_real_backtest_2026-12-28/ro_real_predictor_coverage.csv) — indicatori de sentiment (`RO_ESI/ICI/SCI/RCI/CCI/CSMCI`, `DE_IFO`, `DE_ESI`, `RO_BCR_PMI_C50`, `DE_PMI_MFG_C50`, `EZ_SERV_PMI_C50`), producție și cifră de afaceri (`RO_IPI_C/BD/ENERGY`, `RO_NEWORD`, `RO_RETAIL`, `RO_CONSTR`, `RO_TURN_H/I/J/J62/J63`), șocuri de cost și climat (`RO_CNS_COST/MAT_COST`, `RO_HYDRO_ANOM_PP`, `RO_SPEI3/6`, `RO_DROUGHT_SEV`, `RO_MARS_YIELD_YOY`), tehnologie și piețe (`EU_TECH_EXV3_YOY`, `US_NDX_YOY`, `US_SOFT_CAPEX_YOY`) și variabile de regim (`RO_VAT_STD_YOY_PP`, `RO_HWY_KM_4Q`, `SCHENGEN_2025Q1`, `TAX_CUT_REVERSAL_2025`, `COVID_LOCKDOWN`).
- **Nowcast `2026Q4` (*ragged-edge*):** [ro_real_q4_2026_nowcast_features.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/results_real_backtest_2026-12-28/ro_real_q4_2026_nowcast_features.csv) — doar `2` variabile indisponibile în `2026Q4` (`EA20_ESI`, încheiat în `2025-12`, și `US_SOFT_CAPEX_YOY`, raportat trimestrial până în `2026Q3`); restul au `1–3` luni/trimestre deja observate.
- **Noduri `DERIVAT`:** `B5_LOG` (`H`), `B6_ITC` (`J62_J63`), `B2_IND_C` (`C`) și `B3_IND_BDE` (`B+D+E`) sunt dezagregate trimestrial prin **Denton–Cholette + RAS** ancorate pe conturile anuale oficiale `nama_10_a64`.

### 2.2 Validare exactă CLV20 vs Eurostat `namq_10_a10` (`2008Q1–2026Q3`)
Sursă: [ro_real_clv20_validation.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/results_real_backtest_2026-12-28/ro_real_clv20_validation.csv).

| Nod ierarhie | Cod Eurostat | Trimestre | MAE (pp) | Max diff (pp) | 2026Q3 calculat (%) | 2026Q3 Eurostat (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `VAB_TOTAL` | `TOTAL` | 75 | 0,00001 | 0,00004 | +0,225 | +0,225 |
| `B1_AGR` | `A` | 75 | 0,00051 | 0,00239 | +12,613 | +12,614 |
| `IND` | `B-E` | 75 | 0,00007 | 0,00022 | -3,524 | -3,524 |
| `B4_CON` | `F` | 75 | 0,00031 | 0,00118 | +17,227 | +17,227 |

### 2.3 Statistici descriptive ale ratelor reale YoY (`2008Q1–2026Q3`, `n = 75`)

| Sector | Min (%) | Max (%) | Medie (%) | Std (%) | Observație cheie |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `VAB_TOTAL` | -9,16 | +14,03 | +2,32 | 4,32 | Stabilitate ridicată a agregatului |
| `IND` | -18,50 | +20,15 | +0,43 | 8,96 | Ciclul industrial + șoc COVID/energie |
| `SRV_TOT` | -8,15 | +21,54 | +3,36 | 6,06 | Principalul motor structural |
| `B1_AGR` | -29,78 | +37,85 | +0,89 | 14,88 | Volatilitate climatică inerentă |
| `B2_IND_C` | -18,22 | +23,81 | +1,71 | 10,09 | Curat după Denton–RAS |
| `B3_IND_BDE` | -35,67 | +31,34 | -2,44 | 14,84 | Fără artefactul `-5034%` din rularea inițială |
| `B4_CON` | -32,60 | +52,71 | +1,99 | 15,62 | Cicluri puternice PNRR / 2008–2010 |
| `B5_LOG` | -26,12 | +55,43 | +4,94 | 17,73 | Spike-uri reale (`2022Q2–Q3`, `2012Q4`) |
| `B6_ITC` | -31,22 | +55,19 | +12,72 | 17,36 | Trend secular puternic post-2008 |
| `B7_SRV_COM_HORECA` | -29,93 | +106,67 | +7,45 | 22,93 | Efect de bază lockdown `2020–2021` |
| `B8_SRV_FIN_B2B_PUB` | -8,32 | +12,23 | +2,07 | 4,52 | Cea mai mică volatilitate dintre sectoare |

> [!NOTE]
> În backtest s-a aplicat **clipping strict pe setul de antrenare** (`±25%` non-agricol, `±45%` agricol), lăsând valorile reale *out-of-sample* (`y_true`) complet neatinse.

---

## 3. Rezultate Backtest Pseudo-Real-Time (`2016Q4–2026Q2`)

### 3.1 Ex-COVID (excl. `2020Q2–2021Q2`) — metrici RMSFE, Theil-U și DM-HLN
Sursă: [backtest_metrics_ex_covid.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/results_real_backtest_2026-12-28/backtest_metrics_ex_covid.csv) (`na = 0, inf = 0`).

| Orizont | Sector | `n` | AR4 | BVAR | DFM | ENetMIDAS | FA_GBDT | **ENS** | Theil-U | MASE | DM_p_HLN | Campion |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **h=1Q (3M)** | `VAB_TOTAL` | 34 | 2,340 | 2,398 | 1,902 | **1,867** | 2,061 | 1,960 | **0,838** | 0,521 | 0,1456 | `ENetMIDAS` |
| **h=1Q (3M)** | `IND` | 34 | 5,471 | 6,329 | **5,201** | 9,388 | 9,493 | 6,314 | 1,154 | 0,463 | 0,3217 | `DFM` |
| **h=1Q (3M)** | `SRV_TOT` | 34 | 3,037 | 3,269 | **2,920** | 3,300 | 3,381 | 2,973 | **0,979** | 0,466 | 0,7575 | `DFM` |
| **h=1Q (3M)** | `B1_AGR` | 34 | 12,827 | 11,688 | 11,797 | **11,450** | 12,081 | 11,522 | **0,898** | 0,551 | **0,0428** | `ENetMIDAS` |
| **h=1Q (3M)** | `B4_CON` | 34 | 8,350 | 9,256 | 9,569 | 9,843 | **8,329** | 8,403 | 1,006 | 0,534 | 0,9203 | `FA_GBDT` |
| **h=1Q (3M)** | `B5_LOG` | 34 | **10,845** | 12,633 | 12,192 | 14,178 | 15,488 | 12,442 | 1,147 | 0,379 | 0,0397 | `AR4` |
| **h=1Q (3M)** | `B6_ITC` | 34 | **7,457** | 7,949 | 8,245 | 8,996 | 8,120 | 7,671 | 1,029 | 0,413 | 0,6758 | `AR4` |
| **h=1Q (3M)** | `B8_SRV_FIN_B2B_PUB` | 34 | 3,852 | 3,856 | 3,889 | 3,807 | 4,020 | **3,778** | **0,981** | 0,590 | 0,4425 | `ENetMIDAS` |
| **h=4Q (12M)** | `VAB_TOTAL` | 31 | 3,234 | 2,560 | **2,439** | 3,171 | 3,805 | 2,492 | **0,770** | 0,744 | 0,1864 | `DFM` |
| **h=4Q (12M)** | `IND` | 31 | 9,669 | 8,631 | 8,355 | 8,221 | 8,892 | **7,955** | **0,823** | 0,642 | **0,0880** | `ENetMIDAS` |
| **h=4Q (12M)** | `SRV_TOT` | 31 | 4,629 | **4,077** | 4,200 | 4,368 | 12,864 | 4,601 | **0,994** | 0,721 | 0,9555 | `BVAR` |
| **h=4Q (12M)** | `B1_AGR` | 31 | **10,541** | 11,656 | 10,917 | 10,911 | 13,478 | 10,840 | 1,028 | 0,554 | 0,6168 | `AR4` |
| **h=4Q (12M)** | `B4_CON` | 31 | 13,386 | **12,933** | 15,297 | 15,418 | 16,559 | 13,640 | 1,019 | 0,900 | 0,8299 | `BVAR` |
| **h=4Q (12M)** | `B5_LOG` | 31 | 18,109 | **16,645** | 19,823 | 20,291 | 29,342 | 19,384 | 1,070 | 0,612 | 0,1471 | `BVAR` |
| **h=4Q (12M)** | `B6_ITC` | 31 | 11,509 | **10,518** | 11,016 | 12,379 | 13,216 | 10,750 | **0,934** | 0,750 | 0,5667 | `BVAR` |
| **h=4Q (12M)** | `B8_SRV_FIN_B2B_PUB` | 31 | 4,692 | **4,473** | 4,564 | 5,274 | 5,566 | 4,591 | **0,978** | 0,760 | 0,7210 | `BVAR` |
| **h=8Q (24M)** | `VAB_TOTAL` | 27 | 2,674 | 2,402 | 1,960 | 2,432 | 2,552 | **1,747** | **0,653** | 0,570 | **0,0859** | `DFM` |
| **h=8Q (24M)** | `IND` | 27 | 10,742 | 8,407 | **7,203** | 10,350 | 12,758 | 8,882 | **0,827** | 0,605 | 0,3683 | `DFM` |
| **h=8Q (24M)** | `SRV_TOT` | 27 | 4,876 | 4,608 | **4,398** | 8,886 | 12,278 | 5,291 | 1,085 | 0,889 | 0,6384 | `DFM` |
| **h=8Q (24M)** | `B1_AGR` | 27 | 11,513 | 11,000 | **10,571** | 12,614 | 13,657 | 11,315 | **0,983** | 0,569 | 0,7822 | `DFM` |
| **h=8Q (24M)** | `B2_IND_C` | 27 | 13,572 | **9,638** | 9,641 | 12,895 | 15,827 | 11,367 | **0,838** | 0,564 | 0,3373 | `BVAR` |
| **h=8Q (24M)** | `B3_IND_BDE` | 27 | 18,287 | 16,179 | 18,149 | 13,760 | **12,664** | 14,344 | **0,784** | 0,627 | 0,3324 | `FA_GBDT` |
| **h=8Q (24M)** | `B4_CON` | 27 | 15,529 | **13,901** | 17,328 | 21,363 | 27,444 | 17,084 | 1,100 | 1,123 | 0,6882 | `BVAR` |
| **h=8Q (24M)** | `B5_LOG` | 27 | **17,845** | 18,935 | 19,207 | 25,774 | 25,391 | 20,182 | 1,131 | 0,573 | 0,1202 | `AR4` |
| **h=8Q (24M)** | `B6_ITC` | 27 | 11,973 | 11,132 | **10,510** | 12,809 | 15,680 | 11,522 | **0,962** | 0,845 | 0,5127 | `DFM` |
| **h=8Q (24M)** | `B7_SRV_COM_HORECA` | 27 | 9,718 | **7,301** | 7,446 | 9,618 | 19,816 | 8,559 | **0,881** | 0,681 | 0,5199 | `BVAR` |
| **h=8Q (24M)** | `B8_SRV_FIN_B2B_PUB` | 27 | 4,994 | 4,686 | 4,593 | **4,558** | 4,877 | 4,664 | **0,934** | 0,773 | **0,0262** | `ENetMIDAS` |

### 3.2 Full OOS (`2017Q1–2026Q3`, inclusiv șocul COVID) — sinteză
Sursă: [backtest_metrics_full_oos.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/results_real_backtest_2026-12-28/backtest_metrics_full_oos.csv) (`na = 0, inf = 0`).

- **`h = 1Q` (`n = 39`):** `VAB_TOTAL` `ENS = 3,406` vs `AR4 = 3,516` (`Theil-U = 0,969`); `B1_AGR` `ENS = 11,227` vs `12,701` (`0,884`, **`DM_p_HLN = 0,0127`**); `B8_SRV_FIN_B2B_PUB` `ENS = 4,205` vs `4,339` (`0,969`).
- **`h = 4Q` (`n = 36`):** `IND` `ENS = 8,431` vs `9,720` (`Theil-U = 0,867`); `B6_ITC` `ENS = 9,993` vs `10,686` (`0,935`); `B8_SRV_FIN_B2B_PUB` `ENS = 5,050` vs `5,230` (`0,966`); `B3_IND_BDE` `ENS = 16,650` vs `16,699` (`0,997`).
- **`h = 8Q` (`n = 32`):** `VAB_TOTAL` `ENS = 3,434` vs `3,973` (**`Theil-U = 0,864`, `DM_p_HLN = 0,0634`**); `IND` `ENS = 9,243` vs `10,477` (`0,882`); `B2_IND_C` `ENS = 11,780` vs `13,359` (`0,882`); `B3_IND_BDE` `ENS = 14,659` vs `17,628` (`0,832`); `B6_ITC` `ENS = 11,183` vs `11,511` (`0,971`); `B7_SRV_COM_HORECA` `ENS = 10,437` vs `11,016` (`0,947`); `B8_SRV_FIN_B2B_PUB` `ENS = 4,926` vs `5,164` (**`Theil-U = 0,954`, `DM_p_HLN = 0,0650`**).

---

## 4. Prognoză Reconciliată MinT-Shrink (`2026Q4–2028Q3`)

### 4.1 Traiectoria trimestrială (rate reale YoY %, reconciliate)
Sursă: [forecast_reconciled_quarterly_2026Q4_2028Q3.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/results_real_backtest_2026-12-28/forecast_reconciled_quarterly_2026Q4_2028Q3.csv).

| Trimestru | `VAB_TOTAL` | `IND` | `B2_IND_C` | `B3_IND_BDE` | `SRV_TOT` | `B6_ITC` | `B5_LOG` | `B7_COM_HOR` | `B8_FIN_PUB` | `B4_CON` | `B1_AGR` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2026Q4** *(Nowcast)* | **-0,46** | -5,22 | -7,64 | +4,34 | +0,34 | -0,61 | +3,82 | -1,60 | +0,51 | +1,78 | -1,44 |
| **2027Q1** | **+1,15** | -2,00 | -0,34 | -8,39 | +1,13 | +4,37 | +2,01 | +0,53 | +0,63 | +10,43 | +0,19 |
| **2027Q2** | **+1,66** | -0,34 | +1,65 | -7,86 | +1,80 | +7,60 | -0,54 | +3,13 | +1,03 | +6,14 | -6,20 |
| **2027Q3** | **+1,89** | -0,34 | +1,50 | -7,14 | +2,72 | +9,38 | +0,40 | +4,32 | +1,62 | +3,44 | -1,66 |
| **2027Q4** | **+2,10** | -1,12 | +1,26 | -10,55 | +3,24 | +11,00 | +0,55 | +5,72 | +1,82 | +2,07 | -4,25 |
| **2028Q1** | **+2,12** | -1,26 | +0,55 | -8,24 | +3,20 | +9,43 | +0,27 | +5,61 | +1,90 | +0,92 | -6,47 |
| **2028Q2** | **+2,04** | -2,68 | -1,05 | -8,80 | +3,32 | +10,83 | +3,39 | +4,47 | +1,96 | +2,69 | -4,76 |
| **2028Q3** | **+2,06** | -1,55 | -0,26 | -6,33 | +3,32 | +7,97 | +5,99 | +3,73 | +2,07 | +2,97 | -0,27 |

### 4.2 Agregare anuală implicită și contribuții la `VAB_TOTAL` (`pp`)
Sursă: [forecast_reconciled_annual_2026_2028.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/results_real_backtest_2026-12-28/forecast_reconciled_annual_2026_2028.csv).

| Sector | **2025** *(Realizat)* | **2026** *(3Q+Q4N)* | **2027** *(Prognoză)* | **2028** *(9L Prog.)* |
| :--- | :---: | :---: | :---: | :---: |
| **`VAB_TOTAL`** | **+0,79%** (`+0,79 pp`) | **-0,44%** (`-0,44 pp`) | **+1,75%** (`+1,75 pp`) | **+2,07%** (`+2,07 pp`) |
| `IND` (`B–E`) | -0,10% (`-0,02 pp`) | -3,85% (`-0,71 pp`) | -0,87% (`-0,16 pp`) | -1,85% (`-0,34 pp`) |
| ↳ `B2_IND_C` (Prelucrătoare) | -0,40% (`-0,06 pp`) | -4,17% (`-0,61 pp`) | +1,13% (`+0,16 pp`) | -0,31% (`-0,04 pp`) |
| ↳ `B3_IND_BDE` (Energie/Extracție) | +1,06% (`+0,04 pp`) | -2,44% (`-0,10 pp`) | -8,50% (`-0,34 pp`) | -7,64% (`-0,31 pp`) |
| `SRV_TOT` (`G–U`) | -0,20% (`-0,13 pp`) | -1,40% (`-0,93 pp`) | +2,28% (`+1,50 pp`) | +3,29% (`+2,23 pp`) |
| ↳ `B6_ITC` (`J62_J63`, derivat) | +5,16% (`+0,28 pp`) | -2,93% (`-0,17 pp`) | +8,20% (`+0,47 pp`) | +9,32% (`+0,55 pp`) |
| ↳ `B5_LOG` (`H`, derivat) | +0,69% (`+0,05 pp`) | -1,13% (`-0,08 pp`) | +0,57% (`+0,04 pp`) | +3,28% (`+0,25 pp`) |
| ↳ `B7_SRV_COM_HORECA` | -0,91% (`-0,13 pp`) | -2,88% (`-0,40 pp`) | +3,56% (`+0,48 pp`) | +4,58% (`+0,61 pp`) |
| ↳ `B8_SRV_FIN_B2B_PUB` | -0,85% (`-0,34 pp`) | -0,71% (`-0,28 pp`) | +1,31% (`+0,52 pp`) | +1,99% (`+0,81 pp`) |
| `B4_CON` (`F`) | +6,87% (`+0,75 pp`) | +8,05% (`+0,95 pp`) | +4,12% (`+0,52 pp`) | +2,49% (`+0,25 pp`) |
| `B1_AGR` (`A`) | +6,88% (`+0,20 pp`) | +8,53% (`+0,26 pp`) | -2,48% (`-0,08 pp`) | -1,71% (`-0,06 pp`) |

*Notă de aditivitate:* Suma trimestrială a contribuțiilor MinT este exactă la nivel de mașină (`<= 8,88e-16 pp` în memorie). La nivel anual agregat cu `PYP`/înlănțuire Laspeyres, diferența reziduală dintre `VAB_TOTAL` și suma celor 8 contribuții sub-sectoriale este `0,0004 pp` (2025), `0,0159 pp` (2026), `0,0122 pp` (2027) și `0,0161 pp` (2028) — un reziduu normal al efectului de pondere anuală / mix de prețuri relative.

### 4.3 Benzi de incertitudine Split Conformal 90% (`± pp YoY`, ex-COVID)

| Sector | `h = 1Q` | `h = 4Q` | `h = 8Q` |
| :--- | :---: | :---: | :---: |
| `VAB_TOTAL` | **±3,78** | **±4,65** | **±2,96** |
| `SRV_TOT` | ±5,36 | ±7,44 | ±9,13 |
| `B8_SRV_FIN_B2B_PUB` | ±6,72 | ±8,47 | ±7,91 |
| `IND` | ±11,92 | ±13,04 | ±18,21 |
| `B2_IND_C` | ±16,96 | ±19,48 | ±21,02 |
| `B3_IND_BDE` | ±15,91 | ±30,83 | ±26,04 |
| `B4_CON` | ±13,71 | ±24,68 | ±30,71 |
| `B6_ITC` | ±16,79 | ±17,13 | ±18,31 |
| `B1_AGR` | ±24,93 | ±19,05 | ±24,21 |
| `B5_LOG` | ±29,07 | ±40,08 | ±52,18 |

> [!WARNING]
> Benzile foarte largi pentru `B5_LOG` (`±29..52 pp`), `B4_CON` (`±14..31 pp`), `B3_IND_BDE` (`±16..31 pp`) și `B1_AGR` (`±19..25 pp`) reflectă volatilitatea istorică reală a seriilor trimestriale românești (de ex. `YOY_B5_LOG` a înregistrat vârfuri autentice de `+55,4%` în `2022Q3` și `+53,0%` în `2022Q2`, `std = 17,73%`).

---

## 5. Concluzii Metodologice și Recomandări pentru Versiunea v2

1. **Ponderare adaptivă a ansamblului (Performance-Based Pooling / Stacking):**
   - `FA_GBDT` pe eșantioane scurte (`T = 40..75`) suferă degradări vizibile la `h >= 4Q` pe sectoarele volatile (`SRV_TOT`, `B4_CON`, `B5_LOG`, `B7_SRV_COM_HORECA`: RMSFE `12,3–29,3 pp`), deși a câștigat `B3_IND_BDE` la `h = 8Q` (`12,664`) și `B4_CON` la `h = 1Q` (`8,329`).
   - În **v2**, se recomandă înlocuirea mediei egal-ponderate cu **ponderare invers-RMSFE/Softmax** pe fereastră rulantă (sau eliminarea/regularizarea severă a `FA_GBDT` pentru `h >= 4Q` unde `BVAR` și `DFM` domină clar).
2. **Îmbunătățirea predictorilor pentru `B5_LOG` (`H`) și `B3_IND_BDE`:**
   - `B5_LOG` (`H`) este singurul nod unde `AR4` bate `ENS` la toate orizonturile ex-COVID (`h = 1Q: DM_p = 0,0397`). Adăugarea de predictori lunari dedicați (trafic marfă port Constanța, tone-km rutier/feroviar Eurostat, tarife container/Baltic Dry și indice preț combustibil diesel) plus modelarea cu **shrinkage robust / Huber** ar trebui să reducă eroarea și lățimea benzilor Conformal.
   - Pentru `B3_IND_BDE`, verificarea structurală a prognozei negative (`-8,5%` în 2027, `-7,6%` în 2028) prin includerea explicită a capacităților energetice programate (hidro/solar/eolian/nuclear, producție gaze Neptun Deep) este prioritară înainte de utilizarea în decizii de politică/business.
3. **Actualizare de producție (`Q1 2027`):**
   - Re-rulați pipeline-ul după publicarea `2026Q4` de către INS/Eurostat (`namq_10_a10`), `2026-12` ANCPI și actualizarea `EA20_ESI` (seria folosită s-a oprit la `2025-12`).
