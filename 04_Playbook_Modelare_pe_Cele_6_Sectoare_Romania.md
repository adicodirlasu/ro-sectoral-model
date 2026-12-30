# 04. Playbook Tehnic de Modelare pe Cele 6 Sectoare Economice ale României

> **Obiectivul volumului:** Specificații complete, gata de implementare (*implementation-ready*), pentru fiecare dintre cele **6 sectoare solicitate**: **Industrie, Servicii, IT, Logistică, Construcții și Agricultură**. Fiecare fișă detaliază definiția contabilă, sub-dezagregarea recomandată, predictorii organizați pe niveluri (*Tier 1 / 2 / 3*) cu lag-uri optime, rupturile structurale ale României și perechile de modele **Champion / Challenger** pe cele trei sub-orizonturi (`1–3L`, `4–12L`, `13–24L`).

---

## Sectorul 1: Industrie (`IND` = `B2_IND_C + B3_IND_BDE`)

### 1.1. Profil structural și serie țintă
- **Acoperire contabilă:** Secțiunile **B** (extractivă), **C** (prelucrătoare — ~80% din VAB industrial), **D** (energie electrică, gaze, abur) și **E** (apă, salubritate, deșeuri) — identice în CAEN Rev. 2 și CAEN Rev. 3.
- **Modelare split obligatorie:** Separarea **`B2_IND_C` (Prelucrătoare)** — ciclică, orientată spre export european (auto `div. 29`, echipamente electrice `div. 27`, produse metalice `div. 25`, alimentară `div. 10`) — de **`B3_IND_BDE` (Energie/Utilități/Extractivă)**, puternic influențată de hidrologie, reglementări de preț, capacități regenerabile noi și producția de gaze (inclusiv perspectiva *Neptun Deep* 2027+).
- **Serie țintă:** VAB trimestrial `CON106` / `namq_10_a10` (PYP / `SCA`); serie proxy lunară: `IND104N/O/P` (`2021=100`, `sts_inpr_m`).

### 1.2. Setul de predictori cu lag-uri optime (în luni / trimestre)

| Nivel | Predictor / Sursă | Lead / Lag optim | Mecanism economic | Semn așteptat |
| :--- | :--- | :--- | :--- | :---: |
| **Tier 1 (Nowcast & Leading Core)** | `IND104O/P` (IPI lunar `RO`) | `0` – `1L` | Proxy direct al volumului fizic VAB | `+` |
| **Tier 1** | **BCR Romania Manufacturing PMI** (*Headline*, *New Orders*, *Output*) | `0` – `4L` | Cel mai rapid semnal al ciclului industrial (`T+1 zi`) | `+` (prag `50`) |
| **Tier 1** | `IND102` / `sts_inno_m` (Comenzi noi în industrie, **piața externă** / IPPI extern) | `2` – `6L` | Anticipează livrările auto, cablaje și mașini-unelte | `+` |
| **Tier 1** | **Ifo Business Climate & Expectations (Germania)** + **Eurozone Mfg. PMI** | `2` – `8L` | Cererea din principalele lanțuri de valoare germane (`GVC`) | `+` |
| **Tier 2 (Costuri & Competitivitate)** | **Transelectrica** (consum/sarcină electrică orară industrială ajustată temp.) | `0` – `1L` | Confirmare în timp real a gradului de încărcare a fabricilor | `+` |
| **Tier 2** | **OPCOM PZU** (EUR/MWh) & **TTF Gas** (raportate la media pre-2021) | `1` – `6L` | Șoc de cost energo-intensiv (metalurgie, chimie, materiale construcții) | `-` |
| **Tier 2** | **ULC industrial** (`FOM106G` / `CON110F`) & **REER RON/EUR** | `2` – `8L` | Eroziunea competitivității prin costuri salariale și curs real | `-` |
| **Tier 3 (Spillover & Structură)** | `S_down` Leontief din `B4_CON` (materiale construcții) & `B7` (industrie alimentară) | `1` – `4L` | Cerere internă derivată din investiții PNRR și consum | `+` |
| **Tier 3** | *Inventory-to-Sales* (ESI Industrie — stocuri produse finite vs. comenzi) | `2` – `6L` | Mecanismul de dezstocare (*destocking cycle*) | `-` |

### 1.3. Rupturi structurale specifice și tratament
- **2020Q2:** Oprire fabrici auto (*AO* + scalare varianță Lenza-Primiceri).
- **2022–2023:** Șocul energetic asupra ramurilor energo-intensive (cerere asimetrică față de auto).
- **1 ianuarie 2025:** Eliminarea facilităților fiscale din **industria alimentară (`div. 10–11`)** — inclusă prin *dummy* de cost salarial în ecuația `B2_IND_C` / sub-bloc alimentar.

### 1.4. Modele Champion / Challenger pe orizont
- **`1–3L`:** **Champion:** `RA-DFM` + `sg-LASSO-MIDAS` (cu PMI, `IND104`, Transelectrica) | **Challenger:** `U-MIDAS`.
- **`4–12L`:** **Champion:** `MF-BVAR-SV` (bloc RO + Germania/EA20 + energie) + `FA-GBDT` (neliniaritate la pragul PMI 50 și șocuri OPCOM/TTF) | **Challenger:** `IO-VAR`.
- **`13–24L`:** **Champion:** `MF-BVAR-SV` (priori GLP + condiționare pe prognoza BCE a PIB Zona Euro) + `VECM` cointegrat cu cererea externă | **Challenger:** `TFT` (panel CEE-4 `namq_10_a64`).

---

## Sectorul 2: Servicii (`SRV_TOT` = `B5_LOG + B6_ITC + B7_SRV_COM_HORECA + B8_SRV_FIN_B2B_PUB`)

### 2.1. Profil structural și serie țintă
- **Acoperire contabilă:** Secțiunile **`G–U`** (CAEN Rev. 2) / **`G–V`** (CAEN Rev. 3) — reprezintă peste **60% din VAB total al României**.
- **Regula de aur anti-dublă contabilizare:** Sectorul **Total Servicii** se raportează atât la nivel agregat (`SRV_TOT`), cât și descompus în cele **4 componente frunză** — **`B5_LOG` (Logistică)**, **`B6_ITC` (IT&C)**, **`B7_SRV_COM_HORECA` (Comerț & HoReCa)** și **`B8_SRV_FIN_B2B_PUB` (Financiar, Imobiliar, B2B, Servicii Publice)** — iar valoarea finală raportată este reconciliată exact prin **MinT-Shrink**.
- **Serie țintă:** VAB `CON106` / `namq_10_a10`; serii lunare proxy: `COM102B` (retail volum) + `PSC108H` (servicii B2B deflatat cu IPC servicii).

### 2.2. Setul de predictori (focați pe `SRV_TOT`, `B7` și `B8`)

| Nivel | Predictor / Sursă | Lead / Lag optim | Mecanism economic | Semn așteptat |
| :--- | :--- | :--- | :--- | :---: |
| **Tier 1** | `COM102B` / `sts_trtu_m` (Retail volum: alimentar, nealimentar, carburanți) | `0` – `2L` | Proxy direct al cererii de servicii comerciale (`B7`) | `+` |
| **Tier 1** | **Masa salarială reală netă** (`FOM105I × FOM106G / IPC`) | `0` – `6L` | Principalul motor al consumului privat în România | `+` |
| **Tier 1** | `PSC108H` / `sts_setu_m` (servicii prestate întreprinderilor, deflatat) | `0` – `2L` | Proxy pentru `B8` (consultanță, juridic, inginerie, suport) | `+` |
| **Tier 2** | **DG ECFIN ESI — Servicii, Retail & Consumer Confidence (`RO`)** | `1` – `4L` | Așteptări de cerere și intenții de achiziții majore | `+` |
| **Tier 2** | **Credit nou de consum în RON** (BNR) + **IRCC/ROBOR** | `2` – `8L` | Impulsul de lichiditate / efectul dobânzii asupra cheltuielilor discreționare | `+` / `-` |
| **Tier 2** | **Transferuri sociale & cheltuieli de personal bugetare** (execuție MF) | `1` – `6L` | Venit disponibil (pensii, salarii bugetare — mare elasticitate pe retail/HoReCa) | `+` |
| **Tier 3** | **Rata șomajului BIM** + **IPC servicii / inflație de bază CORE2 ajustat** | `2` – `8L` | Eroziunea puterii de cumpărare reală la praguri de inflație ridicată | `-` |
| **Tier 3** | **Înnoptări în structuri turistice** (INS) & **remiteri din diaspora** (BNR BoP) | `1` – `4L` | Suport pentru HoReCa (`I`) și consum privat sezonier | `+` |
| **Tier 3** | `S_down` Leontief din `B2_IND_C` și `B4_CON` | `1` – `4L` | Servicii B2B (inginerie, audit, leasing, pază) legate de sectorul productiv | `+` |

### 2.3. Rupturi structurale specifice
- **Consolidarea fiscală 2025–2026:** Majorări de taxe indirecte (TVA / accize) și plafonări salariale publice → reduc brusc venitul disponibil real și consumul de servicii neesențiale. Se recomandă introducerea variabilei de **impuls fiscal asupra gospodăriilor** (`Δ% venit disponibil real proiectat`).
- **Imobiliare imputate (`CAEN L` Rev. 2 / `M` Rev. 3):** O mare parte a VAB imobiliar reprezintă chirii imputate foarte persistente (`AR(1) ≈ 0.9`). Separarea sau regularizarea puternică pe `B8` previne contaminarea ciclului commercial (`B7`).

### 2.4. Modele Champion / Challenger pe orizont
- **`1–3L`:** **Champion:** `RA-DFM` + `Bridge/U-MIDAS` (`COM102B`, `PSC108H`, ESI) | **Challenger:** `sg-LASSO-MIDAS`.
- **`4–12L`:** **Champion:** `MF-BVAR-SV` + `FA-GBDT` (surprinde asimetria pragului de inflație ridicată asupra consumului) | **Challenger:** `ARDL-ECM` pe masa salarială reală.
- **`13–24L`:** **Champion:** `ARDL-ECM` / `MF-BVAR-SV` (condiționat pe traiectoria inflației și a ratei BNR) **reconciliat MinT-Shrink** cu `B5_LOG` și `B6_ITC` | **Challenger:** `N-HiTS` (panel CEE-4).

---

## Sectorul 3: IT (`B6_ITC` + Model Satelit `IT_PUR` div. `62–63`)

### 3.1. Profil structural și serie țintă
- **Acoperire contabilă critică (CAEN Rev. 2 vs. Rev. 3):**
  - În Conturile Naționale istorice (`CON106` / `namq_10_a10`): Secțiunea **J** (CAEN Rev. 2 — *Informații și comunicații*, incluzând Editare/Media `58–60`, Telecom `61`, **IT Programare & Consultanță `62`** și **Prelucrare date/Cloud `63`**).
  - În **CAEN Rev. 3 / NACE Rev. 2.1 (din 2025)**: Media/Editarea se mută în **noua Secțiune J** (`58–60`), iar Telecom + **IT pur (`6210`, `6220`, `6290`, `6310`)** devin **noua Secțiune K** (`61–63`)!
- **Arhitectură recomandată pe 2 niveluri:**
  1. Modelul principal `B6_ITC` menține aditivitatea contabilă în arborele `SRV_TOT` (`VAB_TOTAL`).
  2. **Modelul satelit `IT_PUR` (`J62_J63` din `namq_10_a64`)** izolează dinamica reală a industriei software/cloud de componenta matură și lentă de Telecom (`61`).
- **Atenție la distorsiunea deflatorului:** În România, creșterile nominale ale salariilor IT se pot traduce parțial artificial în VAB nominal și pot fi deflatate imprecis dacă se folosesc indici de preț Telecom. **Verificați întotdeauna coerența dintre VAB real, numărul de salariați (`FOM105I` div. 62) și exporturile reale BNR!**

### 3.2. Setul de predictori (orientare masivă spre export B2B & ciclu tech global)

| Nivel | Predictor / Sursă | Lead / Lag optim | Mecanism economic | Semn așteptat |
| :--- | :--- | :--- | :--- | :---: |
| **Tier 1** | **Exporturi lunare de servicii IT&C / informatice** (BNR Balanța de Plăți, mil. EUR, deflatate) | `0` – `2L` | ~70–80% din cererea industriei IT românești este de export B2B (*nearshoring/R&D*) | `+` |
| **Tier 1** | `sts_setu_m` (`J62`, `J63` în Rev. 2 / `K62`, `K63` în Rev. 3) & `PSC108H` | `0` – `2L` | Cifra de afaceri lunară deflatată — proxy direct al producției | `+` |
| **Tier 1** | `FOM105I` (Efectiv salariați div. `62`) & `FOM106G` (Salariu mediu net div. `62`) | `0` – `3L` | **Principalul input de ofertă** în producția de software | `+` (ocupare) |
| **Tier 2** | **US BEA Private Fixed Investment in Software & R&D** (trimestrial) | `2` – `6T` (`6–18L`) | Indicatorul global cu cel mai clar *lead* asupra contractelor de outsourcing din România | `+` |
| **Tier 2** | **Eurozone Services PMI** (componenta *Business Expectations* / IT & B2B) | `2` – `6L` | Cererea din Germania, UK, Franța, Olanda și Nordice | `+` |
| **Tier 2** | **NASDAQ-100 / SaaS CapEx Cycle (IGV)** — variație anuală | `2` – `6L` | Anticipează ciclurile de angajări/disponibilizări la centrele tech globale din RO | `+` |
| **Tier 3** | **ULC relativ RO vs. PL / CZ / IN** (`EUR/RON` + salarii brute IT) | `4` – `8L` | Pierderea/câștigul de competitivitate ca destinație de *nearshoring* | `-` |
| **Tier 3** | **Variabilă de intervenție fiscală (`Tax Wedge IT`)**: `2023Q4` (plafon 10k RON) și `2025Q1` (eliminare totală OUG 156/2024) | `0` – `4T` | Șoc asupra costului brut angajator / net angajat și ritmului de recrutare | `-` |
| **Tier 3** | **Turnover digital / cheltuieli digitalizare PNRR** (C7 Transformare digitală) | `2` – `6L` | Susține segmentul intern IT (cloud guvernamental, ERP, securitate cibernetică) | `+` |

### 3.3. Rupturi structurale specifice și tratament
- **Eliminarea scutirii de impozit pe venit IT:**
  - *Valul 1 (nov. 2023):* scutire limitată la 10.000 RON brut + contribuție Pilon II opțională.
  - *Valul 2 (1 ianuarie 2025, OUG nr. 156/2024):* eliminarea completă a facilității fiscale de 10%.
  - *Tratament econometric:* Nu lăsați modelele AR să trateze încetinirea din 2024–2025 ca o scădere permanentă a trendului potențial! Includeți un **`impulse/step dummy`** pentru șocul penei fiscale (*tax wedge*) **și** un factor de *shrinkage* al creșterii tendențiale de la era post-COVID (12–18%/an) către un ritm matur european (4–8%/an, susținut de trecerea de la *headcount outsourcing* la **AI/cloud engineering** cu valoare adăugată mai mare pe angajat).

### 3.4. Modele Champion / Challenger pe orizont
- **`1–3L`:** **Champion:** `sg-LASSO-MIDAS` (cu exporturi IT BNR, `sts_setu_m` `J62/J63`, `FOM105I`) | **Challenger:** `U-MIDAS`.
- **`4–12L`:** **Champion:** `MF-BVAR` cu **bloc global Tech (`US Software CapEx`, `EZ Services PMI`, `NASDAQ-100`)** + `FA-GBDT` cu corecție de ruptură fiscală | **Challenger:** `MRF` (parametri variabili odată cu ciclul global tech).
- **`13–24L`:** **Champion:** `MF-BVAR-SV` cu *trend mean-reversion* către productivitatea matură UE + `TFT` (*known future*: fiscalitate + trend digitalizare) | **Challenger:** `ARDL-ECM` pe cererea globală de software și ULC relativ.

---

## Sectorul 4: Logistică (`B5_LOG` — `CAEN H`, Diviziunile `49–53`)

### 4.1. Profil structural și serie țintă
- **Acoperire contabilă:** Secțiunea **H** (*Transport și depozitare* — identică ca literă în Rev. 2 și Rev. 3):
  - `div. 49`: Transport terestru și prin conducte (dominat de transportul rutier internațional de marfă `4941`, + feroviar);
  - `div. 50`: Transport pe apă (Portul Constanța & Dunăre);
  - `div. 51`: Transport aerian;
  - `div. 52`: Depozitare, manipulări și case de expediții (**recalibrat metodologic în CAEN Rev. 3!**);
  - `div. 53`: Servicii poștale și de curierat (corelat strâns cu *e-commerce*).
- **Serie țintă:** VAB `CON106` / `namq_10_a10` (`H`) și `namq_10_a64` (`H49–H53`); proxy lunar: `sts_setu_m` (`H49–H53`) deflatat + `TRN137A/B` (mărfuri în tone / tone-km).

### 4.2. Setul de predictori (rețea Leontief + fluxuri comerciale + infrastructură)

| Nivel | Predictor / Sursă | Lead / Lag optim | Mecanism economic | Semn așteptat |
| :--- | :--- | :--- | :--- | :---: |
| **Tier 1** | `sts_setu_m` (`H49`, `H52`, `H53`) & `PSC108H` (deflate cu indicele preț transport) | `0` – `2L` | Proxy lunar direct al veniturilor și volumelor logistice | `+` |
| **Tier 1** | `TRN137A/B` (tone și tone-km mărfuri pe moduri de transport) | `0` – `2L` | Activitatea fizică — validează volumele reale față de tarife | `+` |
| **Tier 1** | **Exporturi de servicii de transport rutier** (BNR Balanța de Plăți, mil. EUR) | `0` – `3L` | Transportatorii români sunt exportatori neți majori în UE! | `+` |
| **Tier 2** | **Volumul comerțului exterior cu bunuri (FOB + CIF)** + `COM102B` (retail) | `0` – `4L` | Fluxul fizic intern/extern care alimentează camioanele și depozitele | `+` |
| **Tier 2** | **`S_down` Leontief din `B2_IND_C` (Industrie), `B4_CON` (Construcții) și `B7` (Comerț)** | `1` – `6L` | **Cel mai puternic canal structural** (logistica este un sector *derived demand*) | `+` |
| **Tier 2** | **Trafic mărfuri Portul Constanța** (mil. tone / containere TEU) | `0` – `3L` | Hub regional Marea Neagră + fluxuri de tranzit cereale/containere | `+` |
| **Tier 3** | **Preț motorină / Brent (RON/litru)** + **taxe drum europene (Toll Collect DE/HU/AT)** | `1` – `6L` | Șoc asimetric asupra marjelor transportatorilor și volumelor interne | `-` |
| **Tier 3** | **Intervenție Schengen terestru (`2025Q1`)** + **km noi de autostradă (A7, A0, A1)** | `0` – `8T` | Reducere timp așteptare frontiere + câștig de viteză comercială și *nearshoring* | `+` |
| **Tier 3** | **BCR/EZ Mfg. PMI** + **cerere e-commerce / `div. 53`** | `2` – `6L` | Ciclul manufacturier european și consumul online | `+` |

### 4.3. Rupturi structurale specifice și tratament
- **Aderarea terestră la Spațiul Schengen (1 ianuarie 2025):** Eliminarea timpilor de așteptare la frontierele cu Ungaria și Bulgaria generează un **salt pozitiv de productivitate (creșterea kilometrilor parcurși/camion/zi)** și scăderea costurilor logistice totale — modelat prin **`step-shift` pe intercept în 2025Q1** și un prior bayesian pozitiv modest (evitând extrapolarea exagerată a șocului unică dată).
- **Digitalizarea fiscală (*RO e-Transport* UIT/GPS):** Impact de conformare și potențial efect de „scoatere la lumină” (*formalization boost*) în datele raportate statistic — nu trebuie confundat cu o accelerare pură a volumului fizic (de aceea `TRN137` + traficul Port Constanța sunt esențiale pentru cross-check!).
- **Șocul geopolitic 2022–2024 (tranzit cereale Ucraina prin Constanța):** Modelat ca *additive outlier / transitory level shift* pentru a nu supraestima baza istorică a transportului naval/feroviar (`div. 50 / 4920`).

### 4.4. Modele Champion / Challenger pe orizont
- **`1–3L`:** **Champion:** `RA-DFM` + `sg-LASSO-MIDAS` (`sts_setu_m` `H49–53`, BoP transport, Port Constanța) | **Challenger:** `U-MIDAS`.
- **`4–12L`:** **Champion:** **`IO-Network VAR`** (cuplat direct la Industrie `B2_IND_C`, Comerț `B7` și Construcții `B4_CON`) + `FA-GBDT` | **Challenger:** `MF-BVAR-SV`.
- **`13–24L`:** **Champion:** `IO-Network VAR` + `MF-BVAR-SV` (condiționat pe comerțul exterior și investițiile în coridoarele de transport) | **Challenger:** `N-HiTS` (panel CEE-4).

---

## Sectorul 5: Construcții (`B4_CON` — `CAEN F`)

### 5.1. Profil structural și dezagregare OBLIGATORIE pe 3 sub-segmente
Modelarea agregată a secțiunii `F` în România este o **eroare clasică** deoarece ascunde cicluri diametral opuse între:
1. **Clădiri Rezidențiale (~20–25% din volum):** puterea de cumpărare, rate **IRCC/ROBOR**, credit ipotecar, cote TVA locuințe și autorizații `LOC108`.
2. **Clădiri Nerezidențiale (~25–30% din volum):** centre logistice (*nearshoring* Schengen!), parcuri industriale, retail parks, birouri, investiții private corporative (FBCF).
3. **Construcții Inginerești / Infrastructură (~45–55% din volum):** autostrăzi (A7, A0, A1, A8), căi ferate, energie, apă-canal — **dominate de bugetul public, PNRR și Fondul de Coeziune**.

- **Serie țintă:** VAB `CON106` / `namq_10_a10` (`F`); serii lunare proxy: `CNS105I/J/K` (`sts_copr_m`) **defalcate pe cele 3 categorii de obiective**.

### 5.2. Setul de predictori pe sub-segmente

| Sub-segment | Predictor / Sursă | Lead / Lag optim | Mecanism economic | Semn așteptat |
| :--- | :--- | :--- | :--- | :---: |
| **Toate (`F`)** | `CNS105K` / `sts_copr_m` (indice volum lucrări, `SCA`) | `0` – `1L` | Proxy direct lunar al VAB în construcții | `+` |
| **Toate (`F`)** | **DG ECFIN ESI — Construcții** (*Order Books*, *Employment Expectations*) | `1` – `6L` | Luni de activitate asigurată în portofoliul antreprenorilor | `+` |
| **Rezidențial** | **`LOC108D/E` (Autorizații de construire — suprafață utilă m²)** | **`6` – `12L`** | *Pipeline* fizic viitor cu lag de începere și execuție | `+` |
| **Rezidențial** | **IRCC / ROBOR 3M** + **credite ipotecare noi** (BNR) + **tranzacții ANCPI** | `3` – `6T` (`9–18L`) | Transmisia monetară asupra cererii imobiliare | `-` (rate) / `+` (credit) |
| **Rezidențial** | **Salariu real** (`FOM106G / IPC`) & **modificări TVA locuințe** | `2` – `6L` | Accesibilitatea (*affordability ratio*) și devansarea achizițiilor înainte de creșteri TVA | `+` / `-` |
| **Inginerești** | **Execuția bugetară MF: cheltuieli de capital + plăți FEN/PNRR** | `0` – `4L` | **Motorul #1** — legătură directă cu decontările CNAIR, CFR, primării | `+` |
| **Inginerești** | **Traiectoria exogenă PNRR (finalizare august 2026) → CFM 2021–2027** | `0` – `8T` | *Known future covariate* pentru evitarea orbirii la *cliff-effect*! | `+` |
| **Costuri (`F`)** | **IPPI materiale de construcții** (oțel, ciment, bitum) & **`FOM106G` div. `41–43`** | `1` – `6L` | Compresia marjelor și decalajul dintre valoarea nominală și volumul real | `-` |
| **Nerezidențial** | **FBCF privat / comenzi logistice-industriale** & **randamente depozite/birouri** | `2` – `6T` | Cerere pentru hale industriale și centre logistice post-Schengen | `+` |

### 5.3. Rupturi structurale specifice și tratament
- **Eliminarea facilităților fiscale salariale (`1 ianuarie 2025`, OUG 156/2024):** Crește costul unitar al muncii în construcții și stimulează parțial economia subterană / renegocierea prețurilor contractelor publice.
- **Vârful PNRR (2025–august 2026) și riscul de frânare (`2026Q4–2027`):** Un model AR/BVAR pur necondiționat va proiecta mecanic menținerea ritmului record de creștere din perioada de vârf a plăților PNRR. **Soluție obligatorie:** Condiționarea sub-modelului *Inginerești* pe **calendarul de plăți PNRR/CFM și bugetul multianual de investiții** (cu scenarii *Baseline*, *Întârziere absorbție -25%*, *Accelerare CFM +15%*).
- **Sezonalitate meteo severă în T1:** Anomaliile de temperatură din ianuarie–februarie (îngheț vs. iarnă blândă) mută lucrări între `T4` și `T1` → includerea variabilei *zile cu îngheț* (`T_min < 0°C` ERA5) în modelul lunar `CNS105`.

### 5.4. Modele Champion / Challenger pe orizont (strategie Bottom-Up pe cele 3 sub-segmente)
- **`1–3L`:** **Champion:** `U-MIDAS` / `RA-DFM` (`CNS105` defalcat + execuția bugetară MF + zile îngheț) | **Challenger:** `sg-LASSO-MIDAS`.
- **`4–12L`:** **Champion:** **Model compus**: `ARDL/BVAR` monetar (*Rezidențial*, lag `LOC108`+`IRCC`) + `Bridge fiscal` (*Inginerești*, plăți PNRR/CFM) + `FA-GBDT` cu **constrângeri monotone** (`IRCC <= 0`, `LOC108 >= 0`, `CapEx >= 0`) | **Challenger:** `MF-BVAR-SV`.
- **`13–24L`:** **Champion:** **Scenarii condiționate pe buget/PNRR/CFM** + `MF-BVAR-SV` (*Rezidențial/Nerezidențial*) | **Challenger:** `TFT` cu *known future* (calendar fonduri UE + traiectorie dobândă BNR).

---

## Sectorul 6: Agricultură (`B1_AGR` — `CAEN A`, Diviziunile `01–03`)

### 6.1. Profil structural, anomalii contabile și de ce modelele liniare eșuează
- **Pondere vs. volatilitate:** Deși agricultura reprezintă ~`3,5–4,5%` din VAB total al României, șocurile de producție vegetală pot genera frecvent **±0,5 până la ±1,2 p.p. impact direct în creșterea anuală a PIB-ului**, deoarece peste **65–75% din producția vegetală anuală este înregistrată contabil în T3 și T4** (SEC 2010 — distribuția pe trimestre pe baza recoltelor și a costurilor).
- **Adevărul metodologic esențial pe 12–24 luni:**
  - În **orizontul `h = 1..9L` (anul agricol curent)**, rezultatul depinde covârșitor de **interacțiunea neliniară dintre umiditatea solului și valurile de căldură extremă** din fereastra critică de polenizare (ex. iunie–iulie pentru porumb/floarea-soarelui; martie–mai pentru grâu/rapiță). Modelele VAR/BVAR liniare sunt complet oarbe la aceste variabile!
  - În **orizontul `h = 10..24L` (anul agricol următor, încă neînsămânțat!)**, **nicio variabilă meteo curentă nu are putere predictivă** peste climatologia sezonieră (cu eventuale semnale foarte slabe ENSO/teleconexiuni). Orice model ML complex care încearcă să „prognozeze” seceta de peste 18 luni din datele curente face pur *overfitting* pe zgomot!

### 6.2. Setul de predictori pe calendar fenologic

| Categorie | Predictor / Sursă | Fereastră critică | Mecanism biologic / economic | Semn așteptat |
| :--- | :--- | :--- | :--- | :---: |
| **Agro-Meteo (Tier 1)** | **Copernicus ERA5: `SPEI-3` și `SPEI-6`** (ponderat pe suprafața agricolă din Sud-Muntenia/Bărăgan, Sud-Est/Dobrogea, Nord-Est/Moldova, Sud-Vest/Oltenia) | `mar–aug` (an curent) | Deficitul hidric standardizat (precipitații − evapotranspirație) | `+` (nonlinear: prag `<-1.5` sever!) |
| **Agro-Meteo (Tier 1)** | **Nr. zile cu $T_{\max} > 35^\circ\text{C}$ (*heat stress days*)** în perioada înflorire/polenizare porumb | `iun–aug` | **Efect de prag neliniar extrem** — distruge recolta indiferent de ploaia medie | `-` (brusc) |
| **Satelitar (Tier 1)** | **Sentinel-2 / MODIS: `NDVI` și `VCI` (*Vegetation Condition Index*)** anomalie vs. media 10 ani | `apr–aug` | Măsoară direct starea reală a masei vegetale și a stresului hidric în câmp | `+` |
| **Instituțional (Tier 1)** | **Comisia Europeană — `JRC MARS Crop Monitoring Bulletin`** (prognoza lunară de randament t/ha România: grâu, porumb, orz, floarea-soarelui, rapiță) | `mar–oct` | Cea mai precisă sursă oficială europeană de randament pre-recoltă | `+` |
| **Ofertă / Piețe (Tier 2)** | **Suprafețele însămânțate** (MADR/INS) + **umiditatea solului la semănatul de toamnă** | `oct–nov` (pt. `t+6..9L`) | Stabilește baza potențială a recoltei de grâu/rapiță din anul următor | `+` |
| **Ofertă / Cost (Tier 2)** | **Cotații `MATIF`** (grâu, porumb, rapiță) vs. **preț îngrășăminte azotate (uree) & motorină** | `6` – `18L` | Determină decizia economică a fermierilor privind fertilizarea și suprafețele | `+` / `-` |
| **Politici & Structură (Tier 3)** | **Plăți APIA / PNS**, **eliminarea facilităților fiscale agricole (`1 ian. 2025`)**, suprafață irigată efectiv | `anual` | Lichiditate și reziliență la secetă pe termen mediu | `+` / `-` |

### 6.3. Arhitectură cu **Comutare de Regim pe Orizont** (Champion / Challenger)

```mermaid
flowchart LR
    H["Orizont de prognoza B1_AGR"] --> R1["h = 1..9 luni (Anul agricol curent)"]
    H --> R2["h = 10..24 luni (Anul agricol urmator)"]
    R1 --> M1["Champion: Monotone-GBDT / GAM Fenologic<br/>(SPEI-3/6, Heat >35C, NDVI/VCI, JRC MARS)<br/>+ Constrangere de medie cu producția zootehnica AR(1)"]
    R2 --> M2["Champion: Trend Stocastic (Local Linear Trend)<br/>+ Ansamblu Climatologic Monte Carlo (peste SPEI istoric 1995-2026)<br/>Benzi de incertitudine realiste, zero overfitting!"]
```

- **`h = 1..9L` (sezon curent):** **Champion:** `Monotone-GBDT / GAM Fenologic` (cu `SPEI`, `heat days > 35°C`, `NDVI/VCI`, `JRC MARS`) combinat cu un model simplu `AR(1)` pentru componenta zootehnică și silvicultură | **Challenger:** `sg-LASSO` cu termeni spline pe `SPEI`.
- **`h = 10..24L` (sezon următor):** **Champion:** **Model Structural cu Trend Tehnologic Stocastic + Simulare Monte Carlo Climatologică** (1.000 de extrageri din distribuția empirică a șocurilor `SPEI`/`NDVI` regionale, rezultând media așteptată și fan-chart-ul real `P10–P90`) | **Challenger:** Media mobilă multianuală ajustată cu suprafața însămânțată.

---

## 5. Matrice Sintetică de Selecție a Predictorilor și Modelelor pe Cele 6 Sectoare

| Sector | Nod Ierarhic | Ponderea Medie Orientativă în VAB | Driverul #1 (`4–12L`) | Principalul Risc / Ruptură 2025–2027 | Model Champion (`4–12L`) | Model Champion (`13–24L`) |
| :--- | :--- | :---: | :--- | :--- | :--- | :--- |
| **Industrie** | `IND` (`B2+B3`) | ~21–24% | `IND102` + Germania Ifo / EZ PMI + energie | Slăbiciunea industriei auto DE & preț energie | `MF-BVAR-SV` + `FA-GBDT` | `MF-BVAR-SV` + `VECM` |
| **Servicii** | `SRV_TOT` (`B5..B8`) | ~62–66% | Masa salarială reală netă + `COM102B` | Consolidare fiscală / TVA / inflație | `MF-BVAR-SV` + `FA-GBDT` | `ARDL-ECM` + **MinT** |
| **IT** | `B6_ITC` (+ `J62–63`) | ~6,5–7,5% *(IT pur ~4%)* | Export IT BNR BoP + US/EU Tech CapEx | Eliminare facilități (`1 ian. 2025`) + AI | `sg-LASSO-MIDAS` + `MF-BVAR` | `MF-BVAR` (trend matur) + `TFT` |
| **Logistică** | `B5_LOG` (`H`) | ~6,5–7,5% | `S_down` Industrie/Comerț + export transport | **Schengen terestru 2025Q1** + autostrăzi | `IO-Network VAR` + `FA-GBDT` | `IO-Network VAR` + `MF-BVAR` |
| **Construcții** | `B4_CON` (`F`) | ~6,5–8,0% | PNRR/CFM (Inginerești) + `LOC108`/IRCC (Rez.) | **Cliff-effect PNRR post-aug. 2026** + taxe | Bottom-up 3 seg. + `FA-GBDT` | Scenarii PNRR/CFM + `BVAR` |
| **Agricultură** | `B1_AGR` (`A`) | ~3,5–4,5% | `SPEI-3/6`, `T>35°C`, `NDVI`, `JRC MARS` | Secetă extremă Bărăgan/Dobrogea/Moldova | `Monotone-GBDT` fenologic | Trend + **Monte Carlo meteo** |

*(Ponderile orientative reflectă structura recentă a VAB României în SEC 2010; sumele de `IND + SRV_TOT + CON + AGR` = `100%`, iar `IT` și `Logistică` sunt incluse în `SRV_TOT`.)*
