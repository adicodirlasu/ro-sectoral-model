# Prognoza Sectorială pe Termen Scurt (12–24 Luni) în Economia României: Arhitectură Hibridă Econometrică și Machine Learning cu Reconciliere Contabilă MinT-Shrink

## Rezumat (Abstract)

Această lucrare propune, formalizează matematic și evaluează empiric un cadru integrat multi-model pentru prognoza pe termen scurt (**12–24 de luni / 4–8 trimestre**) a Valorii Adăugate Brute (**VAB**) reale pe cele șase mari sectoare ale economiei României: **Industrie (`B–E`)**, **Servicii (`G–U`)**, **IT&C (`J62–J63`)**, **Logistică (`H`)**, **Construcții (`F`)** și **Agricultură (`A`)**. Metodologia combină cinci familii de modele complementare — un benchmark autoregresiv regularizat **`AR(4)`**, un model **`Minnesota BVAR(2)`**, un model factorial dinamic **`DFM` (`PCA/SVD + BVAR(1)`)**, o regresie directă cu frecvență mixtă **`Elastic-Net MIDAS`** și o arhitectură hibridă în două trepte **`Factor-Augmented GBDT (FA-GBDT)`** — îmbogățite cu operatori de propagare în rețea **Input–Output Leontief** (`naio_10_cp1700`), ajustate pentru *ragged-edge* prin aliniere `Beta-MIDAS` și punte contemporană de nowcast, combinate printr-un ansamblu **`Inverse-MSE Shrinkage`** dependent de orizont și reconciliate contabil prin **`MinT-Shrink` (Ledoit–Wolf)** în spațiul aditiv al contribuțiilor Laspeyres ponderate cu `CP_{t-4}`. Incertitudinea predictivă este cuantificată neparametric prin **`Split Conformal Prediction` (90%)**.

Setul de date reale acoperă `2008Q1–2026Q3` (`T = 75` trimestre) și `50` predictori lunari/trimestriali până în `2026Q4` (`48/50` observați în fereastra de *nowcast*), integrând surse oficiale Eurostat (`namq_10_a10`, `nama_10_a64`), matrice INS TEMPO reparate (`+24.859` celule sub-unitare recuperate), indicatori BNR, sondaje DG ECFIN, `Ifo`, `BCR Romania Manufacturing PMI`, prognoze satelitare agro-climatice `JRC MARS` (`535` rânduri validate), `SPEI-3/6`, anomalii hidro `ENTSO-E` și `EXV3.DE` (`R² = 0,9962` față de `SX8P`). Validarea înlănțuirii **CLV20 annual-overlap** față de Eurostat `namq_10_a10` indică o precizie medie **`MAE ≤ 0,00051 pp`** (maxim `0,00239 pp`). În backtest-ul *pseudo-real-time expanding* (`39` origini, `2016Q4–2026Q2`), ansamblul `ENS` depășește `AR(4)` pe `VAB_TOTAL` ex-COVID la toate orizonturile: **`Theil-U = 0,838` (`h = 1Q`)**, **`0,770` (`h = 4Q`)** și **`0,653` (`h = 8Q`, `DM_p_HLN = 0,0859`)**, iar la `h = 1Q` în Agricultură câștigul este statistic semnificativ (**`DM_p_HLN = 0,0428`** ex-COVID; **`0,0127`** full OOS). Reconcilierea `MinT-Shrink` asigură coerență contabilă la precizie de mașină (`≤ 8,88e-16 pp` în memorie). Scenariul central reconciliat estimează pentru **`VAB_TOTAL`** o evoluție reală de **`−0,44%` în 2026** (`3Q realizat + Q4 nowcast: −0,46%`), urmată de o redresare la **`+1,75%` în 2027** și **`+2,07%` în 2028 (9 luni)**, susținută de Servicii, IT&C și Construcții.

**Cuvinte-cheie:** prognoză sectorială, nowcasting, frecvență mixtă (MIDAS), Bayesian VAR, modele factoriale dinamice, machine learning macroeconomic, rețele Leontief, reconciliere ierarhică MinT-Shrink, Split Conformal Prediction, România.

**Clasificare JEL:** `C32`, `C53`, `C55`, `E37`, `O52`.

---

## 1. Introducere și Contextul Structural al României

Prognozarea pe termen scurt (**12–24 de luni**) a Valorii Adăugate Brute (**VAB**) dezagregate pe ramuri de activitate reprezintă una dintre cele mai dificile probleme din econometria aplicată. Spre deosebire de prognoza agregată a PIB-ului, unde șocurile idiosincratice sectoriale tind să se compenseze parțial, dinamica la nivel de ramură este dominată de volatilitate ridicată, asincronii de publicare (*ragged-edge*), revizuiri statistice substanțiale, rupturi de regim fiscal-regulator și legături asimetrice de tip furnizor–client (*Input–Output*).

În plus, literatura modernă arată că fereastra de prognoză `[0, 24]` luni **nu este omogenă informațional**, ci se împarte în trei regimuri distincte care favorizează clase diferite de modele:

| Sub-orizont | Fereastră | Sursa dominantă a semnalului | Natura dominantă a erorii | Familii avantajate |
| :--- | :--- | :--- | :--- | :--- |
| **Regimul 1: Nowcast & Near-Term** | `h = 0..3L` (`Q0–Q1`) | Rezolvarea *ragged-edge*, indicatori lunari *hard* (`IPI`, `CNS`, `COM`), sondaje instantanee (`PMI`, `ESI`) | Zgomot de eșantionare, ajustare sezonieră, revizuiri INS | `DFM`, `U-MIDAS`, `ENet-MIDAS`, `Bridge` |
| **Regimul 2: Ciclic Short-Term** | `h = 4..12L` (`Q2–Q4`) | Comenzi noi, autorizații de construire, cerere externă Germania/Zona Euro (`Ifo`, `IPI DE`), șocuri climatice și de cost | Schimbări neliniare de regim, defazaje variabile în timp | `Minnesota BVAR`, `DFM`, `ENet-MIDAS`, `FA-GBDT` |
| **Regimul 3: Tranziție Scurt–Mediu** | `h = 13..24L` (`Q5–Q8`) | Revenire la medie (*mean reversion*), relații structurale, propagare Input–Output (Leontief), trenduri mature | Acumularea erorii recursive, incapacitatea arborilor de a extrapola | `BVAR`, `DFM`, `IO-Network VAR`, `MinT` |

### 1.1. Cele șapte particularități și rupturi structurale ale României (2020–2027)

Un model macroeconomic standard calibrat pe economii dezvoltate (SUA sau Zona Euro agregată) nu poate fi transferat direct pe datele României fără adaptare explicită la șapte caracteristici structurale:

1. **Revizuiri ample ale conturilor naționale trimestriale INS:** Ciclul de publicare trece prin etapele *Semnal* (`T+45` zile, doar PIB agregat), *Provizoriu 1* (`T+65` zile), *Provizoriu 2* (`T+95` zile), *Semidefinitiv* și *Definitiv*, cu revizuiri care depășesc frecvent `0,5–1,2 pp` și impun o arhitectură de evaluare *pseudo-real-time* (fără utilizarea informației viitoare).
2. **Tranziția de nomenclator `CAEN Rev. 2 ↔ CAEN Rev. 3` (`NACE Rev. 2.1`):** Începând cu `1 ianuarie 2025` (Ordinul INS nr. 377/2024), statisticile oficiale migrează la `CAEN Rev. 3`, unde vechea secțiune `J` (*Informații și comunicații*) se scindează în noua secțiune `J` (media/editare) și noua secțiune `K` (telecomunicații și **IT pur**), decalând toate literele ulterioare (`L` financiar, `M` imobiliar, `N` B2B). Fără un strat explicit de *splicing* și backcasting, seriile IT și Servicii suferă o ruptură artificială severă.
3. **Șocul fiscal-bugetar și eliminarea facilităților sectoriale (2023–2026):** Sub procedura europeană de deficit excesiv (**EDP**), restrângerea scutirilor salariale din noiembrie 2023 și eliminarea completă la `1 ianuarie 2025` (**OUG nr. 156/2024**) pentru **IT, Construcții, Agricultură și Industria Alimentară**, alături de ajustările cotelor TVA (inclusiv `OUG nr. 52/2026`, `MO I nr. 1019/11.12.2026`), modifică discret elasticitățile istorice dintre cifra de afaceri, costul muncii și VAB.
4. **Intrarea terestră în Spațiul Schengen (`1 ianuarie 2025`) și infrastructura rutieră:** Eliminarea controalelor la frontierele cu Ungaria și Bulgaria, suprapusă peste livrările etapizate ale autostrăzilor (`A7`, `A0`, `A1`, `~130 km`) și digitalizarea fiscală (`RO e-Transport`, `RO e-Factura`), generează un *shift* structural de productivitate și transparență în **Logistică (`CAEN H`)**.
5. **Ciclul investițional PNRR și tranziția spre CFM 2021–2027:** Termenul limită PNRR din **august 2026** introduce o dinamică puternic neliniară în **Construcții (`CAEN F`)**, cu vârf investițional în 2025–2026 urmat de risc de încetinire (*cliff-effect*) în `2026Q4–2027` dacă absorbția fondurilor de coeziune nu compensează ritmul plăților.
6. **Expunerea asimetrică la ciclul industrial german și șocurile energetice:** Industria prelucrătoare (`CAEN C`) este strâns cuplată la lanțurile de valoare auto și electrice din Germania și Zona Euro, în timp ce sectoarele energo-intensive (`B, D, E` și ramuri din `C`) reacționează neliniar la prețurile energiei și anomaliile hidrologice.
7. **Volatilitatea agro-climatică extremă a Agriculturii (`CAEN A`):** Deși ponderea nominală a agriculturii în VAB total este redusă (`~3–4,5%`), concentrarea contabilă a recoltei vegetale în trimestrul III face ca șocurile de secetă (`SPEI`) să explice frecvent o treime până la jumătate din surprizele trimestriale ale PIB-ului României.

### 1.2. Contribuțiile lucrării

Lucrarea aduce patru contribuții concrete, complet reproductibile în Python:
- **Reconstrucție și validare riguroasă a bazei de date reale (`2008Q1–2026Q3`):** Repararea a `10` matrice INS TEMPO (`+24.859` celule sub-unitare `.49` recuperate), dezagregarea temporală **Denton–Cholette + RAS** ancorată anual pe `nama_10_a64` pentru ramurile indisponibile trimestrial (`H`, `J62_J63`, precum și split-ul `B–E → C + BDE` care elimină reziduurile negative de tip `Q2 2021 = −208,4 mil. RON`), și validarea înlănțuirii `CLV20 annual-overlap` la `MAE ≤ 0,00051 pp`.
- **Arhitectură hibridă cu operatori de rețea Input–Output:** Integrarea explicită a inversei Leontief în predictorii sectoriali ai modelelor de frecvență mixtă și Machine Learning, alături de tratarea transparentă a *ragged-edge*-ului `2026Q4`.
- **Reconciliere `MinT-Shrink` în spațiul contribuțiilor aditive Laspeyres:** Demonstrarea implementării exacte `c_{i,t} = w_{i,t-4} · g_{i,t}^{YoY}` (eroare contabilă în memorie `≤ 8,88e-16 pp`), cu cuantificare *distribution-free* a incertitudinii prin `Split Conformal Prediction`.
- **Audit empiric onest pe eșantioane macro mici (`T = 40..75`):** Compararea sistematică `Ex-COVID` și `Full OOS` la `h = 1Q, 4Q, 8Q` prin teste `Diebold–Mariano (HLN)`, inclusiv diagnosticarea transparentă a degradării `FA-GBDT` la orizonturi lungi pe serii volatile și formularea unei foi de parcurs clare pentru versiunea `v2`.

---

## 2. Review of the Literature (Revizuirea Literaturii)

Literatura științifică relevantă pentru prognoza sectorială pe termen scurt s-a dezvoltat pe cinci direcții convergente între 2004 și 2026: (i) modele factoriale dinamice și *nowcasting*; (ii) regresii cu frecvență mixtă și regularizare *high-dimensional*; (iii) VAR-uri bayesiene și tratarea șocurilor extreme; (iv) Machine Learning și rețele de propagare Input–Output; și (v) dezagregare temporală, reconciliere ierarhică și predicție conformală.

### 2.1. Dynamic Factor Models (DFM) și gestionarea fluxului de date *ragged-edge*

**Giannone, Reichlin & Small (2008)** au pus bazele *nowcasting*-ului modern printr-un cadru în spațiul stărilor (componente principale + filtru Kalman) capabil să valorifice asincronia calendarelor de publicare ale indicatorilor lunari pentru prognoza trimestrială a PIB-ului. **Bańbura, Giannone, Modugno & Reichlin (2013)** au extins cadrul la estimarea *Maximum Likelihood* prin algoritmul Expectation–Maximization (**EM**), formalizând descompunerea *news* care atribuie fiecare revizuire de prognoză exact surprizei statistice dintr-un anumit comunicat. Pentru economii emergente cu revizuiri contabile frecvente, literatura instituțională (în special **Banca Națională a României**) a dezvoltat varianta *Release-Augmented DFM (`RA-DFM`)*, în care edițiile succesive (*Semnal*, *Provizoriu*, *Definitiv*) sunt tratate drept măsurători cu structuri diferite de zgomot ale aceleiași stări latente reale.

### 2.2. Regresii cu frecvență mixtă (`MIDAS`, `U-MIDAS` și `sg-LASSO-MIDAS`)

Pentru a evita pierderea de informație indusă de medierea simplă sau interpolarea arbitrară, **Ghysels, Santa-Clara & Valkanov (2004)** și **Ghysels, Sinko & Valkanov (2007)** au introdus regresia **MIDAS** (*Mixed Data Sampling*), care mapează lag-urile de frecvență înaltă prin funcții de ponderare parsimonioase (Beta sau Exponential Almon). Ulterior, **Foroni, Marcellino & Schumacher (2015)** au demonstrat că pentru rapoarte mici de frecvență (`m = 3`, lunar la trimestrial), varianta liniară nerestricționată **U-MIDAS** egalează sau depășește frecvent MIDAS-ul neliniar în stabilitate numerică și acuratețe *out-of-sample*. În dimensiune mare (*high-dimensional*), **Babii, Ghysels & Striaukas (2022)** au propus estimatorul **`sg-LASSO-MIDAS`** cu polinoame ortogonale Legendre, combinând penalizări `ℓ₁` și `ℓ₂` de grup cu garanții asimptotice valide sub procese dependente `τ`-mixing și cozi groase — proprietate extrem de relevantă pentru datele energetice și agro-climatice ale României.

### 2.3. Bayesian VAR cu frecvență mixtă, volatilitate stochastică și șocul COVID-19

În clasa modelelor multivariabile dinamice, **Schorfheide & Song (2015)** au introdus `MF-BVAR` în spațiul stărilor pentru prognoză mixtă lunar–trimestrială. **Giannone, Lenza & Primiceri (2015)** au rezolvat selecția hiperparametrilor de *shrinkage* din priorul **Minnesota**, *Sum-of-Coefficients (SOC)* și *Dummy-Initial-Observation (DIO)* tratându-i ierarhic prin maximizarea densității marginale. Pentru captarea heteroscedasticității severe din crize, **Carriero, Clark & Marcellino (2019)** au demonstrat beneficiul **volatilității stochastice (`SV`)** în BVAR-uri de dimensiune mare. După 2020, **Lenza & Primiceri (2022)** au arătat că includerea neajustată a observațiilor pandemice (`2020Q2–2020Q3`) distorsionează grav covarianța și coeficienții estimați ai VAR-urilor, propunând scalarea exogenă a varianței șocurilor în perioadele extreme — o concluzie care motivează raportarea separată a metricilor *Ex-COVID* și *Full OOS*, precum și regularizarea țintită pe setul de antrenare în prezenta lucrare.

### 2.4. Machine Learning în macroeconomie și rețele Input–Output

Lucrarea de referință **Goulet Coulombe, Leroux, Stevanovic & Surprenant (2022)** disecă sistematic avantajul algoritmilor de Machine Learning în prognoza macroeconomică pe patru canale: *neliniaritate*, *regularizare*, *funcții de pierdere alternative* și *validare încrucișată*. Concluzia cheie este că **neliniaritatea** aduce câștiguri majore cu precădere în episoadele de stres, crize și schimbări de regim, în timp ce în regimurile normale **regularizarea liniară** (factori dinamici, Ridge, Elastic-Net) rămâne greu de învins pe eșantioane macro scurte (`Small-T`). Pentru atenuarea supra-ajustării pe eșantioane scurte, **Goulet Coulombe (2024)** propune *Macro Random Forest (`MRF`)* cu frunze liniare regularizate local. În zona rețelelor neurale multi-orizont, **Lim, Arık, Loeff & Pfister (2021)** (*TFT*) și **Challu et al. (2023)** (*N-HiTS*) oferă performanțe remarcabile, dar necesită antrenare în regim **global panel** (de ex. diviziuni `NACE` multi-țară CEE) pentru a depăși constrângerea `T ≈ 75`. Din perspectivă structurală, **Acemoglu, Carvalho, Ozdaglar & Tahbaz-Salehi (2012)** demonstrează riguros că șocurile idiosincratice sectoriale **nu se mediază la zero** atunci când rețeaua inter-industrială este asimetrică, justificând încorporarea explicită a inversei Leontief, într-un spirit similar cu modelele `GVAR` ale lui **Pesaran, Schuermann & Weiner (2004)**.

### 2.5. Dezagregare temporală, reconciliere ierarhică și incertitudine conformală

Întrucât Eurostat publică `namq_10_a10` la nivel agregat (`J`, `G–I`), dar ramurile țintă **IT pur (`J62–J63`)** și **Logistică (`H`)** sunt disponibile oficial doar anual în `nama_10_a64`, literatura recomandă metoda **Denton (1971)** rafinată de **Cholette (1984)** și **Dagum & Cholette (2006)** (cu benchmarking proporțional și minimizarea variațiilor primului ordin față de indicatorul lunar de volum/cifră de afaceri), cuplată cu echilibrarea biproportională **RAS** pentru respectarea simultană a constrângerilor marginale trimestriale și anuale. Pentru asigurarea coerenței contabile între prognozele de bază, **Wickramasuriya, Athanasopoulos & Hyndman (2019)** au demonstrat că proiecția **MinT (*Minimum Trace*)** cu estimator de covarianță **Ledoit & Wolf (2004)** (**`MinT-Shrink`**) este estimatorul liniar nedeplasat optim care minimizează urma matricei de covarianță a erorilor reconciliate; **Athanasopoulos et al. (2017)** (*THieF*) extind principiul temporal, iar **Panagiotelis et al. (2023)** la reconcilierea densităților probabilistice. În final, pentru cuantificarea riguroasă a incertitudinii fără ipoteze gaussiene, **Vovk, Gammerman & Shafer (2005)**, **Lei et al. (2018)** și **Gibbs & Candès (2021)** fundamentează **`Split Conformal Prediction`**, care asigură acoperire finită distribuțional-independentă pentru intervalele de predicție.

### 2.6. Sinteză comparativă a literaturii și practica instituțională

| Familie / Referință cheie | Frecvență | Avantaj principal | Vulnerabilitate pe România (`T ≈ 75`) | Rol în soluția propusă |
| :--- | :---: | :--- | :--- | :--- |
| **DFM** — Giannone et al. (2008); Bańbura et al. (2013) | Mixtă | Extrage semnal comun; gestionează *ragged-edge* | Sensibil la schimbări de regim / șocuri unice | **Model activ** (`r = 3`, `BVAR(1)` pe factori) |
| **MIDAS / U-MIDAS** — Ghysels et al. (2007); Foroni et al. (2015) | Mixtă | Păstrează dinamica lunară fără interpolare | Risc de supra-parametrizare fără regularizare | **Aliniere `Beta-MIDAS` (`K = 5`)** |
| **sg-LASSO / ENet-MIDAS** — Babii et al. (2022) | Mixtă | Sparsitate + robust la cozi groase | Extrapolare slabă la `h ≥ 8Q` pe serii volatile | **Model activ** (`ElasticNetCV`, `ℓ₁+ℓ₂`) |
| **Minnesota BVAR / SV** — Giannone et al. (2015); Lenza & Primiceri (2022) | Unică / Mixtă | Shrinkage coerent + *mean reversion* stabil | Sensibil la *outliers* COVID dacă nu e scalat | **Model activ** (`lags = 2`, clipare train) |
| **ML Hibrid / FA-GBDT** — Goulet Coulombe et al. (2022, 2024) | Trim. | Captează praguri neliniare (secetă, energie) | Degradare la `h ≥ 4Q` pe eșantioane mici | **Model activ în 2 trepte** (`η = 0,50`) |
| **Rețele IO** — Acemoglu et al. (2012); Pesaran et al. (2004) | Trim. | Propagare cauzală furnizor–client | Matrice `A` lent variabilă în timp | **Operator Leontief** (`W_down`, `W_up`) |
| **MinT-Shrink** — Wickramasuriya et al. (2019); Ledoit & Wolf (2004) | Ierarhică | Optim MSE sub aditivitate contabilă strictă | Necesită spațiu exact aditiv (`CP_{t-4}`) | **Strat obligatoriu de reconciliere** |
| **Split Conformal** — Lei et al. (2018); Gibbs & Candès (2021) | Orizont `h` | Acoperire `1−α` fără ipoteză gaussiană | Benzi largi pe serii foarte volatile (`H`, `A`) | **Strat de incertitudine (90%)** |

La nivel instituțional, arhitectura propusă se aliniază practicii **BNR** (combinare multi-model complementară pe blocuri tematice, *nowcasting* continuu și tratarea revizuirilor), **CNSP** (abordare pe ofertă cu defalcarea agriculturii, energiei și investițiilor publice/PNRR) și **BCE / DG ECFIN** (integrarea explicită a indicatorilor *soft* și a ciclului industrial european).

---

## 3. Soluția Propusă: Arhitectura Hibridă Ierarhică

Sistemul propus este implementat integral în Python (`reference_pipeline/ro_real_data_loader.py` și `reference_pipeline/sectoral_forecaster_ro.py`) și respectă trei principii inginerești stricte: **(i) zero *look-ahead leakage*** în evaluarea istorică, **(ii) coerență contabilă SEC 2010** la fiecare pas de prognoză și **(iii) diversificare multi-model dependentă de orizont**.

```mermaid
flowchart TD
    D1["Date Oficiale: Eurostat namq/nama, INS TEMPO"] --> PREP["Dezagregare Denton-Cholette + RAS & CLV20"]
    D2["Predictori: PMI, ESI, Ifo, JRC MARS, SPEI, EXV3, Fiscal"] --> MF["Aliniere Beta-MIDAS (K=5) + Ragged-Edge 2026Q4"]
    PREP --> IO["Operator Input-Output Leontief (W_down, W_up)"]
    PREP --> MODS["Suita de 5 Modele: AR(4), BVAR(2), DFM(3), ENet-MIDAS, FA-GBDT"]
    MF --> MODS
    IO --> MODS
    MODS --> ENS["Ensemble Inv-MSE Shrinkage + Nowcast Bridge 2026Q4"]
    ENS --> MINT["Reconciliere MinT-Shrink (Ledoit-Wolf) in spatiul c = w * g"]
    MINT --> CONF["Benzi Split Conformal 90% & Agregare Anuala 2025-2028"]
```

### 3.1. Ierarhia contabilă (11 noduri, 8 frunze) și matricea de sumare `S`

Pentru a reconcilia exact cele șase sectoare solicitate cu totalul economiei, definim o ierarhie SEC 2010 cu **`n = 11` noduri totale** (`3` noduri agregate: `VAB_TOTAL`, `IND`, `SRV_TOT`, și `m = 8` noduri frunze `B1..B8` care nu se suprapun):

- **Cele 6 sectoare țintă raportate:** `Industrie = IND (B2 + B3)`, `Servicii = SRV_TOT (B5 + B6 + B7 + B8)`, `IT = B6_ITC (J62–J63)`, `Logistică = B5_LOG (H)`, `Construcții = B4_CON (F)` și `Agricultură = B1_AGR (A)`.
- **Cele 2 noduri complementare de închidere contabilă:** `B7_SRV_COM_HORECA (G+I)` și `B8_SRV_FIN_B2B_PUB (K–U)` (respectiv `L–V` în `CAEN Rev. 3`).

Matricea binară de sumare **`S ∈ ℝ^{11×8}`** din `config/ro_sectoral_schema.json` codifică exact identitățile contabile:

$$
\mathbf{S} = \begin{bmatrix}
1 & 1 & 1 & 1 & 1 & 1 & 1 & 1 \\
0 & 1 & 1 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & 1 & 1 & 1 & 1 \\
1 & 0 & 0 & 0 & 0 & 0 & 0 & 0 \\
0 & 1 & 0 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 1 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 1 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & 1 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & 0 & 1 & 0 & 0 \\
0 & 0 & 0 & 0 & 0 & 0 & 1 & 0 \\
0 & 0 & 0 & 0 & 0 & 0 & 0 & 1
\end{bmatrix}
$$

Rândurile `1–3` impun `VAB_TOTAL = ∑_{i=1}^8 B_i`, `IND = B2 + B3` și `SRV_TOT = B5 + B6 + B7 + B8`, iar rândurile `4–11` formează blocul identitate **`I_8`**.

### 3.2. Disciplina anti-leakage și tratarea asincroniei (`2026Q4`)

1. **Separare strictă *expanding-window*:** La fiecare origine de prognoză `t₀ ∈ {2016Q4, …, 2026Q2}` (`39` origini), toate etapele — standardizarea `StandardScaler`, extragerea componentelor `PCA` din `DFM`, imputarea valorilor lipsă cu **mediana pe fold-ul de antrenare**, selecția hiperparametrilor (`ElasticNetCV`, `RidgeCV`), ponderile ansamblului și covarianța `LedoitWolf` — sunt estimate **exclusiv pe date cu indice `t ≤ t₀`**.
2. **Clipare blândă exclusiv pe antrenare:** Pentru a evita exploziile parametrice induse de vârfurile `2020Q2–2021Q2` și efectele de bază (`B7` `+106,7%`), valorile țintă din `train` sunt plafonate la **`±25%`** (sectoare non-agricole) și **`±45%`** (agricultură), în timp ce valorile reale *out-of-sample* (`y_true`) utilizate la evaluarea `RMSFE`, `MASE` și `DM-HLN` rămân **complet neclipate**.
3. **Selecție curată de predictori pe sector:** Pentru a controla raportul `p / T` pe eșantioane de `40–75` trimestre, fiecare sector folosește un nucleu comun macro (`RO_ESI`, `RO_CPI_YOY`, `RO_REAL_WAGEBILL_YOY`, `DE_IFO`, `EA20_ESI`, `RO_VAT_STD_YOY_PP`) plus un bloc dedicat de `5–12` predictori specifici și spillover-uri Leontief.
4. **Punte contemporană de *nowcast* `2026Q4`:** Pentru `h = 1` (`2026Q4`), valorile lunare deja publicate din octombrie–decembrie 2026 sunt agregate `Beta-MIDAS` și introduse într-o regresie `RidgeCV` contemporană (`p_now`), combinată **`50% / 50%`** cu prognoza ansamblului `h = 1`.
5. **Protocolul de continuitate `CAEN Rev. 2 ↔ Rev. 3`:** Seria `B6_ITC` (`J62–J63`) izolează activitatea pură IT (programare, consultanță, centre de date, portaluri web), evitând contaminarea cu media/editarea (`J` nou) la trecerea în `NACE Rev. 2.1`, iar `B8` menține agregarea unitară a secțiunilor `K–U` (`L–V` în Rev. 3).

---

## 4. Date, Dezagregare Temporală și Validare Contabilă (SEC 2010)

### 4.1. Inventarul surselor reale și repararea integrității datelor

Setul consolidat de date acoperă `2008Q1–2026Q3` pentru variabilele țintă (`T = 75` trimestre) și `2005-01..2026-12` pentru cei **`50` predictori reali** (din care **`48/50` au observații disponibile în `2026Q4`**; doar `EA20_ESI`, oprit în `2025-12`, și `US_SOFT_CAPEX_YOY`, trimestrial până în `2026Q3`, lipsesc în `2026Q4`):

| Bloc tematic | Surse primare / Fișiere validate | Nr. serii & Frecvență | Puncte cheie de curățare & acoperire `2026Q4` |
| :--- | :--- | :---: | :--- |
| **Ținte VAB (`CP`, `PYP`, `CLV20`)** | Eurostat `namq_10_a10`, `nama_10_a64` + bridge `07_DERIVAT` | `11` noduri (`Q`) | `2008Q1–2026Q3` (`T = 75`), NSA, mil. RON; `0` valori `inf` |
| **Sentiment & Sondaje** | DG ECFIN (`RO_ESI/ICI/SCI/RCI/CCI/CSMCI`, `DE_ESI`, `EA20_ESI`), `DE_IFO`, `BCR RO Mfg PMI`, `DE_PMI_MFG`, `EZ_SERV_PMI` | `12` (`M`) | `RO/DE` până în `2026-11`; `EZ_SERV_PMI` până în `2026-12`; `BCR PMI` `41` luni (`2023-07..2026-11`) |
| **Industrie & Energie** | INS TEMPO reparate (`IND104P`, `IND101K/L/M`, `IND102`), `ENTSO-E` / Energy-Charts (rezervoare hidro) | `8` (`M`) | `+24.859` celule `.49` recuperate în `10` matrice INS; `2026-10` (`hydro` `2026-12`) |
| **Construcții & Infrastructură** | INS `CNS105L/M/N` (rez., nerez., ing.), `CNS107D` (costuri), `LOC108` (autorizații), `CNAIR` (`130 km`), ANCPI | `8` (`M`/`Q`) | Totaluri ANCPI recuperate (`4` luni); `RO_CNS_*` până în `2026-10` |
| **Comerț, Servicii & Piața Muncii** | INS `COM102B` (retail alimentar/nealimentar), `PSC108` (`H`, `I`, `J`, `J62`, `J63`), salarii reale și `IPC` | `10` (`M`) | `RETAIL`/`IPC`/salarii până în `2026-10`; `TURN_H/I/J` până în `2026-09` |
| **IT Global & Piețe** | ETF `EXV3.DE` (`iShares STOXX 600 Tech`), `NASDAQ-100`, `US BEA` Software CapEx | `3` (`M`/`Q`) | `EXV3.DE` validat local vs. `SX8P` (`61` zile: `r_ret = 0,9981`, **`R² = 0,9962`**, `β = 1,0143`, `TE = 1,82%/an`) |
| **Agricultură & Climat** | `ERA5` (`SPEI-3`, `SPEI-6`, severitate secetă), `JRC MARS Bulletin` (`128` PDF-uri locale re-extrase) | `4` (`M`) | `535` rânduri randament RO verificate strict (prag `≤ 1,8 pp`); acoperire până în `2026-11/12` |
| **Fiscalitate & Regim** | `OUG 52/2026` (`MO I 1019/11.12.2026`), `OUG 156/2024`, `Dir. (UE) 2026/2653`, dummies `SCHENGEN`, `COVID` | `4` (`M`/`Q`) | Acoperire completă până în `2026-12` / `2026Q4` |

### 4.2. Dezagregarea temporală Denton–Cholette + RAS și eliminarea artefactului `B3_IND_BDE`

În versiunea inițială exploratorie (`2007Q1–2026Q3`), scăderea directă `(B–E) − C` din `namq_10_a10` genera valori trimestriale **negative** pentru `B3_IND_BDE` (`2007Q1: −355,0 mil. RON` și `2021Q2: −208,4 mil. RON`), artefact de alocare sezonieră care provoca o explozie numerică (`−5034,93%` YoY), agravată de efectul de bază IT din 2007 (`+178,3%`). Soluția implementată rezolvă ambele probleme riguros: (i) fereastra de modelare începe în **`2008Q1`**, și (ii) divizarea `B–E → (C, B+D+E)` (precum și dezagregarea `H` și `J62–J63` din `07_DERIVAT`) utilizează **benchmarking proporțional Denton–Cholette** ancorat anual pe `nama_10_a64`:

$$
\min_{\mathbf{z}} \; \sum_{t=2}^{T} \left( \frac{z_t}{x_t} - \frac{z_{t-1}}{x_{t-1}} \right)^2 \quad \text{s.t.} \quad \sum_{q=1}^{4} z_{4(y-1)+q} = A_y, \quad \forall y \in \mathcal{Y}
$$

unde `x_t > 0` este indicatorul trimestrial de înaltă frecvență (`IPI_C`, `IPI_BD`, respectiv `PSC108`), iar `A_y` este totalul anual oficial din `nama_10_a64`. Sistemul liniar `KKT` rezultat:

$$
\begin{bmatrix} 2 \mathbf{X}^{-1} \mathbf{D}^\top \mathbf{D} \mathbf{X}^{-1} & \mathbf{C}^\top \\ \mathbf{C} & \mathbf{0} \end{bmatrix} \begin{bmatrix} \mathbf{z} \\ \boldsymbol{\mu} \end{bmatrix} = \begin{bmatrix} \mathbf{0} \\ \mathbf{A} \end{bmatrix}
$$

este urmat de **`150` iterații biproporționale RAS** care forțează simultan identitatea trimestrială `z_{C,t} + z_{BDE,t} ≡ (B–E)_t` și totalurile anuale armonizate `nama_10_a64`. În urma acestei corecții, `YOY_B3_IND_BDE` devine complet stabil și mărginit în **`[−35,67%, +31,34%]`** (`σ = 14,84 pp`).

### 4.3. Înlănțuirea exactă CLV20 (*annual-overlap*) și spațiul aditiv Laspeyres

Din seriile `CP` (prețuri curente) și `PYP` (prețuri medii ale anului precedent), construim volumul înlănțuit `CLV20` prin formula oficială Eurostat *annual-overlap* (normalizată la suma anuală `CP` a anului `2020`):

$$
\ell_{y,q} = \frac{\text{PYP}_{y,q}}{\frac{1}{4}\sum_{r=1}^{4}\text{CP}_{y-1,r}}, \qquad I_{y,q} = I_{y-1} \cdot \ell_{y,q}, \qquad I_y = \frac{1}{4}\sum_{q=1}^{4} I_{y,q}
$$

Validarea împotriva seriilor oficiale publicate în Eurostat `namq_10_a10` pe toate cele **`75` trimestre (`2008Q1–2026Q3`)** confirmă exactitatea reconstrucției:

| Nod ierarhie | Cod Eurostat | Trimestre | MAE (pp) | Max diff (pp) | `2026Q3` calculat (%) | `2026Q3` Eurostat (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`VAB_TOTAL`** | `TOTAL` | 75 | `0,00001` | `0,00004` | `+0,225` | `+0,225` |
| **`B1_AGR`** | `A` | 75 | `0,00051` | `0,00239` | `+12,613` | `+12,614` |
| **`IND`** | `B-E` | 75 | `0,00007` | `0,00022` | `−3,524` | `−3,524` |
| **`B4_CON`** | `F` | 75 | `0,00031` | `0,00118` | `+17,227` | `+17,227` |

Pentru reconcilierea exactă **`MinT-Shrink`**, ținta de modelare este rata reală **Laspeyres YoY%** (diferență infimă față de `CLV20`, dar **strict aditivă** în contribuții la nivelul fiecărui trimestru `t`):

$$
g_{i,t}^{\text{YoY}} = 100 \cdot \frac{\text{PYP}_{i,t} - \text{CP}_{i,t-4}}{\text{CP}_{i,t-4}}, \qquad w_{i,t-4} = \frac{\text{CP}_{i,t-4}}{\text{CP}_{\text{TOT},t-4}}, \qquad c_{i,t} = w_{i,t-4} \cdot g_{i,t}^{\text{YoY}}
$$

Astfel, pentru orice agregat `a` și mulțimea sa de copii `k ∈ 𝒞(a)`, este satisfăcută exact identitatea liniară **`c_{a,t} = ∑_{k ∈ 𝒞(a)} c_{k,t}`** (de ex. `c_{VAB,t} = ∑_{i=1}^8 c_{i,t}`).

### 4.4. Statistici descriptive ale ratelor reale YoY (`2008Q1–2026Q3`, `n = 75`)

| Sector | Cod | Min (%) | Max (%) | Medie (%) | Std `σ` (%) | Observație structurală |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| VAB Total | `VAB_TOTAL` | −9,16 | +14,03 | +2,32 | 4,32 | Agregat stabil; `2026Q3: +0,28%` (Lasp.) |
| Industrie | `IND` | −18,50 | +20,15 | +0,43 | 8,96 | Expus ciclului auto/DE și energiei |
| Ind. prelucrătoare | `B2_IND_C` | −18,22 | +23,81 | +1,71 | 10,09 | Curat după Denton–Cholette + RAS |
| Energie & Extracție | `B3_IND_BDE` | −35,67 | +31,34 | −2,44 | 14,84 | Trend secular descendent, șocuri hidro |
| Servicii Total | `SRV_TOT` | −8,15 | +21,54 | +3,36 | 6,06 | Principalul motor de creștere |
| IT&C (derivat) | `B6_ITC` | −31,22 | +55,19 | +12,72 | 17,36 | Trend secular puternic post-2008 |
| Logistică (derivat) | `B5_LOG` | −26,12 | +55,43 | +4,94 | 17,73 | Spike-uri reale `2022Q2–Q3`, `2012Q4` |
| Comerț & HoReCa | `B7_SRV_COM_HORECA` | −29,93 | +106,67 | +7,45 | 22,93 | Efect de bază lockdown `2020Q2–2021Q2` |
| Fin., B2B & Public | `B8_SRV_FIN_B2B_PUB` | −8,32 | +12,23 | +2,07 | 4,52 | Cea mai redusă volatilitate sectorială |
| Construcții | `B4_CON` | −32,60 | +52,71 | +1,99 | 15,62 | Cicluri ample `2008–10` și `PNRR` |
| Agricultură | `B1_AGR` | −29,78 | +37,85 | +0,89 | 14,88 | Dominată de variabilitatea climatică |

![Figura 1. Dinamica istorică a VAB reale (YoY %) și principalele regimuri de șoc în România](figures/fig1_historical_yoy_regimes.png)

---

## 5. Modele Econometrice, Machine Learning, Ecuații Formale și Teste Statistice

Toate modelele sunt formulate riguros în concordanță 1-la-1 cu implementarea din `reference_pipeline/sectoral_forecaster_ro.py`, utilizând orizonturi directe `h ∈ {1, 2, …, 8}` trimestre (`3–24` luni) sau proiecții iterative (`BVAR`, `DFM`).

### 5.1. Operatorul de spillover Input–Output Leontief

Din matricea coeficienților tehnici **`A ∈ ℝ^{8×8}`** calibrată pe tabelele simetrice Input–Output `naio_10_cp1700` pentru România, calculăm inversa Leontief **`L`** și matricile normalizate cu diagonală nulă (`L°`) pentru cererea în aval (`W^{down}`) și șocurile de cost în amonte (`W^{up}`):

$$
\mathbf{L} = (\mathbf{I}_8 - \mathbf{A})^{-1}, \qquad L^\circ_{ij} = L_{ij} \cdot \mathbb{I}(i \neq j)
$$

$$
W^{\text{down}}_{ij} = \frac{L^\circ_{ij}}{\sum_{k=1}^8 L^\circ_{ik}}, \qquad W^{\text{up}}_{ij} = \frac{L^\circ_{ji}}{\sum_{k=1}^8 L^\circ_{ki}}, \qquad \mathbf{s}^{\text{down}}_t = \mathbf{W}^{\text{down}} \mathbf{g}_{t-1}, \qquad \mathbf{s}^{\text{up}}_t = \mathbf{W}^{\text{up}} \mathbf{c}^{\text{cost}}_{t-1}
$$

Lag-ul de un trimestru garantează cauzalitatea strictă la momentul deciziei `t₀`. Matricea **`A`** utilizată (`[B1_AGR, B2_IND_C, B3_IND_BDE, B4_CON, B5_LOG, B6_ITC, B7_SRV_COM_HORECA, B8_SRV_FIN_B2B_PUB]`) este:

$$
\mathbf{A} = \begin{bmatrix}
0.14 & 0.06 & 0.00 & 0.00 & 0.00 & 0.00 & 0.01 & 0.00 \\
0.16 & 0.24 & 0.08 & 0.22 & 0.12 & 0.03 & 0.06 & 0.04 \\
0.05 & 0.09 & 0.20 & 0.05 & 0.09 & 0.03 & 0.04 & 0.03 \\
0.01 & 0.01 & 0.03 & 0.14 & 0.02 & 0.01 & 0.02 & 0.03 \\
0.04 & 0.06 & 0.04 & 0.05 & 0.14 & 0.02 & 0.09 & 0.03 \\
0.01 & 0.02 & 0.02 & 0.01 & 0.03 & 0.16 & 0.03 & 0.05 \\
0.05 & 0.05 & 0.03 & 0.04 & 0.05 & 0.02 & 0.07 & 0.03 \\
0.03 & 0.04 & 0.05 & 0.05 & 0.06 & 0.07 & 0.08 & 0.12
\end{bmatrix}
$$

Se observă rolul sistemic al `B2_IND_C` (`0,22` spre Construcții, `0,16` spre Agricultură, `0,12` spre Logistică) și al `B3_IND_BDE` (energie: `0,09` spre `B2` și Logistică).

### 5.2. Alinierea cu frecvență mixtă (`Beta-MIDAS`)

Fiecare indicator lunar `x^{(m)}_{t,k}` observat în lunile curente și anterioare (`k = 0, …, K`, cu `K = 5` — 6 luni) este agregat la frecvență trimestrială prin ponderi polinomiale **Beta** normalizate (`θ₁ = 1,2`, `θ₂ = 2,4`, accentuând lunile cele mai recente și tratând natural valorile lipsă din *ragged-edge* `2026Q4` prin renormalizarea măștii `ℳ`):

$$
w_k(\theta_1, \theta_2) = \frac{f_{\text{Beta}}\left(\frac{k+1}{K+2};\, \theta_1, \theta_2\right)}{\sum_{j \in \mathcal{M}} f_{\text{Beta}}\left(\frac{j+1}{K+2};\, \theta_1, \theta_2\right)}, \qquad \widetilde{x}^{\text{MIDAS}}_t = \sum_{k \in \mathcal{M}} w_k(\theta_1, \theta_2) \, x^{(m)}_{t-k}
$$

### 5.3. Modelul de referință: `AR(4)` direct regularizat

Pentru fiecare nod `i ∈ {1, …, 11}` și orizont `h ∈ {1, …, 8}`, benchmark-ul direct utilizează cele patru lag-uri autoregresive recente și penalizare `RidgeCV` (`α ∈ [10^{-0,5}, 10^{2,5}]`):

$$
y_{i,t+h} = \alpha_{i,h} + \sum_{\ell=0}^{3} \phi_{i,h,\ell} \, y_{i,t-\ell} + \varepsilon_{i,t+h}, \qquad \widehat{\boldsymbol{\phi}}_{i,h} = \arg\min_{\boldsymbol{\phi}} \left\{ \|\mathbf{y} - \mathbf{X}_{\text{AR}}\boldsymbol{\phi}\|_2^2 + \alpha^* \|\boldsymbol{\phi}\|_2^2 \right\}
$$

### 5.4. Modelul `Minnesota BVAR(2)` (estimare Ridge echivalentă pe ecuații)

Pe vectorul celor `m = 8` noduri frunze `y_t ∈ ℝ^8`, estimăm un **`VAR(p)`** cu `p = 2` lag-uri:

$$
\mathbf{y}_t = \mathbf{c} + \sum_{\ell=1}^{2} \mathbf{\Phi}_\ell \mathbf{y}_{t-\ell} + \mathbf{u}_t, \qquad \mathbf{u}_t \sim \mathcal{N}(\mathbf{0}, \mathbf{\Sigma})
$$

Priorul **Minnesota/Litterman** are media `0` (staționaritate în ratele YoY) și varianțele priorice calibrate prin `λ₁ = 0,22` (*overall tightness*), `λ₂ = 0,40` (*cross-variable shrinkage*), `λ₃ = 1,50` (*lag decay*) și scalele reziduale univariate `AR(1)` `σ_i`:

$$
\operatorname{Var}(\Phi_{\ell, ij}) = \begin{cases} \frac{\lambda_1^2}{\ell^{2\lambda_3}}, & i = j \\[6pt] \frac{\lambda_1^2 \lambda_2^2}{\ell^{2\lambda_3}} \cdot \frac{\sigma_i^2}{\sigma_j^2}, & i \neq j \end{cases}, \qquad \operatorname{Var}(c_i) = (100 \, \sigma_i)^2
$$

Estimarea posterioară pentru fiecare ecuație `i` (cu matricea diagonală de precizie priorică `V_0^{-1} = diag(σ_i² / Var(β_{0,i}))`) admite soluție analitică închisă:

$$
\widehat{\mathbf{b}}_i = \left(\mathbf{X}^\top \mathbf{X} + \mathbf{V}_{0,i}^{-1}\right)^{-1} \left(\mathbf{X}^\top \mathbf{y}_i + \mathbf{V}_{0,i}^{-1} \mathbf{b}_{0,i}\right)
$$

Prognoza iterativă pe 8 trimestre pentru nodurile frunze este agregată la cele `11` noduri folosind ponderile nominale `CP_{t₀}` curente: `ŷ_{all, t₀+h} = W_{agg}(t₀) · ŷ_{bot, t₀+h}`.

### 5.5. Modelul Factorial Dinamic (`DFM`: `PCA/SVD` + `BVAR(1)` + Punte `Ridge`)

Din panelul macroeconomic standardizat `X^{macro}_t ∈ ℝ^{20}` (sentiment RO/DE/EA, `IPI`, comenzi, retail, construcții, autorizații, salarii reale, `IPC`, `EXV3`, `EZ_SERV_PMI`, `SPEI-3`, costuri construcții), extragem `r = 3` factori comuni ortogonali prin `PCA/SVD`, modelăm tranziția lor printr-un `BVAR(1)` (`λ₁ = 0,35, λ₂ = 0,60, λ₃ = 1,0`) și mapăm factorii în fiecare serie sectorială prin ecuații punte `RidgeCV`:

$$
\mathbf{X}^{\text{macro}}_t = \mathbf{\Lambda} \mathbf{F}_t + \boldsymbol{\xi}_t, \qquad \mathbf{F}_t = \mathbf{c}_F + \mathbf{A}_F \mathbf{F}_{t-1} + \boldsymbol{\eta}_t, \qquad y_{i,t} = \gamma_{i,0} + \boldsymbol{\gamma}_i^\top \mathbf{F}_t + \rho_i y_{i,t-1} + e_{i,t}
$$

### 5.6. Regresia directă penalizată: `Structured Elastic-Net MIDAS`

Folosind feature-urile `Beta-MIDAS` ale sectorului **`X^{MIDAS}_{i,t}`** (inclusiv lag-ul `0` al seriei țintă și spillover-urile Leontief), estimăm o regresie directă multi-orizont cu penalizare combinată **`ℓ₁ + ℓ₂`** (proxy robust pentru `sg-LASSO-MIDAS` pe eșantioane `T = 40..75`):

$$
\min_{\beta_0, \boldsymbol{\beta}} \; \frac{1}{2n} \sum_{t=1}^{n} \left(y_{i,t+h} - \beta_0 - \mathbf{x}_{i,t}^{\text{MIDAS}\top} \boldsymbol{\beta}\right)^2 + \alpha \left[ \rho \|\boldsymbol{\beta}\|_1 + \frac{1-\rho}{2} \|\boldsymbol{\beta}\|_2^2 \right]
$$

unde raportul de amestec `ρ ∈ {0,2; 0,5; 0,8}` și intensitatea `α` sunt selectate exclusiv în interiorul ferestrei de antrenare prin validare încrucișată (`ElasticNetCV`, `cv = 3`).

### 5.7. Arhitectura hibridă `Factor-Augmented GBDT (FA-GBDT)`

Pentru a combina capacitatea de extrapolare liniară cu captarea neliniarităților (praguri de secetă, șocuri energetice și fiscale), `FA-GBDT` operează în **două trepte secvențiale** fără amestecare aleatoare (*no random shuffle*):
- **Treapta 1 (liniară):** `ŷ^{lin}_{i,t+h} = RidgeCV(X^{lin}_{i,t})` cu `α ∈ [10^{-1}, 10^{3,5}]`, generând reziduuri pseudo-out-of-fold pe blocuri temporale secvențiale `r^{OOF}_{i,t} = y_{i,t+h} − ŷ^{lin, OOF}_{i,t+h}`.
- **Treapta 2 (neliniară):** `GradientBoostingRegressor` puternic regularizat (`max_depth = 3`, `n_estimators = 40`, `learning_rate = 0,05`, `subsample = 0,8`, `min_samples_leaf ∈ [6, 12]`) antrenat exclusiv pe `r^{OOF}_{i,t}`:

$$
\widehat{y}^{\text{FA-GBDT}}_{i,t+h} = \widehat{y}^{\text{lin}}_{i,t+h} + \eta \cdot \widehat{f}_{\text{GBDT}}\!\left(\mathbf{x}^{\text{lin}}_{i,t}\right), \qquad \eta = 0,50
$$

### 5.8. Ansamblul dependent de orizont și *Nowcast Bridge* `2026Q4`

Pentru fiecare nod `i` și orizont `h`, cele `M = 5` prognoze sunt combinate folosind **Inverse-MSE cu contracție (*shrinkage*) către ponderea egală `1/M`** (strict pe erorile istorice deja realizate până la `t₀`):

$$
w^{\text{opt}}_{m,i,h} = \frac{\left(\text{MSE}_{m,i,h}\right)^{-\psi}}{\sum_{k=1}^{M} \left(\text{MSE}_{k,i,h}\right)^{-\psi}}, \qquad w_{m,i,h} = (1 - \gamma) \, w^{\text{opt}}_{m,i,h} + \gamma \cdot \frac{1}{M}
$$

cu **`ψ = 1,5`** și **`γ = 0,35`**. La orizontul **`h = 1` (`2026Q4`)**, prognoza ansamblului este combinată `50/50` cu o regresie punte contemporană `RidgeCV` bazată pe lunile observate în `2026Q4` (*ragged-edge*).

### 5.9. Reconcilierea ierarhică `MinT-Shrink` (Ledoit–Wolf)

Aplicăm proiecția **`MinT-Shrink`** direct în spațiul contribuțiilor aditive Laspeyres **`c_{b,h} = w_{lag4} ⊙ ŷ^{base}_h ∈ ℝ^{11}`**, folosind matricea de covarianță a erorilor istorice scalate **`R_c = E_g ⊙ w_{lag4}`** regularizată prin estimatorul Stein/Ledoit–Wolf (`Ŵ_{shrink}`):

$$
\widehat{\mathbf{W}}_{\text{shrink}} = (1 - \delta) \mathbf{S}_{\text{emp}} + \delta \, \operatorname{diag}(\mathbf{S}_{\text{emp}}) + 10^{-6}\mathbf{I}_{11}, \qquad \mathbf{P} = \mathbf{S}\left(\mathbf{S}^\top \widehat{\mathbf{W}}_{\text{shrink}}^{-1} \mathbf{S}\right)^{-1}\mathbf{S}^\top \widehat{\mathbf{W}}_{\text{shrink}}^{-1}
$$

$$
\widetilde{\mathbf{c}}_h = \mathbf{P} \, \widehat{\mathbf{c}}^{\text{base}}_h, \qquad \widetilde{g}_{i,h}^{\text{YoY}} = \frac{\widetilde{c}_{i,h}}{w_{i,\text{lag4}}}
$$

Deoarece `P` satisface `P · S = S`, orice prognoză reconciliată respectă exact constrângerile contabile **`S · b̃_h = c̃_h`**.

### 5.10. Cuantificarea incertitudinii (`Split Conformal Prediction`) și testele statistice

Pentru nivelul de încredere `1 − α = 90%`, semilățimea benzii Conformal pe orizontul `h` se calculează neparametric din erorile absolute *ex-COVID* `e_{i,h}^{(k)} = |y_{i,k} − ŷ_{i,k}^{ENS}|` (`k = 1, …, n_c`):

$$
\widehat{q}_{1-\alpha}(i,h) = \operatorname{Quantile}\!\left(\{|e_{i,h}^{(k)}|\}_{k=1}^{n_c};\; \min\!\left(1,\, \frac{\lceil (n_c + 1)(1 - \alpha) \rceil}{n_c}\right)\right), \qquad \mathcal{I}_{90\%} = \left[\widetilde{g}_{i,h} - \widehat{q}_{0,90},\; \widetilde{g}_{i,h} + \widehat{q}_{0,90}\right]
$$

Performanța *out-of-sample* este evaluată prin **`RMSFE`**, **`Theil's U = RMSFE_{ENS} / RMSFE_{AR4}`**, **`MASE`** (scalat cu eroarea medie absolută a prognozei sezoniere naive `y_t − y_{t-4}`) și testul **Diebold–Mariano (1995)** asupra diferențialului de pierdere pătratică `d_t = e_{1,t}² − e_{2,t}²` cu estimatorul HAC **Newey–West (nucleu Bartlett, lag `h − 1`)** și corecția de eșantion finit **Harvey–Leybourne–Newbold (1997)**:

$$
\widehat{V}_{\text{HAC}} = \hat{\gamma}_0 + 2 \sum_{k=1}^{h-1} \left(1 - \frac{k}{h}\right) \hat{\gamma}_k, \qquad \text{DM}_{\text{HLN}} = \sqrt{\frac{T_e + 1 - 2h + h(h-1)/T_e}{T_e}} \cdot \frac{\bar{d}}{\sqrt{\widehat{V}_{\text{HAC}} / T_e}}
$$

Sub ipoteza nulă `H₀: 𝔼[d_t] = 0`, statistica `DM_HLN` este comparată cu distribuția **`t_{T_e − 1}`**; valori **negative** indică eroare mai mică a ansamblului `ENS` față de `AR(4)`.

---

## 6. Rezultate Empirice și Discuție

### 6.1. Performanța backtest-ului *pseudo-real-time* (Ex-COVID, excl. `2020Q2–2021Q2`)

Backtest-ul *expanding-window* (`39` origini totale `2016Q4–2026Q2`) evaluează prognozele neclipate reale. Tabelul de mai jos raportează rezultatele complete **`Ex-COVID`** din `backtest_metrics_ex_covid.csv` pentru toate cele `11` noduri la orizonturile `h = 1Q (3M, n = 34)`, `h = 4Q (12M, n = 31)` și `h = 8Q (24M, n = 27)`:

| Orizont | Sector | `AR4` | `BVAR` | `DFM` | `ENet` | `FA_GBDT` | **`ENS`** | `Theil-U` | `MASE` | `DM_stat` | `DM_p` | Campion |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1Q** | `VAB_TOTAL` | 2,340 | 2,398 | 1,902 | **1,867** | 2,061 | 1,960 | **0,838** | 0,521 | −1,491 | 0,1456 | `ENetMIDAS` |
| **1Q** | `IND` | 5,471 | 6,329 | **5,201** | 9,388 | 9,493 | 6,314 | 1,154 | 0,463 | 1,006 | 0,3217 | `DFM` |
| **1Q** | `SRV_TOT` | 3,037 | 3,269 | **2,920** | 3,300 | 3,381 | 2,973 | **0,979** | 0,466 | −0,311 | 0,7575 | `DFM` |
| **1Q** | `B1_AGR` | 12,827 | 11,688 | 11,797 | **11,450** | 12,081 | 11,522 | **0,898** | 0,551 | −2,107 | **0,0428** | `ENetMIDAS` |
| **1Q** | `B2_IND_C` | **6,088** | 7,008 | 7,061 | 8,943 | 10,185 | 6,983 | 1,147 | 0,365 | 1,462 | 0,1533 | `AR4` |
| **1Q** | `B3_IND_BDE` | **7,908** | 9,033 | 8,836 | 9,720 | 9,710 | 8,565 | 1,083 | 0,359 | 1,485 | 0,1471 | `AR4` |
| **1Q** | `B4_CON` | 8,350 | 9,256 | 9,569 | 9,843 | **8,329** | 8,403 | 1,006 | 0,534 | 0,101 | 0,9203 | `FA_GBDT` |
| **1Q** | `B5_LOG` | **10,845** | 12,633 | 12,192 | 14,178 | 15,488 | 12,442 | 1,147 | 0,379 | 2,142 | 0,0397 | `AR4` |
| **1Q** | `B6_ITC` | **7,457** | 7,949 | 8,245 | 8,996 | 8,120 | 7,671 | 1,029 | 0,413 | 0,422 | 0,6758 | `AR4` |
| **1Q** | `B7_COM_HOR` | **4,186** | 5,039 | 4,981 | 6,166 | 7,059 | 4,932 | 1,178 | 0,375 | 1,506 | 0,1415 | `AR4` |
| **1Q** | `B8_FIN_PUB` | 3,852 | 3,856 | 3,889 | 3,807 | 4,020 | **3,778** | **0,981** | 0,590 | −0,777 | 0,4425 | `ENetMIDAS` |
| **4Q** | `VAB_TOTAL` | 3,234 | 2,560 | **2,439** | 3,171 | 3,805 | 2,492 | **0,770** | 0,744 | −1,352 | 0,1864 | `DFM` |
| **4Q** | `IND` | 9,669 | 8,631 | 8,355 | 8,221 | 8,892 | **7,955** | **0,823** | 0,642 | −1,763 | **0,0880** | `ENetMIDAS` |
| **4Q** | `SRV_TOT` | 4,629 | **4,077** | 4,200 | 4,368 | 12,864 | 4,601 | **0,994** | 0,721 | −0,056 | 0,9555 | `BVAR` |
| **4Q** | `B1_AGR` | **10,541** | 11,656 | 10,917 | 10,911 | 13,478 | 10,840 | 1,028 | 0,554 | 0,506 | 0,6168 | `AR4` |
| **4Q** | `B2_IND_C` | **10,230** | 11,071 | 12,535 | 10,466 | 13,050 | 10,691 | 1,045 | 0,604 | 0,336 | 0,7394 | `AR4` |
| **4Q** | `B3_IND_BDE` | 16,588 | 17,823 | 19,214 | **15,341** | 18,332 | 16,493 | **0,994** | 0,786 | −0,095 | 0,9252 | `ENetMIDAS` |
| **4Q** | `B4_CON` | 13,386 | **12,933** | 15,297 | 15,418 | 16,559 | 13,640 | 1,019 | 0,900 | 0,217 | 0,8299 | `BVAR` |
| **4Q** | `B5_LOG` | 18,109 | **16,645** | 19,823 | 20,291 | 29,342 | 19,384 | 1,070 | 0,612 | 1,488 | 0,1471 | `BVAR` |
| **4Q** | `B6_ITC` | 11,509 | **10,518** | 11,016 | 12,379 | 13,216 | 10,750 | **0,934** | 0,750 | −0,579 | 0,5667 | `BVAR` |
| **4Q** | `B7_COM_HOR` | 8,736 | 8,027 | 9,994 | **7,701** | 15,427 | 8,707 | **0,997** | 0,676 | −0,054 | 0,9577 | `ENetMIDAS` |
| **4Q** | `B8_FIN_PUB` | 4,692 | **4,473** | 4,564 | 5,274 | 5,566 | 4,591 | **0,978** | 0,760 | −0,360 | 0,7210 | `BVAR` |
| **8Q** | `VAB_TOTAL` | 2,674 | 2,402 | 1,960 | 2,432 | 2,552 | **1,747** | **0,653** | 0,570 | −1,785 | **0,0859** | `DFM` |
| **8Q** | `IND` | 10,742 | 8,407 | **7,203** | 10,350 | 12,758 | 8,882 | **0,827** | 0,605 | −0,916 | 0,3683 | `DFM` |
| **8Q** | `SRV_TOT` | 4,876 | 4,608 | **4,398** | 8,886 | 12,278 | 5,291 | 1,085 | 0,889 | 0,475 | 0,6384 | `DFM` |
| **8Q** | `B1_AGR` | 11,513 | 11,000 | **10,571** | 12,614 | 13,657 | 11,315 | **0,983** | 0,569 | −0,279 | 0,7822 | `DFM` |
| **8Q** | `B2_IND_C` | 13,572 | **9,638** | 9,641 | 12,895 | 15,827 | 11,367 | **0,838** | 0,564 | −0,978 | 0,3373 | `BVAR` |
| **8Q** | `B3_IND_BDE` | 18,287 | 16,179 | 18,149 | 13,760 | **12,664** | 14,344 | **0,784** | 0,627 | −0,988 | 0,3324 | `FA_GBDT` |
| **8Q** | `B4_CON` | 15,529 | **13,901** | 17,328 | 21,363 | 27,444 | 17,084 | 1,100 | 1,123 | 0,406 | 0,6882 | `BVAR` |
| **8Q** | `B5_LOG` | **17,845** | 18,935 | 19,207 | 25,774 | 25,391 | 20,182 | 1,131 | 0,573 | 1,607 | 0,1202 | `AR4` |
| **8Q** | `B6_ITC` | 11,973 | 11,132 | **10,510** | 12,809 | 15,680 | 11,522 | **0,962** | 0,845 | −0,664 | 0,5127 | `DFM` |
| **8Q** | `B7_COM_HOR` | 9,718 | **7,301** | 7,446 | 9,618 | 19,816 | 8,559 | **0,881** | 0,681 | −0,652 | 0,5199 | `BVAR` |
| **8Q** | `B8_FIN_PUB` | 4,994 | 4,686 | 4,593 | **4,558** | 4,877 | 4,664 | **0,934** | 0,773 | −2,358 | **0,0262** | `ENetMIDAS` |

*Notă:* Valorile `DM_stat < 0` semnalează reducerea erorii pătratice a `ENS` față de `AR(4)`. Toate valorile `MASE` ale agregatelor și celor 6 sectoare (cu o singură excepție: `B4_CON` la `h=8Q`, `1,123`) sunt strict **`< 1,00`**, confirmând câștig clar față de prognoza naivă sezonieră.

![Figura 2. Performanța backtest-ului pseudo-real-time (ex-COVID, excl. 2020Q2–2021Q2)](figures/fig2_backtest_theil_u_heatmap.png)

### 6.2. Sinteza *Full OOS* (`2017Q1–2026Q3`, incluzând șocul COVID-19)

Includerea perioadei pandemice (`n = 39` la `h = 1Q`, `n = 36` la `h = 4Q`, `n = 32` la `h = 8Q`, sursă: `backtest_metrics_full_oos.csv`) confirmă robustețea concluziilor structurale:

| Orizont | `VAB_TOTAL` (`ENS` / `Theil-U`) | `IND` (`ENS` / `Theil-U`) | `SRV_TOT` (`ENS` / `Theil-U`) | `B6_ITC` (`ENS` / `Theil-U`) | `B5_LOG` (`ENS` / `Theil-U`) | `B4_CON` (`ENS` / `Theil-U`) | `B1_AGR` (`ENS` / `Theil-U`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1Q** (`n=39`) | 3,406 (**0,969**) | 6,601 (1,121) | 4,061 (1,024) | 7,412 (1,033) | 13,082 (1,150) | 8,258 (1,014) | 11,227 (**0,884**, `p=0,0127`) |
| **4Q** (`n=36`) | 4,353 (1,030) | 8,431 (**0,867**) | 5,452 (1,028) | 9,993 (**0,935**) | 19,639 (1,063) | 12,795 (1,025) | 11,806 (1,001) |
| **8Q** (`n=32`) | 3,434 (**0,864**, `p=0,0634`) | 9,243 (**0,882**) | 5,614 (1,033) | 11,183 (**0,971**) | 19,781 (1,077) | 15,750 (1,091) | 12,466 (1,009) |

### 6.3. Interpretarea diversității modelelor și diagnosticul `FA-GBDT`

Rezultatele din **Figura 3** validează empiric ipoteza centrală a lui Goulet Coulombe et al. (2022) privind complementaritatea modelelor:
1. **`DFM` și `BVAR` domină clar orizonturile de `12–24` luni (`h = 4Q–8Q`):** Dintre cele `22` celule `(sector × {4Q, 8Q})`, **`BVAR` (`8`) și `DFM` (`6`) câștigă `14` din `22` de cazuri (`63,6%`)**, beneficiind de regularizarea globală și revenirea stabilă la medie.
2. **`ENet-MIDAS` excelează la semnale de frecvență înaltă și șocuri climatice:** Este campion pe `VAB_TOTAL` (`h=1Q: 1,867`), `B1_AGR` (`h=1Q: 11,450`, `DM_p = 0,0428`), `IND` (`h=4Q: 8,221`) și `B8_SRV_FIN_B2B_PUB` (`h=1Q` și `h=8Q: DM_p = 0,0262`).
3. **Vulnerabilitatea `FA-GBDT` pe eșantioane mici (`T = 40..75`):** Deși arborii regularizați câștigă punctual pe `B4_CON` (`h=1Q: 8,329`) și `B3_IND_BDE` (`h=8Q: 12,664`), la `h = 4Q` înregistrează degradări severe față de `AR(4)` pe **`SRV_TOT` (`12,864` vs. `4,629`, `−178%`)**, **`B7_SRV_COM_HORECA` (`15,427` vs. `8,736`, `−77%`)** și **`B5_LOG` (`29,342` vs. `18,109`, `−62%`)**. Acest fenomen explică de ce, în sectoarele volatile, ansamblul cu *shrinkage* `γ = 0,35` nu depășește întotdeauna cel mai bun model individual — oferind o recomandare directă pentru `v2`.
4. **Cazul `B5_LOG` (`H`):** Este singurul sector în care `AR(4)` bate `ENS` la `h = 1Q` (`10,845` vs. `12,442`, `DM_p = 0,0397`) și `h = 8Q`, semnalând necesitatea predictorilor fizici de transport (trafic Port Constanța, tone-km rutier/feroviar Eurostat, tarife diesel).

![Figura 3. Diversitatea modelelor campion și diagnosticul de stabilitate pe eșantioane mici (T = 40..75)](figures/fig3_champion_model_matrix.png)

### 6.4. Prognoza reconciliată `MinT-Shrink` (`2026Q4–2028Q3`)

Verificarea numerică a identităților contabile în spațiul contribuțiilor `c_{i,t}` confirmă precizia de mașină în memorie: **`|c_{VAB} − ∑c_{B1..B8}| = 4,441e-16 pp`**, **`|c_{SRV} − ∑c_{B5..B8}| = 8,882e-16 pp`** și **`|c_{IND} − (c_{B2}+c_{B3})| = 2,220e-16 pp`** (în CSV-ul rotunjit la 4 zecimale: `≤ 0,0004 pp`). Tabelul de mai jos prezintă traiectoria trimestrială completă (rate reale **`YoY %` reconciliate**):

| Trimestru | Tip | `VAB_TOT` | `IND` | `B2_IND_C` | `B3_BDE` | `SRV_TOT` | `B6_ITC` | `B5_LOG` | `B7_COM` | `B8_FIN` | `B4_CON` | `B1_AGR` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`2026Q4`** | Nowcast | **−0,46** | −5,22 | −7,64 | +4,34 | +0,34 | −0,61 | +3,82 | −1,60 | +0,51 | +1,78 | −1,44 |
| **`2027Q1`** | Prog. | **+1,15** | −2,00 | −0,34 | −8,39 | +1,13 | +4,37 | +2,01 | +0,53 | +0,63 | +10,43 | +0,19 |
| **`2027Q2`** | Prog. | **+1,66** | −0,34 | +1,65 | −7,86 | +1,80 | +7,60 | −0,54 | +3,13 | +1,03 | +6,14 | −6,20 |
| **`2027Q3`** | Prog. | **+1,89** | −0,34 | +1,50 | −7,14 | +2,72 | +9,38 | +0,40 | +4,32 | +1,62 | +3,44 | −1,66 |
| **`2027Q4`** | Prog. | **+2,10** | −1,12 | +1,26 | −10,55 | +3,24 | +11,00 | +0,55 | +5,72 | +1,82 | +2,07 | −4,25 |
| **`2028Q1`** | Prog. | **+2,12** | −1,26 | +0,55 | −8,24 | +3,20 | +9,43 | +0,27 | +5,61 | +1,90 | +0,92 | −6,47 |
| **`2028Q2`** | Prog. | **+2,04** | −2,68 | −1,05 | −8,80 | +3,32 | +10,83 | +3,39 | +4,47 | +1,96 | +2,69 | −4,76 |
| **`2028Q3`** | Prog. | **+2,06** | −1,55 | −0,26 | −6,33 | +3,32 | +7,97 | +5,99 | +3,73 | +2,07 | +2,97 | −0,27 |

![Figura 4. Fan Chart — Prognoza reconciliată MinT-Shrink pentru VAB Total România (2026Q4–2028Q3)](figures/fig4_reconciled_fan_chart_vab.png)

![Figura 5. Traiectorii sectoriale reconciliate MinT-Shrink și benzi Split Conformal 90% (2022Q1–2028Q3)](figures/fig5_sectoral_trajectories_6.png)

### 6.5. Agregare anuală implicită (`2025–2028`), contribuții `pp` și benzi Conformal 90%

| Sector | **2025** *(Realizat)* | **2026** *(3Q+Q4N)* | **2027** *(Prognoză)* | **2028** *(9L Prog.)* |
| :--- | :---: | :---: | :---: | :---: |
| **`VAB_TOTAL`** | **+0,79%** (`+0,79 pp`) | **−0,44%** (`−0,44 pp`) | **+1,75%** (`+1,75 pp`) | **+2,07%** (`+2,07 pp`) |
| `IND` (`B–E`) | −0,10% (`−0,02 pp`) | −3,85% (`−0,71 pp`) | −0,87% (`−0,16 pp`) | −1,85% (`−0,34 pp`) |
| ↳ `B2_IND_C` (Prelucrătoare) | −0,40% (`−0,06 pp`) | −4,17% (`−0,61 pp`) | +1,13% (`+0,16 pp`) | −0,31% (`−0,04 pp`) |
| ↳ `B3_IND_BDE` (Energie/Extracție) | +1,06% (`+0,04 pp`) | −2,44% (`−0,10 pp`) | −8,50% (`−0,34 pp`) | −7,64% (`−0,31 pp`) |
| `SRV_TOT` (`G–U`) | −0,20% (`−0,13 pp`) | −1,40% (`−0,93 pp`) | +2,28% (`+1,50 pp`) | +3,29% (`+2,23 pp`) |
| ↳ `B6_ITC` (`J62–J63`, derivat) | +5,16% (`+0,28 pp`) | −2,93% (`−0,17 pp`) | +8,20% (`+0,47 pp`) | +9,32% (`+0,55 pp`) |
| ↳ `B5_LOG` (`H`, derivat) | +0,69% (`+0,05 pp`) | −1,13% (`−0,08 pp`) | +0,57% (`+0,04 pp`) | +3,28% (`+0,25 pp`) |
| ↳ `B7_SRV_COM_HORECA` | −0,91% (`−0,13 pp`) | −2,88% (`−0,40 pp`) | +3,56% (`+0,48 pp`) | +4,58% (`+0,61 pp`) |
| ↳ `B8_SRV_FIN_B2B_PUB` | −0,85% (`−0,34 pp`) | −0,71% (`−0,28 pp`) | +1,31% (`+0,52 pp`) | +1,99% (`+0,81 pp`) |
| `B4_CON` (`F`) | +6,87% (`+0,75 pp`) | +8,05% (`+0,95 pp`) | +4,12% (`+0,52 pp`) | +2,49% (`+0,25 pp`) |
| `B1_AGR` (`A`) | +6,88% (`+0,20 pp`) | +8,53% (`+0,26 pp`) | −2,48% (`−0,08 pp`) | −1,71% (`−0,06 pp`) |

*Notă contabilă:* Reziduul anual dintre `VAB_TOTAL` și suma celor 8 contribuții sub-sectoriale (`0,0004 pp` în 2025, `0,0159 pp` în 2026, `0,0122 pp` în 2027, `0,0161 pp` în 2028) reflectă exclusiv efectul normal al agregării anuale Laspeyres (`PYP` / pondere nominală medie anuală).

![Figura 6. Descompunerea creșterii reale anuale VAB Total pe contribuții sectoriale (2025–2028)](figures/fig6_annual_contributions_waterfall.png)

**Benzi de incertitudine `Split Conformal 90%` (`± pp YoY`, ex-COVID):**

| Orizont | `VAB_TOTAL` | `SRV_TOT` | `B8_FIN_PUB` | `IND` | `B2_IND_C` | `B3_BDE` | `B4_CON` | `B6_ITC` | `B1_AGR` | `B5_LOG` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`h = 1Q` (`3M`)** | **±3,78** | ±5,36 | ±6,72 | ±11,92 | ±16,96 | ±15,91 | ±13,71 | ±16,79 | ±24,93 | ±29,07 |
| **`h = 4Q` (`12M`)** | **±4,65** | ±7,44 | ±8,47 | ±13,04 | ±19,48 | ±30,83 | ±24,68 | ±17,13 | ±19,05 | ±40,08 |
| **`h = 8Q` (`24M`)** | **±2,96** | ±9,13 | ±7,91 | ±18,21 | ±21,02 | ±26,04 | ±30,71 | ±18,31 | ±24,21 | ±52,18 |

Benzile înguste ale agregatului `VAB_TOTAL` (`±2,96..4,65 pp`) contrastează puternic cu incertitudinea sectorială din `B5_LOG` (`±29..52 pp`), `B4_CON` (`±14..31 pp`) și `B1_AGR` (`±19..25 pp`), reflectând **dispersia reală a seriilor românești** și avantajul diversificării contabile la nivel agregat.

---

## 7. Limitări și Direcții de Îmbunătățire (Versiunea v2)

1. **Ponderare adaptivă a ansamblului (`Softmax` / *trimming* `FA-GBDT`):** Rezultatele empirice recomandă înlocuirea mediei regularizate fixe cu o ponderare **Softmax / Inverse-RMSFE** pe fereastră rulantă și **plafonarea sau excluderea `FA-GBDT` la `h ≥ 4Q`** pe sectoarele volatile (`SRV_TOT`, `B4_CON`, `B5_LOG`, `B7_COM_HOR`), păstrând contribuția sa neliniară la `h = 1Q` (`B4_CON`) și `B3_IND_BDE`.
2. **Extinderea predictorilor fizici pentru `B5_LOG` (`H`) și scenarii exogene energetice pentru `B3_IND_BDE`:** Introducerea seriilor lunare de trafic marfă **Port Constanța**, volume rutiere/feroviare (tone-km), indici freight (`Baltic Dry` / containere) și preț diesel pentru Logistică, respectiv a capacităților energetice programate (hidro, solar, eolian, nuclear și gaze **Neptun Deep**) pentru a valida exogen traiectoria negativă din `B3_IND_BDE` (`−8,50%` în 2027, `−7,64%` în 2028).
3. **Arhitectură `Global Panel` (`CEE-4`):** Antrenarea modelelor neliniare de tip `N-HiTS` sau `TFT` pe panelul regional **România–Polonia–Cehia–Ungaria** (`NACE Rev. 2.1`) pentru a depăși constrângerea `T = 75`.
4. **Actualizare de producție `Q1 2027` și vintage-uri *real-time*:** Re-estimarea modelului după publicarea oficială `2026Q4` de către INS/Eurostat (`namq_10_a10`), actualizarea `EA20_ESI` (oprit în `2025-12`) și arhivarea automată a *data vintages* `Semnal/P1/P2` pentru evaluarea adevărată *real-time* în `RA-DFM`.
5. **Reconciliere probabilistică completă (`Panagiotelis et al., 2023`):** Extinderea reconcilierii `MinT-Shrink` de la prognoza punctuală la întregul eșantion de traiectorii simulate (benzi Conformal simultan coerente contabil).

---

## 8. Concluzii

Această lucrare demonstrează că un cadru hibrid econometric–ML cu frecvență mixtă, ancorat contabil prin dezagregare **Denton–Cholette + RAS** și reconciliere **`MinT-Shrink`**, poate livra prognoze coerente, transparente și competitive statistic pentru economia României pe orizontul **12–24 de luni**.

- **Validare contabilă exactă:** Reconstrucția `CLV20 annual-overlap` reproduce Eurostat `namq_10_a10` la `MAE ≤ 0,00051 pp`, iar reconcilierea `MinT-Shrink` garantează aditivitate la precizie de mașină (`≤ 8,88e-16 pp`).
- **Superioritate empirică la nivel agregat și industrial:** Ex-COVID, ansamblul `ENS` reduce eroarea față de `AR(4)` pe `VAB_TOTAL` cu **`16,2%` la `3M`**, **`23,0%` la `12M`** și **`34,7%` la `24M`** (`Theil-U = 0,653`, `DM_p_HLN = 0,0859`), iar în Industrie cu **`17,7%` la `12M`** (`p = 0,0880`) și în Agricultură cu **`10,2%` la `3M`** (`p = 0,0428`).
- **Perspectivă macroeconomică (scenariu central):** După contracția modestă estimată pentru `2026` (**`−0,44%`**, trasă în jos de `IND −3,85%` și `SRV_TOT −1,40%`, parțial compensate de `B4_CON +8,05%` și `B1_AGR +8,53%`), economia României este proiectată să revină pe creștere la **`+1,75%` în 2027** și **`+2,07%` în 2028 (9 luni)**, într-un model de creștere condus de **Servicii (`+1,50 pp` / `+2,23 pp`)**, **IT&C (`+0,47 pp` / `+0,55 pp`)** și **Construcții (`+0,52 pp` / `+0,25 pp`)**.

---

## 9. Bibliografie

1. Acemoglu, D., Carvalho, V. M., Ozdaglar, A., & Tahbaz-Salehi, A. (2012). The network origins of aggregate fluctuations. *Econometrica*, 80(5), 1977–2016.
2. Athanasopoulos, G., Hyndman, R. J., Kourentzes, N., & Petropoulos, F. (2017). Forecasting with temporal hierarchies. *European Journal of Operational Research*, 262(1), 60–74.
3. Babii, A., Ghysels, E., & Striaukas, J. (2022). Machine learning time series regressions with an application to nowcasting. *Journal of Business & Economic Statistics*, 40(3), 1094–1106.
4. Banca Națională a României (BNR). *Raportul asupra Inflației* și *Occasional Papers* — studii privind suitele de nowcasting (DFM, RA-DFM, MF-BVAR, MIDAS, Bridge) pentru România.
5. Bańbura, M., Giannone, D., Modugno, M., & Reichlin, L. (2013). Now-casting and the real-time data flow. In G. Elliott & A. Timmermann (Eds.), *Handbook of Economic Forecasting* (Vol. 2, pp. 195–237). Elsevier.
6. Carriero, A., Clark, T. E., & Marcellino, M. (2019). Large Bayesian vector autoregressions with stochastic volatility and non-conjugate priors. *Journal of Econometrics*, 212(1), 137–154.
7. Challu, C., Olivares, K. G., Oreshkin, B. N., Garza, F., Mergenthaler-Canseco, M., & Dubrawski, A. (2023). N-HiTS: Neural hierarchical interpolation for time series forecasting. *Proceedings of the AAAI Conference on Artificial Intelligence*, 37(6), 6989–6997.
8. Cholette, P. A. (1984). Adjusting sub-annual series to yearly benchmarks. *Survey Methodology*, 10(1), 35–49.
9. Dagum, E. B., & Cholette, P. A. (2006). *Benchmarking, Temporal Distribution, and Reconciliation Methods for Time Series*. Springer Lecture Notes in Statistics, Vol. 186.
10. Denton, F. T. (1971). Adjustment of monthly or quarterly series to annual totals: An approach based on quadratic minimization. *Journal of the American Statistical Association*, 66(333), 99–102.
11. Diebold, F. X., & Mariano, R. S. (1995). Comparing predictive accuracy. *Journal of Business & Economic Statistics*, 13(3), 253–263.
12. Eurostat (2013). *European System of Accounts — ESA 2010*. Publications Office of the European Union.
13. Eurostat (2024–2026). Bazele de date `namq_10_a10`, `nama_10_a64`, `naio_10_cp1700`, `sts_inpr_m`, `sts_copr_m`, `sts_trtu_m`, `sts_setu_m`.
14. Foroni, C., Marcellino, M., & Schumacher, C. (2015). Unrestricted mixed data sampling (MIDAS): MIDAS regressions with unrestricted lag polynomials. *Journal of the Royal Statistical Society: Series A*, 178(1), 57–82.
15. Ghysels, E., Santa-Clara, P., & Valkanov, R. (2004). The MIDAS touch: Mixed data sampling regression models. *CIRANO Working Papers*, 2004s-20.
16. Ghysels, E., Sinko, A., & Valkanov, R. (2007). MIDAS regressions: Further results and new directions. *Econometric Reviews*, 26(1), 53–90.
17. Giannone, D., Lenza, M., & Primiceri, G. E. (2015). Prior selection for vector autoregressions. *Review of Economics and Statistics*, 97(2), 436–451.
18. Giannone, D., Reichlin, L., & Small, D. (2008). Nowcasting: The real-time informational content of macroeconomic data. *Journal of Monetary Economics*, 55(4), 665–676.
19. Gibbs, I., & Candès, E. (2021). Adaptive conformal inference under distribution shift. *Advances in Neural Information Processing Systems (NeurIPS)*, 34, 1660–1672.
20. Goulet Coulombe, P. (2024). The macroeconomy as a random forest. *Journal of Applied Econometrics*, 39(3), 401–421.
21. Goulet Coulombe, P., Leroux, M., Stevanovic, D., & Surprenant, S. (2022). How is machine learning useful for macroeconomic forecasting? *Journal of Applied Econometrics*, 37(5), 920–964.
22. Harvey, D., Leybourne, S., & Newbold, P. (1997). Testing the equality of prediction mean squared errors. *International Journal of Forecasting*, 13(2), 281–291.
23. Hyndman, R. J., & Koehler, A. B. (2006). Another look at measures of forecast accuracy. *International Journal of Forecasting*, 22(4), 679–688.
24. Ledoit, O., & Wolf, M. (2004). A well-conditioned estimator for large-dimensional covariance matrices. *Journal of Multivariate Analysis*, 88(2), 365–411.
25. Lei, J., G'Sell, M., Rinaldo, A., Tibshirani, R. J., & Wasserman, L. (2018). Distribution-free predictive inference for regression. *Journal of the American Statistical Association*, 113(523), 1094–1111.
26. Lenza, M., & Primiceri, G. E. (2022). How to estimate a vector autoregression after March 2020. *Journal of Applied Econometrics*, 37(4), 688–699.
27. Lim, B., Arık, S. Ö., Loeff, N., & Pfister, T. (2021). Temporal fusion transformers for interpretable multi-horizon time series forecasting. *International Journal of Forecasting*, 37(4), 1748–1764.
28. Panagiotelis, A., Gamakumara, P., Athanasopoulos, G., & Hyndman, R. J. (2023). Probabilistic forecast reconciliation: Properties, evaluation and score optimisation. *European Journal of Operational Research*, 306(2), 693–706.
29. Pesaran, M. H., Schuermann, T., & Weiner, S. M. (2004). Modeling regional interdependencies using a global error-correcting macroeconometric model. *Journal of Business & Economic Statistics*, 22(2), 129–162.
30. Schorfheide, F., & Song, D. (2015). Real-time forecasting with a mixed-frequency VAR. *Journal of Business & Economic Statistics*, 33(3), 366–380.
31. Vovk, V., Gammerman, A., & Shafer, G. (2005). *Algorithmic Learning in a Random World*. Springer.
32. Wickramasuriya, S. L., Athanasopoulos, G., & Hyndman, R. J. (2019). Optimal forecast reconciliation for hierarchical and grouped time series through trace minimization. *Journal of the American Statistical Association*, 114(526), 804–819.
