# 03. Modele Econometrice și de Machine Learning pentru Orizontul 12–24 Luni

> **Obiectivul volumului:** Formalizarea matematică completă a celor **10 familii de modele** (5 econometrice + 5 ML/DL/hibride) adaptate regimului specific datelor macroeconomice românești (**Small-$T$, High-$P$**: ~80–120 trimestre disponibile, 50–150 predictori de frecvență mixtă și șocuri structurale severe). Fiecare familie include ecuația de bază, procedura de estimare/regularizare, avantajele și limitele pe sub-orizonturile `[1–3L]`, `[4–12L]` și `[13–24L]`.

---

## 1. Strategii Multi-Pas pentru Orizontul 12–24 Luni (`h = 1..8` trimestre)

Alegerea strategiei de generare a prognozei multi-pas influențează eroarea de prognoză pe termen de 12–24 luni la fel de mult ca alegerea algoritmului în sine:

| Strategie | Formulare Matematică | Avantaj Principal | Risc Major | Recomandare în Arhitectură |
| :--- | :--- | :--- | :--- | :--- |
| **1. Iterativă / Recursivă** | Estimezi $y_{t+1} = f(\mathbf{x}_t) + \varepsilon_{t+1}$ și iterezi: $\hat{y}_{t+h} = f(\hat{\mathbf{x}}_{t+h-1})$ | Folosește eficient toate observațiile; păstrează coerența dinamică între orizonturi (ex. în `BVAR`, `VECM`, `DFM`). | Acumularea rapidă a bias-ului de specificare dacă modelul de un pas este ușor greșit specificat sau are rupturi structurale. | **Ideală pentru:** `MF-BVAR-SV`, `DFM`, `IO-VAR` și `VECM` pe $h = 1..8Q$. |
| **2. Directă (*Direct Multi-Horizon*)** | Estimezi câte un model separat $f_h$ pentru fiecare orizont $h$: $y_{t+h} = f_h(\mathbf{x}_t) + \varepsilon_{t+h}$ | Robustă la misspecificare dinamică; permite selecția naturală a altor predictori pe $h=1Q$ vs. $h=8Q$ (ex. comenzi vs. dobânzi). | Pierdere de grade de libertate ($T - h$), autocorelare MA($h-1$) a erorilor și lipsa de netezime între $\hat{y}_{t+h}$ și $\hat{y}_{t+h+1}$. | **Ideală pentru:** `sg-LASSO-MIDAS`, `ElasticNet`, `LightGBM / HistGBDT`, `FA-GBDT`. |
| **3. DirRec (Hibrid)** | $y_{t+h} = f_h(\mathbf{x}_t, \hat{y}_{t+1}, \dots, \hat{y}_{t+h-1}) + \varepsilon_{t+h}$ | Combină flexibilitatea *direct* cu memoria dinamică a traiectoriei. | Risc de supra-ajustare sever pe $T \approx 80$ și propagare de zgomot în modelele cu arbori. | Utilizare limitată (doar pentru comparație internă în `FA-GBDT`). |
| **4. Joint Multi-Output** | Estimezi simultan vectorul $\big(y_{t+1}, \dots, y_{t+H}\big)' = \mathbf{F}_\theta(\mathbf{x}_t) + \boldsymbol{\varepsilon}_t$ | Exploatează covarianța dintre orizonturi; garantează traiectorii netede și învață reprezentări comune. | Necesită volum mare de date — fezabil **doar** în regim *global panel* (*cross-learning*). | **Ideală pentru:** `N-HiTS` și `TFT` antrenate pe panelul `namq_10_a64` / **CEE-4**. |

---

## 2. Pilonul Econometric (5 Familii Structurale și Statistice)

### E1. SARIMAX și ARDL / VECM (Modelare cu Corecția Erorii)

Pentru sectoarele ancorate în relații economice de echilibru pe termen lung (**Servicii** cu masa salarială reală și consumul privat; **Industrie** cu cererea externă a Zonei Euro; **Construcții rezidențiale** cu venitul disponibil și costul finanțării), modelul **ARDL($p, q_1, \dots, q_k$) rescris în forma ECM (*Error Correction Model*)** este:

$$\Delta \ln Y_{i,t} = c_i - \underbrace{\alpha_i \left(\ln Y_{i,t-1} - \boldsymbol{\beta}_i' \ln \mathbf{Z}_{i,t-1}\right)}_{\text{Termenul de corecție a erorii (EC)}} + \sum_{l=1}^{p-1} \phi_{i,l} \Delta \ln Y_{i,t-l} + \sum_{j=1}^{k}\sum_{l=0}^{q_j-1} \boldsymbol{\gamma}_{ij,l} \Delta \ln Z_{ij,t-l} + \boldsymbol{\delta}_i' \mathbf{D}_t + \varepsilon_{i,t}$$

unde $\alpha_i \in (0, 1)$ este viteza de ajustare către echilibrul de termen lung, iar $\mathbf{D}_t$ include regresorii de calendar ortodox și variabilele de intervenție fiscală/structurală (`2020Q2`, `2025Q1`).
- **Diagnostic obligatoriu:** testul Bounds Pesaran-Shin-Smith (PSS) pentru cointegrare, testul Breusch-Godfrey pentru autocorelare și stabilitatea CUSUM/CUSUMSQ.
- **Forță:** Cel mai stabil model interpretabil pe **12–24 luni** pentru relații cointegrate și analize *what-if* de politică monetară/fiscală.
- **Limită:** Nu poate gestiona mai mult de 4–6 variabile explicative simultan și suferă pe *ragged-edge* fără cuplare la un model lunar.

### E2. Bridge Equations, MIDAS și U-MIDAS

Pentru a lega indicatorii lunari ($x_{j, m}$, cu $m = 3t, 3t-1, 3t-2$ aferente trimestrului $t$) de VAB trimestrial ($y_{i,t}$), definim regresia **MIDAS** la orizontul trimestrial $h$:

$$y_{i, t+h} = \mu_{i,h} + \sum_{l=1}^{p} \phi_{i,h,l} y_{i, t+h-l} + \sum_{j=1}^{J} \beta_{i,h,j} \sum_{k=0}^{K_j} w\big(k;\, \boldsymbol{\theta}_j\big)\, x_{j,\, m_0 - k} + \varepsilon_{i, t+h}$$

unde funcția de ponderare **Beta** (sau **Exponential Almon**) impune o curbă netedă cu doar 2 parametri $(\theta_1, \theta_2)$:

$$w(k;\, \theta_1, \theta_2) = \frac{f\!\left(\frac{k+1}{K+2};\, \theta_1, \theta_2\right)}{\sum_{s=0}^{K} f\!\left(\frac{s+1}{K+2};\, \theta_1, \theta_2\right)}, \qquad f(u; a, b) = \frac{u^{a-1}(1-u)^{b-1}\Gamma(a+b)}{\Gamma(a)\Gamma(b)}$$

În varianta **U-MIDAS** (*Unrestricted MIDAS*, Foroni et al., 2015), atunci când $m = 3$ și $K$ este mic (3–6 luni), ponderile $w(k)$ sunt lăsate libere ($b_{j,k}$), estimarea reducându-se la o regresie liniară (sau Ridge/ElasticNet) stabilă și ultra-rapidă.
- **Forță:** Excelent pe **`h = 0..2` trimestre** (*nowcasting* și următorul trimestru), zero pierdere de informație intra-trimestrială.
- **Limită:** Acuratețea se degradează rapid peste $h = 3$ trimestre în lipsa unei dinamici sistemice pentru predictori.

### E3. Mixed-Frequency Bayesian VAR cu Volatilitate Stochastică (`MF-BVAR-SV`)

Un VAR cu $n$ variabile (mix de serii trimestriale VAB și serii lunare cheie) și $p$ lag-uri:

$$\mathbf{y}_t = \mathbf{c} + \sum_{l=1}^{p} \mathbf{A}_l \mathbf{y}_{t-l} + \mathbf{C} \mathbf{d}_t + \boldsymbol{\varepsilon}_t, \qquad \boldsymbol{\varepsilon}_t \sim \mathcal{N}\!\left(\mathbf{0},\, s_t^2 \boldsymbol{\Sigma}_t\right)$$

unde:
1. **Priorul Minnesota / Litterman** (conjugat Normal-Inverse-Wishart) penalizează coeficienții cu atât mai mult cu cât lag-ul $l$ este mai mare și pentru ecuațiile încrucișate:
   $$\mathbb{E}\big[(A_l)_{ij}\big] = \begin{cases} \delta_i & \text{dacă } l=1,\, i=j \\ 0 & \text{altfel} \end{cases}, \qquad \text{Var}\big[(A_l)_{ij}\big] = \begin{cases} \dfrac{\lambda_1^2}{l^{2\lambda_3}} & \text{dacă } i=j \\[8pt] \dfrac{\lambda_1^2 \lambda_2^2}{l^{2\lambda_3}} \cdot \dfrac{\sigma_i^2}{\sigma_j^2} & \text{dacă } i \neq j \end{cases}$$
   (pentru serii în diferențe staționare, $\delta_i = 0$ — *white noise prior*; pentru serii în nivel/log-nivel, $\delta_i = 1$ — *random walk prior*).
2. **Priorii macroeconomici adiționali (Giannone, Lenza & Primiceri, 2015):** *Sum-of-Coefficients (SOC)*, controlat de $\lambda_4$ (împinge suma lag-urilor proprii spre 1 pentru a stabiliza prognozele pe 12–24 luni), și *Dummy-Initial-Observation (DIO)*, controlat de $\lambda_5$ (admite relații comune de cointegrare). Toți hiperparametrii $(\lambda_1, \dots, \lambda_5)$ sunt selectați optim maximizând **marginal likelihood-ul** $\log p(\mathbf{Y} \mid \boldsymbol{\lambda})$.
3. **Volatilitate Stochastică (SV) & Scalare Pandemică (Lenza & Primiceri, 2022):** Factorul de scalare $s_t$ (`s_t = 1` în perioade normale; `s_t > 1` estimat bayesian în `2020Q2–2020Q3` și în trimestrele de șoc energetic extrem) împiedică distorsiunea coeficienților $\mathbf{A}_l$ de către outlieri istorici.
4. **Frecvența mixtă:** Seriile trimestriale observate doar în lunile $3, 6, 9, 12$ sunt legate de variabila latentă lunară prin filtrul **Cartier-Kohn / Gibbs Sampler** cu constrângerea liniară Mariano–Murasawa:
   $$y^Q_{t} = \frac{1}{3} y^M_t + \frac{2}{3} y^M_{t-1} + y^M_{t-2} + \frac{2}{3} y^M_{t-3} + \frac{1}{3} y^M_{t-4}$$
- **Forță:** **Motorul econometric central („calul de povară”)** pentru prognoza coerentă multi-variabilă pe **4–24 luni**, oferind nativ densități predictive și prognoze condiționate pe scenarii externe (Waggoner-Zha: ex. traiectoria PIB Zona Euro, rata BNR, Brent).

### E4. Dynamic Factor Models (`MF-DFM` și `RA-DFM` în stil BNR)

Presupunem un panel extins de $N \in [40, 120]$ serii lunare și trimestriale staționarizate și standardizate $\mathbf{x}_t$:

$$\begin{aligned}
\mathbf{x}_t &= \boldsymbol{\Lambda} \mathbf{f}_t + \boldsymbol{\xi}_t, & \boldsymbol{\xi}_t &\sim \mathcal{N}(\mathbf{0}, \mathbf{R}) \quad \text{(ecuația de măsură)}\\
\mathbf{f}_t &= \sum_{l=1}^{p} \boldsymbol{\Phi}_l \mathbf{f}_{t-l} + \mathbf{u}_t, & \mathbf{u}_t &\sim \mathcal{N}(\mathbf{0}, \mathbf{Q}) \quad \text{(tranziția factorilor latenți)}\\
\xi_{j,t} &= \rho_j \xi_{j,t-1} + e_{j,t} & & \text{(autocorelarea componentei idiosincratice)}
\end{aligned}$$

Structura de bloc a matricei de încărcări $\boldsymbol{\Lambda}$ separă explicit: *(1) Factorul Global / Zona Euro*, *(2) Factorul Real Intern (RO)*, *(3) Factorul Financiar/Credit*, *(4) Factorul Sondaje (PMI/ESI)* și *(5) Factorul Piața Muncii*. Estimarea se face cu **algoritmul EM + filtrul Kalman / smoother-ul Rauch-Tung-Striebel**, care gestionează natural orice configurație de date lipsă (*ragged-edge*).

**Extensia Release-Augmented (`RA-DFM`, utilizată de BNR):** Pentru VAB-ul INS al trimestrului $t$, introducem în vectorul $\mathbf{x}_t$ edițiile succesive ca variabile distincte: $y_{i,t}^{\text{Semnal}}, y_{i,t}^{\text{P1}}, y_{i,t}^{\text{P2}}, y_{i,t}^{\text{Def}}$. Acestea încarcă aceeași stare latentă reală $f_{i,t}^{\text{true}}$ cu erori de măsură specifice fiecărei revizuiri ($\sigma_{\text{P1}}^2 > \sigma_{\text{P2}}^2 > \sigma_{\text{Def}}^2$) și bias de revizuire estimabil $\mu_{i}^{(v)}$, transformând istoricul de revizuiri INS într-un avantaj informațional.
- **Forță:** Cel mai puternic model de **nowcasting (`Q0`)** și *news decomposition* transparent.

### E5. Input-Output Network VAR (`IO-VAR` / `GNAR`)

Pentru a integra direct rețeaua de dependențe inter-industriale ale României din `naio_10_cp1700` fără a exploda numărul de parametri ($K^2 p = 64p$ în VAR nerestricționat!), restricționăm ecuația fiecărui sector $i \in \{1..8\}$:

$$g_{i,t} = c_i + \sum_{l=1}^{p} \alpha_{i,l}\, g_{i,t-l} + \sum_{l=1}^{p} \beta^{\text{down}}_{i,l}\, \underbrace{\sum_{j \neq i} w^{\text{row}}_{ij}\, g_{j,t-l}}_{\text{Cerere downstream Leontief}} + \sum_{l=1}^{p} \beta^{\text{up}}_{i,l}\, \underbrace{\sum_{j \neq i} w^{\text{col}}_{ji}\, \pi_{j,t-l}}_{\text{Cost upstream Leontief}} + \boldsymbol{\gamma}_i' \mathbf{z}_t^{\text{ext}} + \varepsilon_{i,t}$$

unde $\mathbf{z}_t^{\text{ext}}$ conține șocurile externe din **FIGARO** (cererea industrială Germania/UE, energie). Astfel, pentru 8 sectoare și $p=2$, numărul de parametri per ecuație scade de la **17 la 7**, crescând substanțial precizia pe orizonturile **6–24 luni** (în special pentru **Logistică**, **Industrie prelucrătoare** și **Energie**).

---

## 3. Pilonul Machine Learning, Regularizare și Deep Learning (5 Familii Adaptate la *Small-T*)

### M1. Regularizare Structurată de Dimensiune Mare: `ElasticNet` & `sg-LASSO-MIDAS`

În regimul cu mulți predictori lunari ($P > 60$) și eșantion scurt ($T \approx 80$–$100$ trimestre), estimatorul **sparse-group LASSO-MIDAS** (Babii, Ghysels & Striaukas, 2022) proiectează lag-urile fiecărui indicator lunar $j$ pe $K_L$ **polinoame ortogonale Legendre** ($P_0, P_1, P_2, P_3$) și rezolvă problema convexă:

$$\hat{\boldsymbol{\beta}}_{h} = \arg\min_{\boldsymbol{\beta}} \left\{ \frac{1}{T} \sum_{t=1}^{T} \left(y_{i,t+h} - \mathbf{x}_t' \boldsymbol{\beta}\right)^2 + \lambda \left[ \alpha \|\boldsymbol{\beta}\|_1 + (1-\alpha) \sum_{g=1}^{G} \sqrt{|g|}\,\|\boldsymbol{\beta}_g\|_2 \right] \right\}$$

- **Rolul celor două penalizări:** Termenul de grup $(1-\alpha)\|\boldsymbol{\beta}_g\|_2$ decide dacă un întreg indicator macroeconomic (ex. *comenzi noi export* sau *indicele Ifo*) este relevant pentru sectorul $i$; termenul $\ell_1$ ($\alpha\|\boldsymbol{\beta}\|_1$) elimină polinoamele superioare zgomotoase (forțând netezimea curbei de lag).
- **Calibrare CV pentru serii de timp:** Hiperparametrii $(\lambda, \alpha)$ se selectează prin **Blocked Rolling-Origin Cross-Validation** (cu *purge gap* $= h$ trimestre), niciodată prin *random K-fold*!
- **Forță:** Cel mai performant model liniar-penalizat pentru `h = 1..4Q` pe date cu **cozi groase** (IT, Logistică, Industrie).

### M2. Arbori Boosted (`LightGBM` / `XGBoost` / `CatBoost` / `HistGBDT`) & `Macro Random Forest`

Arborii de decizie surprind natural **efectele de prag și interacțiunile neliniare** (ex. `secetă SPEI < -1.5` **AND** `temperatură > 35°C în iulie`; `IRCC > 5.5%` **AND** `scădere venit real`). Însă pe eșantioane macro mici trebuie impuse **patru reguli obligatorii anti-overfitting**:
1. **Țintă staționarizată + incapacitatea de extrapolare:** Arborii nu pot genera valori dincolo de `[min, max]` istoric. Modelăm exclusiv rate de creștere (`QoQ`, `YoY`) sau reziduuri față de un trend liniar.
2. **Arbori foarte puțin adânci și frunze mari:** `max_depth = 2..4`, `num_leaves = 4..8`, `min_samples_leaf = 12..25`, `learning_rate = 0.02..0.05`, `l2_regularization = 1.0..10.0`, `colsample_bytree = 0.6..0.8`.
3. **Constrângeri de monotonie economică (`monotonic_cst`):** Exemplu obligatoriu:
   - Pentru **Construcții rezidențiale**: efectul ratei `IRCC/ROBOR` este constrâns `<= 0`, iar al autorizațiilor `LOC108` este `>= 0`.
   - Pentru **Agricultură**: efectul deficitului hidric `SPEI` extrem negativ este `>= 0` (mai multă umiditate până la pragul de exces îmbunătățește recolta).
   - Pentru **Industrie**: efectul comenzilor noi `IND102` și al `PMI New Orders` este `>= 0`.
4. **Linear-Leaf / Macro Random Forest (MRF, Goulet Coulombe 2024):** În locul predicției constante $\bar{y}_{\text{frunză}}$ în fiecare frunză, fiecare frunză conține o regresie Ridge estimată pe factorii principali:
   $$\hat{y}_{i,t+h} = \frac{1}{B}\sum_{b=1}^{B} \mathbf{x}_{t,\text{lin}}'\, \hat{\boldsymbol{\beta}}_b(\mathbf{s}_t)$$
   unde vectorul de variabile de stare $\mathbf{s}_t$ (inflație, stres financiar, PMI, deficit hidric, regim fiscal) decide modul în care se schimbă parametrii structurali $\boldsymbol{\beta}(\mathbf{s}_t)$!

### M3. Arhitectura Hibridă `FA-GBDT` (*Factor-Augmented / Econometric-Residual ML*) — **Recomandarea Centrală pentru 12–24 Luni**

Pentru a combina stabilitatea asimptotică și capacitatea de extrapolare a econometriei cu puterea neliniară a Machine Learning-ului în crize și schimbări de regim, implementăm o descompunere aditivă în **două trepte**:

$$\begin{aligned}
\text{Treapta 1 (Componenta Liniară & Trend):}\quad & \hat{y}_{i,t+h}^{\text{lin}} = \text{MF-BVAR / DFM / RidgeCV}\!\left(\mathbf{f}_t, \mathbf{y}_{t-l}, S^{\text{down}}_{i,t}, S^{\text{up}}_{i,t}\right) \\
\text{Reziduul structural (out-of-fold):}\quad & r_{i,t+h} = y_{i,t+h} - \hat{y}_{i,t+h}^{\text{lin, oof}} \\
\text{Treapta 2 (Corecția Neliniară ML):}\quad & \hat{r}_{i,t+h}^{\text{NL}} = \text{GBDT}_{\text{reg}}\!\left(\mathbf{s}_t^{\text{stres}}, \mathbf{z}_t^{\text{meteo/fiscal}}, \mathbf{x}_t^{\text{interacțiuni}}\right) \\
\text{Prognoza Finală Hibridă:}\quad & \hat{y}_{i,t+h}^{\text{FA-GBDT}} = \hat{y}_{i,t+h}^{\text{lin}} + \eta_h \cdot \hat{r}_{i,t+h}^{\text{NL}}, \qquad \eta_h \in [0, 1]
\end{aligned}$$

- **De ce funcționează superior pe 12–24 luni?** Parametrul de amortizare $\eta_h$ este calibrat prin *cross-validation*: în regimuri calme (când reziduurile $r_{i,t+h}$ sunt zgomot alb), $\eta_h \to 0$ și modelul se reduce automat la estimatorul econometric sigur; în perioade de șoc, praguri monetare, secetă sau schimbări fiscale, $\eta_h > 0$ și componenta GBDT corectează neliniaritățile ratate de ecuațiile liniare.
- **Atenție anti-leakage:** Reziduurile $r_{i,t+h}$ folosite la antrenarea Treptei 2 **TREBUIE** generate strict *out-of-fold* (pe fereastră anterioară, *expanding OOF*), niciodată *in-sample*!

### M4. Deep Learning Multi-Orizont pe Panel Global (`N-HiTS` și `TFT`)

Rețelele neurale profunde aplicate naiv pe o singură serie trimestrială românească ($T \approx 90$) **vor eșua sistematic** din cauza raportului catastofal dintre numărul de parametri și numărul de observații. Soluția consacrată este **Global Cross-Learning**:
- **Construirea panelului:** Combinăm cele 64 de ramuri `namq_10_a64` pentru **România + Polonia + Cehia + Ungaria (CEE-4)** ($\approx 4 \times 64 \times 90 \approx 23.000$ observații trimestriale!) sau panelul lunar `sts_*` european.
- **N-HiTS (Challu et al., 2023):** Descompune semnalul prin blocuri *MaxPool* multi-rată (bloc 1 captează ciclul lung 12–24L, bloc 2 ciclul anual 4–12L, bloc 3 oscilațiile trimestriale) și le combină rezidual.
- **Temporal Fusion Transformer (`TFT`, Lim et al., 2021):** Ideal pentru scenarii 12–24 luni deoarece separă:
  - *Static covariates:* ID sector, pondere export, intensitate energetică, țară;
  - *Observed past inputs:* VAB, IPI, PMI, comenzi, salarii;
  - *Known future inputs:* luna/trimestrul, zile lucrătoare ortodoxe, calendarul plăților PNRR/CFM, traiectoriile exogene BCE/BNR (dobândă, PIB Zona Euro).
  - Produce nativ **cuantile predictive** ($q_{10}, q_{50}, q_{90}$) prin *Pinball Loss*.

### M5. Time-Series Foundation Models (`Chronos`, `TimesFM`, `Moirai`)

Modelele fundaționale pre-antrenate pe corpuri masive de serii de timp oferă un avantaj de *cold-start* pe indicatori lunari noi sau pe serii scurte rezultate din reclasificarea **CAEN Rev. 3**.
- **Poziționare recomandată:** **Prior neparametric / model Challenger** (pondere maximă recomandată în ansamblu: `5–10%`), util în special pentru `IND104`, `COM102B` și `TRN137` ca verificare de sanitate (*sanity check*) fără ipoteze structurale.
- **Limitări majore pe România:** Ignoră relațiile cauzale multivariabile (nu știe de OUG 156/2024, Schengen, PNRR sau seceta din Bărăgan) și necesită wrapper de fine-tuning / covariate injection (ex. *Chronos-Cov* / *TimesFM-XReg*) pentru a fi competitiv pe VAB.

---

## 4. Matricea Comparativă a Celor 10 Familii de Modele

| ID | Model | `1–3L` (Nowcast) | `4–12L` (Ciclic) | `13–24L` (Tranziție) | Date Mixte | Scenarii Condiționate | Interpretabilitate | Risc Overfitting (`Small-T`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **E1** | `SARIMAX / ARDL-ECM` | Medie | Bună | **Foarte Bună** | Slabă | **Da (Excelent)** | **Maximă** | Mic |
| **E2** | `Bridge / U-MIDAS` | **Excelentă** | Bună | Slabă | **Da (Nativ)** | Limitat | Ridicată | Mic–Mediu |
| **E3** | `MF-BVAR-SV (GLP+LP)` | Bună | **Excelentă** | **Excelentă** | **Da (Nativ)** | **Da (Waggoner-Zha)** | Ridicată | Mic (prior bayesian) |
| **E4** | `MF-DFM / RA-DFM` | **Excelentă** | Bună | Medie | **Da (Nativ)** | Da (via șoc factor) | Ridicată (*news*) | Mic |
| **E5** | `IO-Network VAR` | Medie | **Foarte Bună** | **Excelentă** | Indirect | **Da (Spillover)** | **Maximă** | Mic (matrice A fixă) |
| **M1** | `sg-LASSO-MIDAS` | **Excelentă** | **Excelentă** | Medie–Bună | **Da (Nativ)** | Da | Ridicată (sparsitate) | Mic–Mediu |
| **M2** | `GBDT / MRF` | Bună | **Foarte Bună** | Medie | Da (feature) | Parțial | Medie (SHAP) | **Ridicat (necesită reg.)** |
| **M3** | **`FA-GBDT` (Hibrid)** | **Foarte Bună** | **Excelentă** | **Foarte Bună** | **Da (2 trepte)** | **Da (prin Treapta 1)** | Ridicată (Econ+SHAP) | Mic–Mediu |
| **M4** | `N-HiTS / TFT` *(Panel CEE)* | Medie | Bună | **Foarte Bună** | Indirect | Da (`TFT` known future) | Medie (atenție) | Mediu (fără panel: Critic!) |
| **M5** | `Foundation (Chronos/TimesFM)` | Bună | Medie | Medie | Slabă | Slabă (*zero-shot*) | Scăzută | Foarte mic (*zero-shot*) |

> **Regula de aur de proiectare:** Nicio prognoză oficială nu se bazează pe un singur model „câștigător universal”. Ansamblul final al fiecărui sector trebuie să combine **minimum 1 model econometric de echilibru/sistem (`E3`/`E4`/`E5`)**, **1 model penalizat de frecvență mixtă (`M1`)** și **1 model neliniar hibrid (`M3`)**, respectând ponderile validate *out-of-sample* pe fiecare orizont $h$.
