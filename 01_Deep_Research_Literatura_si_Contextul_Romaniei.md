# 01. Deep Research: Literatura Internațională, Practica Instituțională și Contextul Structural al României (Orizont 12–24 Luni)

> **Obiectivul volumului:** Stabilirea fundamentului științific și empiric pentru construirea unui sistem multi-model de prognoză sectorială pe termen scurt (**12–24 luni / 4–8 trimestre**) aplicat economiei României pentru cele șase sectoare vizate: **Industrie, Servicii, IT, Logistică, Construcții și Agricultură**. Documentul sintetizează literatura econometrică și de Machine Learning (2004–2026), arhitecturile instituționale relevante (BNR, CNSP, BCE/DG ECFIN) și cele șapte rupturi structurale specifice României în intervalul 2020–2027.

---

## 1. Anatomia Orizontului de Prognoză 12–24 Luni (`h = 1..24` luni / `h = 1..8` trimestre)

Prognozarea Valorii Adăugate Brute (**VAB**) și a indicilor de volum pe termen scurt (**STS**) pe un orizont de 12–24 luni nu reprezintă o singură problemă statistică omogenă. Din punct de vedere informațional, raportul semnal-zgomot (*signal-to-noise ratio*) al predictorilor se schimbă radical odată cu creșterea orizontului $h$. Literatura modernă împarte fereastra `[0, 24]` luni în **trei regimuri informaționale distincte**:

| Sub-orizont | Fereastră lunară / trimestrială | Sursa dominantă a puterii predictive | Natura dominantă a erorii | Clasele de modele avantajate |
| :--- | :--- | :--- | :--- | :--- |
| **Regimul 1: Nowcasting & Near-Term** | $h \in [0, 3]$ luni ($Q_0$–$Q_1$) | Rezolvarea *ragged-edge*, indicatori *hard* lunari (IPI, `CNS105`, `COM102B`, `PSC108`), sondaje instantanee (PMI, ESI), date zilnice (Transelectrica, porturi, agro-meteo). | Decontaminarea zgomotului de eșantionare, ajustare sezonieră și revizuirile INS (*Semnal* vs. *Definitiv*). | `RA-DFM`, `U-MIDAS`, `sg-LASSO-MIDAS`, `Bridge Equations`, `Monotone-GBDT` (pentru Agricultură în sezon). |
| **Regimul 2: Short-Term Ciclic** | $h \in [4, 12]$ luni ($Q_2$–$Q_4$) | Indicatori avansați (*leading*): comenzi noi în industrie (`IND102` / `sts_inno_m`), autorizații de construire (`LOC108`), transmisia monetară BNR/ROBOR/IRCC (lag 2–4T), cererea externă Zona Euro / Germania (Ifo, PMI), execuția bugetară PNRR și dinamica salarială. | Schimbări neliniare de regim, defazaje variabile în timp (*time-varying lags*), șocuri fiscale și energetice. | `MF-BVAR-SV`, `FA-GBDT` (Econometrie + reziduu ML), `Macro Random Forest`, `sg-LASSO-MIDAS`, `IO-VAR`. |
| **Regimul 3: Short-to-Medium Transition** | $h \in [13, 24]$ luni ($Q_5$–$Q_8$) | Relații de cointegrare, *mean-reversion* către trendul potențial/echilibre sectoriale, matricea de propagare Input-Output (Leontief), traiectorii exogene condiționate (prognoze BCE/BNR, cadru bugetar multianual, alocări CFM/PNRR). | Acumularea erorii recursive, incapacitatea arborilor ML de a extrapola trenduri, supra-încrederea falsă pe variabile exogene neprevizibile (ex. meteo 2027). | `MF-BVAR-SV` cu *Minnesota + SOC + DIO priors*, `VECM/ARDL`, `IO-Network VAR`, `FA-GBDT` (*direct*), `TFT / N-HiTS` pe panel global CEE. |

### Implicație metodologică critică
Un model optim pe $Q_0$–$Q_1$ (precum o ecuație `U-MIDAS` saturată cu date lunare curente) își pierde rapid acuratețea pe $Q_5$–$Q_8$, unde indicatorii lunari de înaltă frecvență converg spre așteptările necondiționate. Invers, un `VECM` structural sau un `BVAR` fortemente regularizat are erori mai mari pe termen foarte scurt deoarece ignoră asincronia calendarelor de publicare (*ragged-edge*). În consecință, **strategia corectă pentru România este o arhitectură hibridă dependentă de orizont**, în care fiecare familie de modele este ponderată în funcție de performanța sa *out-of-sample* pe fiecare orizont $h$ specific și apoi reconciliată contabil.

```mermaid
flowchart LR
    H0["Regim 1: h = 0..3L (Q0-Q1)<br/>Nowcasting & Ragged-Edge"] --> H1["Regim 2: h = 4..12L (Q2-Q4)<br/>Leading Indicators & Ciclu"]
    H1 --> H2["Regim 3: h = 13..24L (Q5-Q8)<br/>Cointegrare, IO & Scenarii Exogene"]
    H0 -.-> E0["Dominat de: RA-DFM, U-MIDAS,<br/>sg-LASSO-MIDAS, Bridge"]
    H1 -.-> E1["Dominat de: MF-BVAR-SV,<br/>FA-GBDT, MRF, IO-VAR"]
    H2 -.-> E2["Dominat de: BVAR priors GLP,<br/>VECM, Panel TFT/N-HiTS, Climatologie"]
```

---

## 2. Sinteza Literaturii Științifice de Frontieră (Econometrie vs. Machine Learning)

### 2.1. Pilonul Econometric Modern (2004–2025)

1. **Dynamic Factor Models (DFM) și filtrarea Kalman pe date cu *ragged-edge*:**
   - **Giannone, Reichlin & Small (2008)** (*Journal of Monetary Economics*) au formalizat *nowcasting*-ul modern prin modele factoriale dinamice estimate în doi pași (componente principale + filtru Kalman) capabile să proceseze automat seturi asincrone de date lunare și trimestriale.
   - **Bańbura, Giannone, Modugno & Reichlin (2013)** (*Handbook of Economic Forecasting*) au extins cadrul cu estimare *Maximum Likelihood* prin algoritmul Expectation-Maximization (**EM**), permițând maparea exactă a indicatorilor lunari în agregate trimestriale prin aproximarea Mariano–Murasawa, gestionarea datelor lipsă și calculul *news decomposition* (atribuirea fiecărei revizuiri de prognoză exact comunicatului statistic care a generat-o).
   - **Aplicația critică pe economii emergente cu revizuiri mari:** *Release-Augmented DFM (RA-DFM)* extinde matricea de observații pentru a trata edițiile succesive (*Semnal*, *Provizoriu 1/2*, *Definitiv*) ale Institutului Național de Statistică drept semnale zgomotoase diferite ale aceleiași stări latente reale, îmbunătățind acuratețea în timp real față de ignorarea istoricului de revizuiri.

2. **Regresii cu Frecvență Mixtă (MIDAS & U-MIDAS):**
   - **Ghysels, Santa-Clara & Valkanov (2004)** și **Ghysels, Sinko & Valkanov (2007)** au introdus regresia **MIDAS** (*Mixed Data Sampling*), evitând interpolarea arbitrară a datelor prin ponderarea lag-urilor de frecvență înaltă cu polinoame parsimonioase (Beta sau Exponential Almon).
   - **Foroni, Marcellino & Schumacher (2015)** (*JRSS-A*) au demonstrat că atunci când raportul de frecvență $m$ este mic (ex. $m=3$, lunar la trimestrial), varianta nerestricționată **U-MIDAS** (estimată liniar prin OLS sau penalizat) depășește frecvent MIDAS-ul neliniar în termeni de stabilitate și viteză de calcul, fiind ideală ca bloc de bază pentru *nowcasting* sectorial pe VAB.

3. **Bayesian Vector Autoregression cu Frecvență Mixtă și Volatilitate Stochastică (MF-BVAR-SV):**
   - **Schorfheide & Song (2015)** (*Journal of Business & Economic Statistics*) au introdus estimarea în spațiul stărilor a modelelor VAR bayesiene cu frecvență mixtă pentru prognoză macroeconomică lunar-trimestrială.
   - **Carriero, Clark & Marcellino (2019)** (*Journal of Econometrics*) au arătat că includerea **volatilității stochastice (SV)** în BVAR-uri de dimensiune mare îmbunătățește substanțial densitățile predictive și elimină distorsiunile din perioadele de heteroscedasticitate severă (precum șocurile energetice și geopolitice 2022–2024).
   - **Giannone, Lenza & Primiceri (2015)** (*Review of Economics and Statistics*) au rezolvat alegerea ad-hoc a hiperparametrilor de *shrinkage* în priorul Minnesota, *Sum-of-Coefficients (SOC)* și *Dummy-Initial-Observation (DIO)* tratându-i ierarhic și estimându-i prin maximizarea densității marginale a datelor (*marginal likelihood*).
   - **Lenza & Primiceri (2022)** (*Journal of Applied Econometrics*) au rezolvat o vulnerabilitate majoră apărută post-2020: includerea neajustată a observațiilor COVID-19 (`2020Q2–2020Q3`) explodează varianțele reziduale și distruge coeficienții VAR pentru următorii ani. Soluția optimă este **scalarea exogenă a varianței șocurilor** prin multiplicatori $s_t$ în trimestrele extreme (estimabili bayesian), fără a elimina complet acele observații din eșantion.

4. **Rețele de Producție Input-Output și Modele GVAR / Network VAR:**
   - **Acemoglu, Carvalho, Ozdaglar & Tahbaz-Salehi (2012)** (*Econometrica*) au demonstrat riguros că șocurile micro/sectoriale nu se mediază la zero într-o economie modernă dacă matricea legăturilor inter-industriale este asimetrică: ele se propagă în cascadă prin noduri sistemice (precum energia, transportul/logistica și industria prelucrătoare).
   - **Pesaran, Schuermann & Weiner (2004)** (*JBES*) și extensiile **GNAR** (*Generalized Network Autoregressive Models*) folosesc ponderi structurale cunoscute (*a priori*) — în cazul nostru matricea coeficienților tehnici $\mathbf{A}$ și inversa Leontief $(\mathbf{I}-\mathbf{A})^{-1}$ din `naio_10_cp1700` și `FIGARO` — pentru a impune parcimonie în VAR-urile sectoriale, permițând modelarea interacțiunilor între toate cele 8 ramuri ale economiei fără „blestemul dimensionalității”.

### 2.2. Pilonul Machine Learning, Regularizare Structurată și Deep Learning (2020–2026)

1. **Disecția empirică a valorii adăugate a ML în macroeconomie:**
   - **Goulet Coulombe, Leroux, Stevanovic & Surprenant (2022)** (*Journal of Applied Econometrics*, *"How is Machine Learning Useful for Macroeconomic Forecasting?"*) reprezintă lucrarea de referință pentru designul arhitecturii noastre. Autorii descompun câștigul algoritmilor ML în patru mecanisme: *(i) neliniaritate*, *(ii) regularizare*, *(iii) funcții de pierdere alternative* și *(iv) cross-validation*. Concluzia centrală:
     - **Neliniaritatea** este adevăratul *game-changer* în prognoza macroeconomică, dar câștigurile sale se concentrează puternic în **perioadele de stres economic, șocuri de ofertă, crize financiare și schimbări de regim** — exact profilul României 2020–2026.
     - În regimuri calme (*great moderation*), **regularizarea liniară** (factori dinamici, Ridge, ElasticNet) rămâne greu de bătut la orizonturi scurte și medii.
     - **Goulet Coulombe (2024)** (*Journal of Econometrics* / *Macro Random Forest — MRF*) demonstrează că înlocuirea frunzelor constante din arborii de decizie cu regresii liniare regularizate local (variație în timp a parametrilor condusă de starea economiei) și aplicarea **rotațiilor Moving-Average (MA)** asupra lag-urilor reduc drastic supra-ajustarea pe eșantioane macro scurte (`Small-T`).

2. **High-Dimensional Mixed-Frequency ML (`sg-LASSO-MIDAS`):**
   - **Babii, Ghysels & Striaukas (2022)** (*Journal of Business & Economic Statistics*, pachetul `midasml`) au introdus estimatorul **sparse-group LASSO-MIDAS** cu polinoame ortogonale **Legendre**. Penalizarea combină normele $\ell_1$ (sparsitate în interiorul lag-urilor și al indicatorilor individuali) și $\ell_2$ de grup (selectarea sau eliminarea în bloc a unui întreg indicator macroeconomic și a lag-urilor sale). Teoria asimptotică acoperă explicit procese dependente în timp ($\tau$-mixing) și **cozi groase (*heavy tails*)**, ceea ce îl face ideal pentru România (date agro-climatice, energie, fluxuri comerciale).

3. **Deep Learning Multi-Orizont în Regim Global Cross-Learning (`N-HiTS` și `TFT`):**
   - **Challu, Olivares, Oreshkin, Garza, Mergenthaler-Canseco & Dubrawski (2023)** (*AAAI*, **N-HiTS** — *Neural Hierarchical Interpolation for Time Series*) introduce eșantionarea multi-rată (*multi-rate signal sampling*) și interpolarea ierarhică pe blocuri reziduale, excelând pe orizonturi lungi (12–24 luni) și captând simultan ciclul trimestrial/anual și tendința structurală.
   - **Lim, Arık, Loeff & Pfister (2021)** (*International Journal of Forecasting*, **TFT** — *Temporal Fusion Transformer*) separă structural trei tipuri de intrări: *(1)* atribute statice (cod sector, pondere export, intensitate energetică), *(2)* variabile istorice observate (IPI, VAB, comenzi) și *(3)* **covariabile viitoare cunoscute** (calendar ortodox/zile lucrătoare, profile bugetare PNRR aprobate, traiectorii dobânzi/inflație din scenarii). **Regula critică**: TFT și N-HiTS *nu* trebuie antrenate individual pe un singur sector din România (doar ~80–110 observații trimestriale!), ci în regim **global panel** (toate diviziunile `CAEN`/`NACE` `namq_10_a64` și/sau blocul regional **CEE-4: România, Polonia, Cehia, Ungaria**), multiplicând eșantionul efectiv de 15–30 de ori.

4. **Time-Series Foundation Models (Chronos, TimesFM, Moirai — 2024–2026):**
   - Modelele fundaționale pre-antrenate pe miliarde de serii de timp oferă prognoze *zero-shot* competitive ca **benchmark neparametric / prior suplimentar** pentru serii lunare relativ curate (ex. `IND104` sau trafic de marfă).
   - **Limitare critică în contextul României**: majoritatea variantelor *zero-shot* nu încorporează în mod robust relații structurale multivariabile, constrângeri contabile de VAB, intervenții fiscale abrupte (eliminarea scutirilor IT/Construcții la 1 ian. 2025) sau date exogene climatice (`SPEI`/`NDVI`) pentru agricultură. De aceea, utilizarea lor este recomandată strict cu pondere mică și plafonată (max. 5–10%) în ansamblu ca *challenger* de diversificare.

### 2.3. Reconcilierea Ierarhică și Temporală

- **Wickramasuriya, Athanasopoulos & Hyndman (2019)** (*JASA*, **MinT — Minimum Trace Reconciliation**): demonstrează că proiecția liniară folosind inversa matricei de covarianță a erorilor de prognoză pe un pas/orizont $h$ (cu contracție Stein/Ledoit-Wolf — **MinT-Shrink**) minimizează suma varianțelor erorilor tuturor nodurilor din ierarhie sub constrângerea strictă de aditivitate contabilă.
- **Athanasopoulos, Hyndman, Kourentzes & Petropoulos (2017)** (*European Journal of Operational Research*, **THieF**): generalizează reconcilierea în dimensiunea **temporală**, forțând coerența dintre prognozele lunare (`STS`), trimestriale (`VAB`) și anuale (PIB anual / ținte macroeconomice).
- **Panagiotelis, Gamakumara, Athanasopoulos & Hyndman (2023)** (*International Journal of Forecasting*): extinde reconcilierea la **prognoze probabilistice / densități**, permițând ca și intervalele de predicție de 80%/90% să respecte structura de dependență dintre ramuri (esențial pentru stress-testing și managementul riscului de portofoliu bancar).

---

## 3. Practica Instituțională în România și Regiunea CEE

| Instituție | Arhitectură metodologică principală | Elemente specifice relevante pentru proiectul nostru |
| :--- | :--- | :--- |
| **Banca Națională a României (BNR)** | Combinare de densități predictive dintr-o suită multi-model de nowcasting/STF: **DFM**, **RA-DFM**, **MF-BVAR**, **MIDAS**, **Bridge Equations** + model semi-structural **QPM** (*Raportul asupra Inflației*). | 1) Tratarea revizuirilor INS ca semnal informativ în **RA-DFM**.<br>2) Complementaritatea explicită între modele (nicio metodă unică nu domină uniform pe toate componentele și în toate crizele).<br>3) Utilizarea blocurilor tematice: sector real, piața muncii, sondaje *soft* și mediu extern (Zona Euro). |
| **Comisia Națională de Strategie și Prognoză (CNSP)** | Abordare de ofertă (**VAB pe ramuri** + impozite nete pe produs) reconciliată cu cererea agregată (consum, FBCF, export net), balanța energetică și ipoteze exogene fiscal-bugetare. | 1) Defalcarea clară a agriculturii pe producție vegetală/animală și estimări MADR.<br>2) Separarea subramurilor industriale orientate spre export (auto, echipamente electrice) față de industriile energo-intensive.<br>3) Corelarea construcțiilor cu alocările bugetare și fondurile europene/PNRR. |
| **BCE / DG ECFIN & FMI** | Modele **BVAR** cu frecvență mixtă, **DFM** pe blocuri de țări CEE, sondaje de încredere **ESI/BCI** și modele de tip *satellite equations* pentru sectoare. | 1) Integrarea dinamicii Germaniei/Zonei Euro în ecuațiile sectoriale pentru economii deschise integrate în lanțurile de valoare UE (*GVC*).<br>2) Standardizarea evaluării prin *pseudo-real-time backtesting* vs. AR(1)/AR(4). |
| **BCR / S&P Global & Economiști-șefi locali** | Monitorizare lunară prin **BCR Romania Manufacturing PMI** (lansat împreună cu S&P Global și CNIPMMR), corelat cu *BCR/Erste* analize de înaltă frecvență (consum, retail, salarii). | 1) PMI oferă cel mai timpuriu semnal agregat din luna curentă (`T+1 zi lucrătoare`), cu pondere maximă pe **Comenzi Noi (30%)** și **Producție (25%)**.<br>2) Pragul de `50.0` generează nonlinearități clare la punctele de inflexiune ale ciclului industrial. |

---

## 4. Cele 7 Particularități Structurale și Regimuri de Șoc ale României (Critice pentru 2025–2028)

Un model macroeconomic „generic” importat fără adaptare din literatura SUA/Zona Euro va eșua sistematic pe datele României. Sistemul trebuie proiectat explicit în jurul a **șapte realități structurale naționale**:

### 4.1. Revizuirile substanțiale ale Conturilor Naționale Trimestriale INS
INS publică PIB/VAB trimestrial într-un ciclu secvențial cu revizuiri frecvente și uneori de amploare (depășind 0,5–1,2 puncte procentuale pe creșterea trimestrială sau anuală):
- **Semnal** (`T + ~45 zile` — doar PIB agregat, fără VAB pe ramuri);
- **Provizoriu 1** (`T + ~65 zile` — prima dezagregare VAB pe ramuri);
- **Provizoriu 2** (`T + ~95 zile` — actualizare cu surse statistice complete trimestriale);
- **Semidefinitiv** și **Definitiv** (încorporând bilanțuri anuale, Ancheta Structurală în Întreprinderi și reconcilierea anuală).
*Consecință tehnică:* Datele istorice de backtest *nu* pot presupune că versiunea definitivă din prezent era cunoscută în timp real. Se impune construcția unui depozit de **data vintages** și ajustarea sezonieră controlată (stabilizarea parametrilor `JDemetra+` pe calendarul ortodox românesc).

### 4.2. Tranziția de nomenclator CAEN Rev. 2 ↔ CAEN Rev. 3 (NACE Rev. 2.1)
Începând cu **1 ianuarie 2025** (Ordinul președintelui INS nr. 377/2024), statisticile oficiale și raportările Eurostat trec la **CAEN Rev. 3** (armonizare 1:1 cu **NACE Rev. 2.1**). Pentru mediul de afaceri (ONRC), tranziția a fost prelungită prin HG 284/2025 și HG 788/2026 până în **martie–aprilie 2027**.
- **Risc major pentru seriile de timp:** Vechea **Secțiune J** (*Informații și comunicații*) se scindează în două secțiuni distincte — noua **Secțiune J** (editare, radiodifuziune, conținut) și noua **Secțiune K** (telecomunicații, **programare IT**, infrastructură de calcul, servicii informaționale), iar toate literele ulterioare se decalează (`L` financiar, `M` imobiliar, `N` profesional B2B, etc.). Fără un strat formal de *splicing/backcasting*, seriile VAB și `STS` pentru **IT** și **Servicii** vor suferi o ruptură artificială catastrofală!

### 4.3. Șocul fiscal-bugetar și eliminarea facilităților sectoriale (2023–2026)
Consolidarea fiscală sub procedura europeană de deficit excesiv (**EDP**) a introdus intervenții discrete masive care rup elasticitățile istorice dintre cifra de afaceri, salariul brut, salariul net și ocupare:
- Restrângerea parțială a scutirilor în noiembrie 2023 (plafon 10.000 RON), urmată de **eliminarea completă de la 1 ianuarie 2025 (OUG nr. 156/2024)** a facilităților fiscale salariale (scutirea de impozit pe venit 10% și opțiunea Pilon II) în **IT, Construcții, Agricultură și Industria Alimentară**.
- Modificări ale impozitării microîntreprinderilor, impozit minim pe cifra de afaceri, ajustări ale cotelor de TVA (inclusiv în rezidențial) și accizelor.
*Consecință tehnică:* Modelele trebuie să includă **variabile explicite de intervenție structurală** (`step/impulse dummies` și variația efectivă a penei fiscale *tax wedge*) pentru a evita ca algoritmii ML să atribuie greșit scăderea marginilor/angajărilor unor cicluri externe.

### 4.4. Integrarea terestră în Spațiul Schengen (1 ianuarie 2025) și infrastructura rutieră
Eliminarea controalelor la frontierele terestre cu Ungaria și Bulgaria de la 1 ianuarie 2025 a produs o reducere structurală a timpilor de tranzit și a costurilor operaționale pentru transportul rutier și logistica transfrontalieră, suprapusă peste livrările etapizate ale autostrăzilor (**A7, A0, A1**) și peste accelerarea digitalizării fiscale (**RO e-Transport** cu monitorizare UIT/GPS, **RO e-Factura**).
*Consecință tehnică:* În **Logistică (`CAEN H`)**, interceptul dinamic și relația dintre comerțul exterior de bunuri și VAB-ul din transporturi necesită modelare cu *shift* de nivel post-2025Q1 și *priors* informative asupra câștigului de productivitate.

### 4.5. Ciclul investițional PNRR (finalizare august 2026) și tranziția la CFM 2021–2027
Planul Național de Redresare și Reziliență (**PNRR**), renegociat în 2025 la puțin peste **21 mld. EUR** (cu 390 de jaloane/ținte și termen de finalizare în **august 2026**), generează un vârf investițional puternic nelinear urmat de un risc semnificativ de *cliff-effect* (frânare) în 2026T4–2027 dacă absorbția Fondurilor de Coeziune (`CFM 2021–2027`) nu compensează ritmul plăților.
*Consecință tehnică:* Sub-sectorul **Construcții inginerești / infrastructură** nu poate fi prognozat mecanic din lag-uri AR — trebuie condiționat direct pe traiectorii exogene ale cheltuielilor de capital bugetare și plăților UE/PNRR.

### 4.6. Integrarea asimetrică în lanțurile industriale germane/europene și șocurile energetice
Industria prelucrătoare din România (`CAEN C`) este puternic expusă la ciclul industrial al **Germaniei și Zonei Euro** (în special industria auto, componente electrice și cablaje — diviziunile 29, 27, 25), în timp ce subramurile energo-intensive (metalurgie, chimie, materiale de construcții) manifestă o sensibilitate asimetrică și neliniară la prețurile **OPCOM PZU** și **TTF gaze**.

### 4.7. Volatilitatea agro-climatică extremă a Agriculturii
Deși agricultura (`CAEN A`) are o pondere relativ modestă în VAB total (~3,5–4,5%), ea generează frecvent **o treime până la jumătate din variația trimestrială surprinzătoare a PIB-ului României în T3**, din cauza concentrației contabile a producției vegetale în recoltele de vară-toamnă și a sensibilității acute la secetă pedologică și valuri de căldură (în special în Bărăgan, Dobrogea, Moldova și Oltenia). O abordare liniară pe 12–24 luni este metodologic invalidă fără comutare de regim între sezonul curent (date satelitare/meteo) și anul agricol viitor (distribuție climatologică).

---

## 5. Bibliografie Selectivă de Referință

1. **Acemoglu, D., Carvalho, V. M., Ozdaglar, A., & Tahbaz-Salehi, A. (2012).** The network origins of aggregate fluctuations. *Econometrica*, 80(5), 1977–2016.
2. **Athanasopoulos, G., Hyndman, R. J., Kourentzes, N., & Petropoulos, F. (2017).** Forecasting with temporal hierarchies. *European Journal of Operational Research*, 262(1), 60–74.
3. **Babii, A., Ghysels, E., & Striaukas, J. (2022).** Machine learning time series regressions with an application to nowcasting. *Journal of Business & Economic Statistics*, 40(3), 1094–1106.
4. **Bańbura, M., Giannone, D., Modugno, M., & Reichlin, L. (2013).** Now-casting and the real-time data flow. In *Handbook of Economic Forecasting* (Vol. 2, pp. 195–237). Elsevier.
5. **BNR — Banca Națională a României.** *Occasional Papers* & *Raportul asupra Inflației* — studii privind suitele de nowcasting (DFM, RA-DFM, MF-BVAR, MIDAS, Bridge) pentru economia României.
6. **Carriero, A., Clark, T. E., & Marcellino, M. (2019).** Large Bayesian vector autoregressions with stochastic volatility and non-conjugate priors. *Journal of Econometrics*, 212(1), 137–154.
7. **Challu, C., Olivares, K. G., Oreshkin, B. N., Garza, F., Mergenthaler-Canseco, M., & Dubrawski, A. (2023).** N-HiTS: Neural hierarchical interpolation for time series forecasting. *AAAI Conference on Artificial Intelligence*.
8. **Foroni, C., Marcellino, M., & Schumacher, C. (2015).** Unrestricted mixed data sampling (MIDAS): MIDAS regressions with unrestricted lag polynomials. *Journal of the Royal Statistical Society: Series A*, 178(1), 57–82.
9. **Ghysels, E., Santa-Clara, P., & Valkanov, R. (2004).** The MIDAS touch: Mixed data sampling regression models. *CIRANO Working Papers*.
10. **Giannone, D., Lenza, M., & Primiceri, G. E. (2015).** Prior selection for vector autoregressions. *Review of Economics and Statistics*, 97(2), 436–451.
11. **Giannone, D., Reichlin, L., & Small, D. (2008).** Nowcasting: The real-time informational content of macroeconomic data. *Journal of Monetary Economics*, 55(4), 665–676.
12. **Goulet Coulombe, P., Leroux, M., Stevanovic, D., & Surprenant, S. (2022).** How is machine learning useful for macroeconomic forecasting? *Journal of Applied Econometrics*, 37(5), 920–964.
13. **Goulet Coulombe, P. (2024).** The macroeconomy as a random forest. *Journal of Applied Econometrics*, 39(3), 401–421.
14. **Lenza, M., & Primiceri, G. E. (2022).** How to estimate a vector autoregression after March 2020. *Journal of Applied Econometrics*, 37(4), 688–699.
15. **Lim, B., Arık, S. Ö., Loeff, N., & Pfister, T. (2021).** Temporal fusion transformers for interpretable multi-horizon time series forecasting. *International Journal of Forecasting*, 37(4), 1748–1764.
16. **Panagiotelis, A., Gamakumara, P., Athanasopoulos, G., & Hyndman, R. J. (2023).** Probabilistic forecast reconciliation: Properties, evaluation and score optimisation. *European Journal of Operational Research*, 306(2), 693–706.
17. **Pesaran, M. H., Schuermann, T., & Weiner, S. M. (2004).** Modeling regional interdependencies using a global error-correcting macroeconometric model. *Journal of Business & Economic Statistics*, 22(2), 129–162.
18. **Schorfheide, F., & Song, D. (2015).** Real-time forecasting with a mixed-frequency VAR. *Journal of Business & Economic Statistics*, 33(3), 366–380.
19. **Wickramasuriya, S. L., Athanasopoulos, G., & Hyndman, R. J. (2019).** Optimal forecast reconciliation for hierarchical and grouped time series through trace minimization. *Journal of the American Statistical Association*, 114(526), 804–819.
