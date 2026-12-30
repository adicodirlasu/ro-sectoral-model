# Metodologie de Prognoză Sectorială pe Termen Scurt (12–24 Luni) pentru Economia României

Acest proiect conține un **pachet complet de Deep Research, metodologie econometrică + Machine Learning, arhitectură de date și blueprint executabil Python** pentru construirea de modele de prognoză pe termen scurt (**12–24 luni / 4–8 trimestre**) pentru cele **6 sectoare cheie ale economiei României**:

1. **Industrie** (`IND` = `B2_IND_C` Prelucrătoare + `B3_IND_BDE` Extractivă/Energie/Utilități)
2. **Servicii** (`SRV_TOT` = `G–U` / `G–V`, reconciliat contabil cu IT, Logistică, Comerț/HoReCa și Financiar/Imobiliar/B2B/Public)
3. **IT** (`B6_ITC` + model satelit **IT pur div. `62–63`** — mapare critică `CAEN Rev. 2: J` → `CAEN Rev. 3: K`)
4. **Logistică** (`B5_LOG` — `CAEN H`, div. `49–53`, incluzând șocul structural **Schengen terestru 2025Q1**)
5. **Construcții** (`B4_CON` — `CAEN F`, strategie bottom-up pe Rezidențial, Nerezidențial și Inginerești/PNRR)
6. **Agricultură** (`B1_AGR` — `CAEN A`, arhitectură cu comutare de regim: agro-meteo/satelitar pe `1–9L` vs. trend + Monte Carlo climatologic pe `10–24L`)

---

## Arhitectura End-to-End a Sistemului

```mermaid
flowchart LR
    D["Date Oficiale & Alternative<br/>INS TEMPO, Eurostat, BNR, MF,<br/>PMI/ESI, Transelectrica, ERA5/NDVI"] --> P["Armonizare & Spillovers<br/>CAEN Rev.2/Rev.3, JDemetra+,<br/>Matrice Leontief (naio_10_cp1700)"]
    P --> E["Pilon Econometric<br/>RA-DFM, U-MIDAS, MF-BVAR-SV,<br/>IO-Network VAR, ARDL-ECM"]
    P --> M["Pilon ML / Hibrid / DL<br/>sg-LASSO-MIDAS, FA-GBDT,<br/>MRF, Panel TFT / N-HiTS"]
    E --> C["Horizon-Specific Ensemble<br/>+ Split Conformal Prediction"]
    M --> C
    C --> R["Reconciliere MinT-Shrink (PYP)<br/>+ Chain-Linking + THieF"]
    R --> O["Forecast 12-24L Coerent<br/>Industrie, Servicii, IT, Logistica,<br/>Constructii, Agricultura -> VAB / PIB"]
```

---

## Harta Documentației și a Artefactelor

| Fișier | Conținut Principal |
| :--- | :--- |
| [Metodologie_Forecast_Sectorial_Romania_12_24_Luni.pdf](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/Metodologie_Forecast_Sectorial_Romania_12_24_Luni.pdf) | **Volumul Master PDF complet** (copertă executivă, cuprins cu paginare automată, sinteză, toate volumele 01–05 și Anexa Operațională cu rezultatele validate ale backtest-ului Python). |
| [pdf/](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/pdf) | Cele **5 volume individuale în format PDF** (`01_...pdf` până la `05_...pdf`), generate cu motorul vectorial nativ macOS din `reference_pipeline/pdf_renderer.swift` și `build_pdfs.py`. |
| [01_Deep_Research_Literatura_si_Contextul_Romaniei.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/01_Deep_Research_Literatura_si_Contextul_Romaniei.md) | Anatomia orizontului 12–24 luni (3 regimuri informaționale), sinteza literaturii academice (2004–2026: Giannone et al., Lenza-Primiceri, Goulet Coulombe, Babii-Ghysels-Striaukas, Wickramasuriya, N-HiTS, TFT), practica BNR/CNSP/BCE și **cele 7 particularități structurale ale României (2020–2027)**. |
| [02_Arhitectura_Datelor_CAEN_INS_Eurostat_Alternative.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/02_Arhitectura_Datelor_CAEN_INS_Eurostat_Alternative.md) | Arborele ierarhic anti-dublă contabilizare (11 noduri, 8 frunze, matricea $\mathbf{S}$), tabelul complet **CAEN Rev. 2 ↔ CAEN Rev. 3 (NACE Rev. 2.1)**, catalogul exact de matrici **INS TEMPO**, **Eurostat SDMX**, **BNR**, **MF**, date alternative și operatorul **Input-Output Leontief**. |
| [03_Modele_Econometrice_si_Machine_Learning_12_24L.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/03_Modele_Econometrice_si_Machine_Learning_12_24L.md) | Strategii multi-pas (*Iterativ / Direct / Joint*) și formularea matematică completă a celor **10 familii de modele** (5 econometrice + 5 ML/DL/hibride adaptate la *Small-T, High-P*), plus matricea comparativă. |
| [04_Playbook_Modelare_pe_Cele_6_Sectoare_Romania.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/04_Playbook_Modelare_pe_Cele_6_Sectoare_Romania.md) | Fișe tehnice de modelare pentru fiecare dintre cele **6 sectoare**: serie țintă, predictori *Tier 1/2/3* cu lag-uri optime, rupturi structurale specifice și modele *Champion / Challenger* pe `1–3L`, `4–12L` și `13–24L`. |
| [05_Metodologie_Integrata_Ansamblu_Reconciliere_si_Backtesting.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/05_Metodologie_Integrata_Ansamblu_Reconciliere_si_Backtesting.md) | Fluxul operațional în 7 etape, *Inverse-MSE Shrinkage Ensemble*, *Split Conformal Prediction*, **reconciliere `MinT-Shrink` pe PYP + *chain-linking* + `THieF`**, protocolul de backtesting *pseudo-real-time*, testele `Diebold-Mariano HLN` / `MCS`, stress-testing și roadmap MLOps în 16 săptămâni. |
| [config/ro_sectoral_schema.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/config/ro_sectoral_schema.json) | Configurația JSON formală: arborele ierarhic (11×8), matricea $\mathbf{S}$, maparea CAEN Rev. 2/Rev. 3, sursele INS/Eurostat/BNR/MF cu decalaje de publicare și matricea tehnică Leontief $\mathbf{A}$ calibrată pe structura României. |
| [reference_pipeline/sectoral_forecaster_ro.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Sectoral%20Model/reference_pipeline/sectoral_forecaster_ro.py) | Implementare Python de referință (rulabilă fără dependențe externe grele — doar `numpy`, `scipy`, `pandas`, `scikit-learn`) care demonstrează end-to-end: `LeontiefSpilloverBuilder`, `MixedFrequencyAligner`, `MinnesotaBVAR`, `DynamicFactorForecaster`, `StructuredElasticNetMIDAS`, `FactorAugmentedGBDT`, `HorizonEnsembleForecaster` (+ *Conformal Prediction*), `MinTShrinkReconciler` și testul `diebold_mariano_hln`. |

---

## Principii Metodologice Cheie (Sinteza Executivă)

1. **Coerența contabilă elimină dubla numărare:** `IT` (`B6_ITC`) și `Logistică` (`B5_LOG`) sunt sub-ramuri ale `Servicii` (`SRV_TOT`). Modelarea lor în arborele `11×8` și reconcilierea **MinT-Shrink** în prețurile anului precedent (PYP) garantează aditivitate exactă până la `VAB_TOTAL` și `PIB`.
2. **Tranziția CAEN Rev. 3 (1 ianuarie 2025):** Secțiunea IT/Telecom se separă curat în **noua Secțiune K** (`61–63`), Media/Editarea rămâne în **noua Secțiune J** (`58–60`), iar celelalte secțiuni de servicii se decalează cu o literă (`L` financiar, `M` imobiliar, `N` B2B). Folosirea de chei canonice interne este obligatorie.
3. **Econometrie + ML hibrid, nu „ML orb”:** Pe eșantioane macro scurte (`~80–110` trimestre), arhitectura optimă pentru `12–24L` este **`FA-GBDT`** (econometrie liniară pentru trend/extrapolare + arbori regularizați pe reziduuri pentru praguri, crize, fiscalitate și climă), combinată cu **`MF-BVAR-SV`**, **`RA-DFM`** și **`sg-LASSO-MIDAS`**.
4. **Comutare de regim pe Agricultură:** Pe `1–9L` (sezon curent) câștigă modelele neliniare fenologice (`SPEI`, `heat days > 35°C`, `NDVI`, `JRC MARS`); pe `10–24L` (sezon neînsămânțat) abordarea corectă este **trend stocastic + ansamblu climatologic Monte Carlo**.

---

## Rularea Pipeline-ului Python de Referință

Blueprint-ul executabil din `reference_pipeline/sectoral_forecaster_ro.py` rulează pe un panel sintetic calibrat pe dinamica reală a economiei României (2008Q1–2026Q4, incluzând șoc pandemic 2020Q2, șoc energetic 2022, secetă agricolă 2024Q3 și salt structural Schengen în Logistică 2025Q1), efectuează un backtest *expanding-window pseudo-real-time* pe `h = 4Q` (12 luni) și `h = 8Q` (24 luni), validează exactitatea contabilă MinT (`eroare < 1e-9`) și afișează prognoza reconciliată pe următoarele 8 trimestre:

```bash
python3 "reference_pipeline/sectoral_forecaster_ro.py"
```

*Notă:* Pentru conectarea la datele reale de producție, înlocuiți generatorul sintetic `generate_calibrated_romania_panel()` cu conectorii API către **INS TEMPO**, **Eurostat SDMX**, **BNR**, **MF** și **ERA5/NDVI**, respectând structura și cheile canonice din `config/ro_sectoral_schema.json`.
