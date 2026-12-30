# 05. Metodologie Integrată: Ansamblu, Reconciliere Ierarhică MinT-Shrink, Backtesting Pseudo-Real-Time și Guvernanță MLOps

> **Obiectivul volumului:** Integrarea tuturor componentelor din Volumele 01–04 într-un **pipeline operațional complet în 7 etape**, cu formularea matematică riguroasă pentru combinarea dependentă de orizont, *Split Conformal Prediction*, **reconcilierea contabilă MinT-Shrink pe prețurile anului precedent (PYP) + *chain-linking* Laspeyres**, reconcilierea temporală (**THieF**), protocolul de backtesting *pseudo-real-time*, testele statistice de acuratețe (`Diebold-Mariano HLN`, `MCS`) și roadmap-ul de implementare în 16 săptămâni.

---

## 1. Fluxul Operațional End-to-End în 7 Etape

```mermaid
flowchart TD
    S1["Etapa 1: Ingestie Automata & Vintage Store<br/>(INS TEMPO, Eurostat SDMX, BNR, MF, PMI/ESI, ERA5/NDVI)"]
    S2["Etapa 2: Armonizare CAEN Rev.2/Rev.3<br/>(Splicing, JDemetra+ Calendar Ortodox, Leontief A & L)"]
    S3["Etapa 3: Nowcasting Q0 & Ragged-Edge Completion<br/>(RA-DFM + U-MIDAS + Bridge Equations)"]
    S4["Etapa 4: Base Forecasts Multi-Orizont (h = 1..8Q / 1..24L)<br/>(Econometric: BVAR-SV, DFM, IO-VAR, ARDL | ML: sg-LASSO, FA-GBDT, TFT)"]
    S5["Etapa 5: Horizon-Specific Ensemble & Conformal Intervals<br/>(Inverse-MSE Shrinkage + Adaptive Conformal Prediction)"]
    S6["Etapa 6: Reconciliere Contabila & Temporala<br/>(MinT-Shrink pe PYP + Chain-Linking Laspeyres + THieF)"]
    S7["Etapa 7: Stress-Testing, SHAP/Shock Decomposition & Raportare<br/>(Baseline / Upside / Downside + Contributii p.p. la PIB)"]

    S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7
    S7 -.->|"Monitorizare & recalibrare lunara"| S1
```

### Rezumatul operațional al fiecărei etape
1. **Etapa 1 — Ingestie și Snapshot *Vintage*:** Fiecare rulare este etichetată cu o dată de *cutoff* $t_0$ (ex. `2026-12-15`). Baza de date stochează formatul bitemporal `(obs_period, release_date, vintage_id, value)` astfel încât orice backtest ulterior să poată reconstrui exact informația vizibilă în timp real.
2. **Etapa 2 — Armonizare & Feature Store:** Aplicarea automată a *splicing*-ului CAEN Rev. 2 ↔ Rev. 3 (chei canonice `B1_AGR`..`B8_SRV_FIN_B2B_PUB`), ajustarea sezonieră cu calendar ortodox românesc în `JDemetra+`, staționarizare, rotații Moving-Average (`MA2/MA4/MA8`) și calculul spillover-urilor Leontief $S^{\text{down}}_{i,t}$, $S^{\text{up}}_{i,t}$ din `naio_10_cp1700`.
3. **Etapa 3 — *Nowcasting* și Completarea *Ragged-Edge*:** `RA-DFM` estimează starea curentă a economiei pentru trimestrul în curs ($Q_0$) folosind toate datele lunare apărute până la $t_0$ (inclusiv PMI la `T+1` și ESI la `T-2`), furnizând o ancoră comună ne-contaminată de date lipsă pentru toate modelele trimestriale.
4. **Etapa 4 — Prognoze de Bază (*Base Forecasts*):** Fiecare din cele 11 noduri ierarhice ($N=11$: `VAB_TOTAL`, `IND`, `SRV_TOT` + 8 noduri frunză) primește prognoze brute $\hat{y}_{i,t+h}^{(m)}$ pentru toate modelele $m = 1..M$ selectate pe sector și orizont $h \in \{1..8Q\}$ (plus sub-modelul satelit `IT_PUR` `J62–63` și sub-modelele `Construcții` pe cele 3 segmente).
5. **Etapa 5 — Combinarea Dependentă de Orizont & Cuantile Conformal:** Agregarea modelelor pentru fiecare pereche `(nod i, orizont h)` și generarea intervalelor de încredere `P10–P90` și `P20–P80`.
6. **Etapa 6 — Reconciliere Contabilă (`MinT-Shrink`) și Temporală (`THieF`):** Asigurarea consistenței stricte `VAB_TOTAL = AGR + IND + CON + SRV_TOT` și `SRV_TOT = LOG + ITC + COM_HORECA + FIN_B2B_PUB`, plus coerența între prognozele lunare, trimestriale și anuale.
7. **Etapa 7 — Scenarii Condiționate, Explicabilitate și Raportare Executivă:** Simulări *what-if*, atribuirea contribuțiilor în puncte procentuale (`p.p.`) la creșterea VAB/PIB și generarea graficelor *fan-chart* + explicații economice via **SHAP** (pentru componenta ML) și **Historical Shock Decomposition** (pentru `MF-BVAR`).

---

## 2. Combinarea Multi-Model Dependentă de Orizont și Incerteză Calibrată

### 2.1. Inverse-MSE cu *Shrinkage* spre Ponderi Egale (Anti-Overfitting)
În literatura empirică (*Forecast Combination Puzzle*, Stock & Watson 2004; Timmermann 2006), estimarea neconstrânsă a ponderilor optime (ex. prin OLS sau optimizare cuvarianță pe eșantioane mici) pierde adesea în fața mediei simple din cauza zgomotului de estimare. Soluția robustă este **Inverse-MSE cu factor de contracție (*shrinkage*) $\kappa \in [0.25, 0.50]$ spre ponderi egale $1/M$**:

$$w_{i,h}^{(m)} = (1 - \kappa) \cdot \frac{\big(\text{MSE}_{i,h}^{(m)}\big)^{-\psi}}{\sum_{j=1}^{M} \big(\text{MSE}_{i,h}^{(j)}\big)^{-\psi}} + \kappa \cdot \frac{1}{M}, \qquad \psi \in [1, 2]$$

unde $\text{MSE}_{i,h}^{(m)}$ este calculat pe o **fereastră mobilă exponențial ponderată (*exponentially decaying*)** de erori strict *out-of-sample*:

$$\text{MSE}_{i,h}^{(m)}(t_0) = \frac{\sum_{s \in \mathcal{V}_{t_0}} \gamma^{t_0 - s}\, \big(e_{i,s,h}^{(m)}\big)^2}{\sum_{s \in \mathcal{V}_{t_0}} \gamma^{t_0 - s}}, \qquad \gamma \in [0.90, 0.96]$$

- **Efect practic:** Dacă un model neliniar (`FA-GBDT`) excelează recent într-un regim de șoc energetic sau secetă, ponderea sa crește rapid dar controlat, fără a elimina complet diversificarea adusă de modelele econometrice (`BVAR`, `DFM`).
- **Combinarea probabilistică (*Logarithmic / Linear Opinion Pool*):** Pentru densitățile predictive complete $p^{(m)}(y_{i,t+h})$, se recomandă *Linear Opinion Pool* (care păstrează cozi groase și bimodalitate în perioade de incertitudine structurală):
  $$p^{\text{ens}}(y_{i,t+h}) = \sum_{m=1}^{M} w_{i,h}^{(m)}\, p^{(m)}(y_{i,t+h})$$

### 2.2. *Split Conformal Prediction* pentru Intervale cu Acoperire Garantată
Pentru modelele punctuale ML (și chiar pentru ansamblul final), obținem intervale de predicție finite-sample `P(y ∈ [L, U]) ≥ 1 - α` fără a presupune normalitatea erorilor (esențial pentru România unde distribuțiile sectoriale au **cozi groase și asimetrie**, mai ales în **Agricultură** și **Industrie**!):
1. Pe setul de calibrare *out-of-sample* recent $\mathcal{C}_h$ de dimensiune $n_c$, calculăm scorurile de non-conformitate: $s_{t,h} = |y_{i,t+h} - \hat{y}_{i,t+h}^{\text{ens}}|$ (sau asimetric separat pentru coada stângă/dreaptă *Conformalized Quantile Regression*).
2. Calculăm cuantila ajustată pentru eșantion finit:
   $$\hat{q}_{i,h,1-\alpha} = \text{Quantile}_{\,\lceil (n_c + 1)(1 - \alpha) \rceil / n_c}\big(\{s_{t,h}\}_{t \in \mathcal{C}_h}\big)$$
3. Intervalul de predicție la nivel $1-\alpha$ (ex. `80%` → $\alpha=0.20$; `90%` → $\alpha=0.10$) este:
   $$\big[\,\hat{y}_{i,t+h}^{\text{ens}} - \hat{q}_{i,h,1-\alpha},\;\; \hat{y}_{i,t+h}^{\text{ens}} + \hat{q}_{i,h,1-\alpha}\,\big]$$
4. **Extensia adaptivă (*Adaptive Conformal Inference — ACI*, Gibbs & Candès 2021):** În regimuri de criză, $\alpha_t$ se ajustează online ($\alpha_{t+1} = \alpha_t + \gamma_{\text{ACI}}(\alpha - \mathbb{1}_{\text{miss},t})$), lărgind automat benzile atunci când erorile depășesc nivelul istoric și restrângându-le după stabilizare.

---

## 3. Reconcilierea Contabilă Cross-Secțională (`MinT-Shrink`) pe Volume Înlănțuite și Reconcilierea Temporală (`THieF`)

### 3.1. Formulare matematică `MinT-Shrink` (Wickramasuriya, Athanasopoulos & Hyndman, 2019)
Fie vectorul prognozelor de bază ne-reconciliate pentru cele $N = 11$ noduri ale ierarhiei la orizontul $h$:

$$\hat{\mathbf{y}}_{t+h} = \big(\hat{y}_{\text{VAB}},\; \hat{y}_{\text{IND}},\; \hat{y}_{\text{SRV}},\; \hat{y}_{B1},\; \dots,\; \hat{y}_{B8}\big)' \in \mathbb{R}^{11}$$

Căutăm proiecția optimă $\tilde{\mathbf{y}}_{t+h} = \mathbf{S}\mathbf{G}_h \hat{\mathbf{y}}_{t+h}$ care:
1. Respectă strict aditivitatea contabilă: $\tilde{\mathbf{y}}_{t+h} = \mathbf{S}\tilde{\mathbf{b}}_{t+h}$ (unde $\mathbf{S}$ este matricea $11 \times 8$ definită în Volumul 02);
2. Este nebiasată dacă prognozele de bază sunt nebiasate ($\mathbf{S}\mathbf{G}_h\mathbf{S} = \mathbf{S}$);
3. **Minimizează suma varianțelor erorilor tuturor nodurilor din ierarhie** ($\min_{\mathbf{G}_h} \text{Tr}\big[\text{Var}(\mathbf{y}_{t+h} - \mathbf{S}\mathbf{G}_h\hat{\mathbf{y}}_{t+h})\big]$).

Soluția analitică unică (**Minimum Trace — MinT**) este:

$$\tilde{\mathbf{y}}_{t+h} = \mathbf{S}\left(\mathbf{S}' \mathbf{W}_h^{-1} \mathbf{S}\right)^{-1} \mathbf{S}' \mathbf{W}_h^{-1} \hat{\mathbf{y}}_{t+h}$$

unde $\mathbf{W}_h = \mathbb{E}\big[\mathbf{e}_{t+h}\mathbf{e}_{t+h}'\big] \in \mathbb{R}^{11 \times 11}$ este matricea de covarianță a erorilor de prognoză ne-reconciliate. Pe eșantioane macro scurte, matricea de covarianță empirică $\hat{\mathbf{W}}_h$ este rău-condiționată sau aproape singulară; folosim **estimatorul Ledoit-Wolf / Schäfer-Strimmer (*MinT-Shrink*)**:

$$\mathbf{W}_h^{\text{shrink}} = \lambda_W \mathbf{D}_h + (1 - \lambda_W) \hat{\mathbf{W}}_h, \qquad \mathbf{D}_h = \text{diag}(\hat{\mathbf{W}}_h)$$

cu intensitatea optimă de contracție $\lambda_W \in [0, 1]$ determinată analitic (fără *hyperparameter tuning* ad-hoc!).

### 3.2. Protocolul Exact pentru Volume Înlănțuite (*Chain-Linked Volumes — SEC 2010*)
În statisticile INS/Eurostat (`CON106` / `namq_10_a10`), volumele exprimate la anul de referință (`2020=100`) **NU** sunt aditive. Aplicarea `MinT` direct pe indici `2020=100` sau pe rate `QoQ%` introduce erori contabile! **Procedura corectă în 4 pași:**

1. **Conversia în niveluri PYP (*Previous Year Prices*):** Din fiecare rată prognozată $\hat{g}_{i,t+h}$ și nivelul nominal din anul anterior $\bar{Y}_{i,\text{an}(t+h)-1}^{\text{cur}}$, construim valorile prognozate în prețurile medii ale anului precedent:
   $$\hat{Y}_{i,t+h}^{\text{PYP}} = \bar{Y}_{i,\text{an}(t+h)-1}^{\text{cur}} \cdot \frac{\hat{I}_{i,t+h}^{\text{ref}}}{\hat{I}_{i,\text{an}(t+h)-1}^{\text{ref}}}$$
   *(În unități PYP, `VAB_TOTAL` este **matematic exact** egal cu suma celor 8 ramuri frunză, iar `SRV_TOT` este exact egal cu suma celor 4 sub-ramuri de servicii!)*
2. **Reconcilierea `MinT-Shrink` în niveluri PYP:** Aplicăm proiecția $\tilde{\mathbf{Y}}_{t+h}^{\text{PYP}} = \mathbf{S}(\mathbf{S}'(\mathbf{W}_h^{\text{shrink}})^{-1}\mathbf{S})^{-1}\mathbf{S}'(\mathbf{W}_h^{\text{shrink}})^{-1}\hat{\mathbf{Y}}_{t+h}^{\text{PYP}}$.
3. **Recalcularea contribuțiilor exacte la creștere (în puncte procentuale, `p.p.`):**
   $$\text{Contrib}_{i,t+h}^{\text{p.p.}} = 100 \cdot \frac{\tilde{Y}_{i,t+h}^{\text{PYP}} - Y_{i,t+h-4}^{\text{cur}}}{\sum_{j=1}^{8} Y_{j,t+h-4}^{\text{cur}}}$$
   *(Suma contribuțiilor tuturor ramurilor frunză egalează **exact** creșterea `VAB_TOTAL` la ultima zecimală!)*
4. **Înlănțuirea Laspeyres (*Annual Overlap*)** pentru raportarea seriilor `2020=100` și a ratelor `QoQ%` / `YoY%`.

### 3.3. Reconcilierea Temporală (`THieF`, Athanasopoulos et al., 2017)
Atunci când dorim consistență între prognozele lunare (`STS`), trimestriale (`VAB`) și anuale (ținta de PIB/VAB anual din scenariul macro), folosim matricea de agregare temporală $\mathbf{S}_{\text{temp}}$ pentru un an complet:

$$\mathbf{S}_{\text{temp}} = \begin{bmatrix}
1 & 1 & 1 & 1 & 1 & 1 & 1 & 1 & 1 & 1 & 1 & 1 \\
1 & 1 & 1 & 0 & 0 & 0 & 0 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 1 & 1 & 1 & 0 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & 0 & 0 & 1 & 1 & 1 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & 0 & 0 & 0 & 0 & 0 & 1 & 1 & 1 \\
& & & & & \mathbf{I}_{12} & & & & & &
\end{bmatrix} \in \mathbb{R}^{17 \times 12}$$

unde rândul 1 = `Anual`, rândurile 2–5 = `T1..T4`, rândurile 6–17 = `L1..L12`. Aplicând același operator `MinT` (sau *structural scaling*), prognozele de înaltă frecvență și cele anuale devin 100% coerente. *(Pentru indici, operatorul se aplică pe variațiile absolute sau log-aproximat pe ratele de creștere).*

---

## 4. Protocolul Riguros de Backtesting *Pseudo-Real-Time* și Teste Statistice

### 4.1. Reguli Anti-Leakage Obligatorii
1. **Fereastră în expansiune (*Expanding Window*):** Antrenarea începe cu un minim istoric (ex. `2008Q1–2016Q4`, $T_0 \ge 36$ trimestre) și avansează cu câte 1 trimestru până la sfârșitul eșantionului. *Alternativ*, în perioade de derivă structurală se testează *Rolling Window* (ex. 12 ani) vs. *Expanding Window* cu *forgetting factor*.
2. **Purge Gap egal cu orizontul + decalajul de publicare:** La originea de prognoză $t_0$ pentru ținta $y_{t_0+h}$, nicio observație cu `release_date > t_0` nu poate intra în antrenament, în ajustarea sezonieră, în standardizare (`StandardScaler`), în extragerea PCA/DFM sau în reziduurile OOF ale `FA-GBDT`.
3. **Evaluare separată pe regimuri:** Raportăm rezultatele pe:
   - *Eșantion complet* (`2017Q1–2026Q4`);
   - *Regim normal* (excluzând `2020Q2–2021Q1`);
   - *Regim de stres / șocuri* (`2020Q2–2021Q1`, `2022Q2–2023Q1` șoc energetic, `2024Q3` secetă, `2025Q1` fiscal + Schengen).

### 4.2. Indicatori de Performanță (KPIs) și Teste Formale

| Metrică / Test | Formulă / Definiție | Criteriu de Succes / Țintă |
| :--- | :--- | :--- |
| **RMSFE Relativ (Theil's U)** | $\text{RMSFE}_{\text{model}}(h) / \text{RMSFE}_{\text{AR(4)}}(h)$ | `< 0.85` pe `h=1..4Q` (`3–12L`); `< 0.92` pe `h=5..8Q` (`15–24L`) |
| **MASE** (*Mean Absolute Scaled Error*) | $\text{MAE}_{\text{model}}(h) / \text{MAE}_{\text{naive sezonier}}$ | `< 1.0` (elimină explozia MAPE când VAB crește cu `~0%`!) |
| **Directional Accuracy (Pesaran-Timmermann)** | Proporția predicțiilor corecte pentru semnul $\Delta g_{i,t+h}$ (accelerare / încetinire) | `> 60%` semnificativ statistic ($p < 0.10$) |
| **CRPS** (*Continuous Ranked Probability Score*) | $\int_{-\infty}^{\infty} \big(F_t(z) - \mathbb{1}_{y_t \le z}\big)^2 dz$ | Cel mai mic dintre modele — evaluează simultan acuratețea și calibrarea intervalelor |
| **PICP (`80%` / `90%`)** | Procentul realizărilor care cad în intervalul *Conformal* | `PICP_80 ∈ [75%, 85%]`, `PICP_90 ∈ [85%, 95%]` |
| **Diebold-Mariano cu corecția HLN** | Testează $H_0: \mathbb{E}[d_t] = 0$, unde $d_t = e_{1,t}^2 - e_{2,t}^2$, cu varianța **Newey-West HAC** (truncare $h-1$) și multiplicatorul finit **Harvey-Leybourne-Newbold**: $S_1 = \sqrt{\frac{T + 1 - 2h + h(h-1)/T}{T}} \cdot \text{DM}$, comparat cu $t_{T-1}$ | Demonstrează dacă ML/Ensemble bate *semnificativ statistic* benchmark-ul econometric ($p < 0.05$) |
| **Model Confidence Set (MCS, Hansen et al. 2011)** | Elimină iterativ modelele statistic inferioare până rămâne setul $\hat{\mathcal{M}}_{90\%}^*$ | Identifică obiectiv setul de modele care intră în ansamblu |

---

## 5. Stress-Testing, Analiza de Scenarii și Explicabilitate Executivă

Un sistem instituțional trebuie să răspundă nu doar la *„care este prognoza de bază?”*, ci și la *„ce se întâmplă cu fiecare din cele 6 sectoare dacă...?”*:

### 5.1. Matricea Scenariilor Exogene Standard (Orizont 24 Luni)

| Scenariu | Cerere Externă (Germania / EZ) | Energie (OPCOM / TTF) | Politică Monetară (BNR / IRCC) | Fiscal & Fonduri UE (PNRR / CFM) | Agro-Meteo (Anul Următor) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Baseline** | Traiectoria curentă BCE | Forward curve piață | Traiectorie implicită consens | Buget aprobat + absorbție PNRR 80–85% | Medie climatologică (`SPEI = 0`) |
| **Downside / Stagflație UE** | `-1.5 p.p.` față de baseline | `+40%` șoc gaz/electricitate | `+100 bps` mai sus | Întârziere PNRR/CFM `-25%` | Secetă moderat-severă (`SPEI = -1.2`, T3) |
| **Upside / Reindustrializare & Absorbție** | `+1.0 p.p.` rebound auto DE | `-20%` stabilizare energie | `-75 bps` relaxare accelerată | Absorbție accelerată + boom Schengen | An agricol favorabil (`SPEI = +0.6`) |

*Mecanism tehnic:* În **`MF-BVAR`**, scenariile se implementează prin **prognoze condiționate Waggoner-Zha** (calculând șocurile structurale minime compatibile cu traiectoria exogenă impusă). În **`FA-GBDT`** și **`TFT`**, valorile exogene sunt injectate direct în vectorul de stare/covariabile viitoare și propagate în rețea prin operatorul Leontief $\mathbf{L}$ + reconciliere `MinT-Shrink`.

### 5.2. Explicabilitate pentru Comitetul Executiv
- **Pentru componenta econometrică:** *Historical & Forecast Shock Decomposition* — descompunerea abaterii prognozei față de medie în contribuții de la: *cerere externă*, *politică monetară*, *energie*, *fiscal/PNRR*, *meteo* și *dinamică proprie*.
- **Pentru componenta ML (`FA-GBDT`):** Valori **SHAP (*SHapley Additive exPlanations*)** agregate pe cele 6 grupuri economice de feature-uri, afișând clar *de ce* corecția neliniară ML ridică sau coboară prognoza față de modelul liniar.

---

## 6. Guvernanță MLOps, Calendar Lunar de Rulare și Roadmap (16 Săptămâni)

### 6.1. Calendarul Operațional Lunar (Sincronizat cu Statisticile Oficiale)

| Ziua din lună | Declanșator (Release Data) | Acțiune Automată a Pipeline-ului |
| :---: | :--- | :--- |
| **`Z + 1`** | **BCR Romania Manufacturing PMI** (S&P Global) | Actualizare `RA-DFM` + nowcast **Industrie** (`Q0`). |
| **`Z + 12`** | **IPC România** (INS) | Recalculare salarii reale, deflatare provizorie, actualizare **Servicii**. |
| **`Z + 25–28`** | **Credit BNR** + **Execuția bugetară MF** + **ESI DG ECFIN** | Actualizare nowcast **Construcții** (Inginerești/Rez.) și **Servicii**. |
| **`Z + 40–45`** | **Valul *Hard Data* INS:** `IND104`, `IND102`, `CNS105`, `COM102B`, `PSC108`, `FOM105/106`, **BNR BoP (IT & Transport)** + **JRC MARS** (în sezon) | **Rulare completă:** toate modelele `E1–E5`, `M1–M4` → Ensemble → `MinT-Shrink` → Scenarii → Raport Executiv PDF/Dashboard. |
| **`T + 65` / `T + 95`** | **INS `CON106` (Provizoriu 1 / Provizoriu 2 VAB)** | Arhivare *vintage*, re-estimare backtest *pseudo-real-time*, recalibrare ponderi ensemble și detectare *data drift* / *concept drift*. |

### 6.2. Roadmap de Implementare în 4 Faze (16 Săptămâni)

| Fază | Durată | Livrabile Tehnice | Criteriu de Validare (Gate) |
| :--- | :---: | :--- | :--- |
| **Faza 1: Fundație Date & Ierarhie** | Săpt. `1–4` | Conectori automați INS TEMPO, Eurostat SDMX, BNR, MF, ERA5/NDVI; depozit bitemporal *vintage*; *splicing* CAEN Rev. 2 ↔ Rev. 3; `JDemetra+` calendar ortodox; matrice `naio_10_cp1700`. | Serii curate 2005–2026 fără *gaps* neexplicate; verificare exactă aditivitate PYP. |
| **Faza 2: Nucleul Econometric Baseline** | Săpt. `5–8` | Implementare `AR(4)` benchmark, `RA-DFM` (nowcast), `MF-BVAR-SV` (priori GLP + scalare Lenza-Primiceri), `IO-Network VAR`, `ARDL-ECM` și **MinT-Shrink**. | Backtest *pseudo-real-time* complet; `Theil's U < 0.90` pe `h=1..4Q` la nivel `VAB_TOTAL`, `IND` și `SRV_TOT`. |
| **Faza 3: Pilonul ML & Modele Sectoriale Specializate** | Săpt. `9–12` | `sg-LASSO-MIDAS`, `FA-GBDT` (`LightGBM`/`HistGBDT` cu constrângeri monotone), sub-model fenologic **Agricultură** (`SPEI`/`NDVI`/`JRC MARS`), model 3-segmente **Construcții**, satelit **IT pur (`J62–63`)** și `TFT/N-HiTS` panel CEE-4. | Testul `Diebold-Mariano HLN` demonstrează câștig semnificativ al ansamblului hibrid față de `MF-BVAR` simplu în perioade de șoc și pe `B1_AGR` / `B4_CON` / `B6_ITC`. |
| **Faza 4: Industrializare MLOps, Scenarii & UI** | Săpt. `13–16` | Orchestrare automată (Airflow / Prefect), monitorizare drift & `PICP` Conformal, modul de scenarii condiționate Waggoner-Zha, raport executiv și dashboard interactiv. | Rulare autonomă lunară end-to-end `< 30 min`, cu trasabilitate completă a *vintage*-urilor și audit al contribuțiilor. |
