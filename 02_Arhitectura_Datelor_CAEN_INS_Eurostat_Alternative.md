# 02. Arhitectura Datelor, Ierarhia Contabilă, Tranziția CAEN Rev. 2 ↔ Rev. 3 și Feature Engineering

> **Obiectivul volumului:** Definirea unei arhitecturi de date *production-grade* care elimină dubla numărare contabilă dintre **Servicii**, **IT** și **Logistică**, gestionează riguros trecerea de la **CAEN Rev. 2** la **CAEN Rev. 3 (NACE Rev. 2.1)**, inventariază codurile exacte **INS TEMPO**, **Eurostat SDMX**, **BNR**, **MF** și **datele alternative**, și formalizază operatorul de propagare **Input-Output Leontief**.

---

## 1. Rezolvarea Problemei de Dublă Contabilizare: Arborele Ierarhic al VAB

Una dintre cele mai frecvente erori metodologice în prognozele sectoriale pentru România este tratarea celor șase sectoare cerute (*Industrie, Servicii, IT, Logistică, Construcții, Agricultură*) ca serii plate independente. În standardul **SEC 2010** al Conturilor Naționale:
- **Logistică (`CAEN H` — Transport și depozitare)** face parte din macro-sectorul **Servicii**;
- **IT & Comunicații (`CAEN Rev. 2: J` / `CAEN Rev. 3: K`, plus media în noua `J`)** face parte tot din macro-sectorul **Servicii**;
- Din acest motiv, simpla însumare `Industrie + Servicii + IT + Logistică + Construcții + Agricultură` **contabilizează dublu** atât IT-ul, cât și Logistica!

### Soluția optimă: Ierarhie contabilă strictă pe 3 niveluri (11 noduri modelate, 8 noduri *bottom-level*)

Definim un arbore ierarhic strict cu $N = 11$ noduri ($K = 8$ noduri frunză mutual exclusive și colectiv exhaustive pentru **Valoarea Adăugată Brută Totală — `VAB_TOTAL`**), la care se atașează separat ecuația punte pentru `Impozite nete pe produs` pentru a obține `PIB`:

$$\text{PIB}_t = \text{VAB\_TOTAL}_t + \text{Impozite\_nete\_pe\_produs}_t$$

| Nivel | Cod Nod | Denumire | Definiție CAEN Rev. 2 (istoric până în 2024) | Definiție CAEN Rev. 3 / NACE Rev. 2.1 (din 2025) | Raportat în setul celor 6 sectoare cerute? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Nivel 0** | `VAB_TOTAL` | Total Valoare Adăugată Brută | Secțiunile `A–U` | Secțiunile `A–V` | Agregat de control |
| **Nivel 1** | `IND` | **Total Industrie** | `B + C + D + E` | `B + C + D + E` | **DA — Sector 1 (Industrie)** |
| **Nivel 1** | `SRV_TOT` | **Total Servicii** | `G–U` | `G–V` | **DA — Sector 2 (Servicii)** |
| **Nivel 2 (Frunză)** | `B1_AGR` | **Agricultură, silvicultură, pescuit** | `A` | `A` | **DA — Sector 6 (Agricultură)** |
| **Nivel 2 (Frunză)** | `B2_IND_C` | Industria prelucrătoare | `C` | `C` | Sub-ramură Industrie |
| **Nivel 2 (Frunză)** | `B3_IND_BDE` | Extractivă, energie, gaze, apă și deșeuri | `B + D + E` | `B + D + E` | Sub-ramură Industrie |
| **Nivel 2 (Frunză)** | `B4_CON` | **Construcții** | `F` | `F` | **DA — Sector 5 (Construcții)** |
| **Nivel 2 (Frunză)** | `B5_LOG` | **Logistică: Transport și depozitare** | `H` (div. `49–53`) | `H` (div. `49–53`) | **DA — Sector 4 (Logistică)** |
| **Nivel 2 (Frunză)** | `B6_ITC` | **IT & Comunicații** *(cu sub-model IT pur div. 62–63)* | `J` (div. `58–63`) | `K` (div. `61–63`) + *media `J` alocată contabil* | **DA — Sector 3 (IT)** |
| **Nivel 2 (Frunză)** | `B7_SRV_COM_HORECA` | Comerț și HoReCa | `G + I` | `G + I` | Sub-ramură reziduală Servicii |
| **Nivel 2 (Frunză)** | `B8_SRV_FIN_B2B_PUB` | Financiar, imobiliar, B2B, servicii publice și alte servicii | `K–U` | `L–V` (+ ajustare media `J` dacă e separată) | Sub-ramură reziduală Servicii |

> **Observație privind izolarea „IT pur” (div. 62–63):** În matricea trimestrială INS `CON106` și în Eurostat `namq_10_a10`, sectorul raportat agregat este `J` (CAEN Rev. 2 — *Informații și comunicații*, ~7% din VAB). Pentru a obține dinamica reală a **IT-ului pur** (programare, consultanță software și procesare date, div. `62–63`), sistemul folosește un model satelit dedicat pe **`namq_10_a64`** (`J62_J63`), completat lunar cu **`sts_setu_m`** (`J62`, `J63`), `FOM105I`/`FOM106G` (div. 62) și exporturile IT BNR din Balanța de Plăți. În arborele de reconciliere, nodul `B6_ITC` menține aditivitatea exactă cu `SRV_TOT`, iar dezagregarea internă `B6_ITC = IT_PUR (62-63) + TELECOM (61) + MEDIA (58-60)` se face printr-un pas secundar MinT.

### 1.1. Diagrama Ierarhiei Contabile (`VAB_TOTAL`)

```mermaid
flowchart TD
    T["VAB_TOTAL (Nivel 0: A-U / A-V)"]
    T --> B1["B1_AGR: Agricultura (CAEN A)"]
    T --> IND["IND: Total Industrie (B+C+D+E)"]
    T --> B4["B4_CON: Constructii (CAEN F)"]
    T --> SRV["SRV_TOT: Total Servicii (G-U / G-V)"]

    IND --> B2["B2_IND_C: Prelucratoare (C)"]
    IND --> B3["B3_IND_BDE: Extractiva si Energie (B+D+E)"]

    SRV --> B5["B5_LOG: Logistica - Transport/Depozitare (H)"]
    SRV --> B6["B6_ITC: IT si Comunicatii (Rev.2: J / Rev.3: K+J)"]
    SRV --> B7["B7_SRV_COM_HORECA: Comert si HoReCa (G+I)"]
    SRV --> B8["B8_SRV_FIN_B2B_PUB: Fin., Imob., B2B, Public (K-U / L-V)"]

    B6 -.-> IT_P["Model Satelit: IT Pur (div. 62-63)"]
    B6 -.-> TEL["Model Satelit: Telecom (div. 61)"]
    B6 -.-> MED["Model Satelit: Media/Editare (div. 58-60)"]
```

### 1.2. Matricea de Însumare $\mathbf{S}$ ($11 \times 8$)

Ordonând nodurile frunză în vectorul $\mathbf{b}_t = \big(B1, B2, B3, B4, B5, B6, B7, B8\big)'$ și vectorul complet al ierarhiei ca:

$$\mathbf{y}_t = \big(\text{VAB\_TOTAL},\; \text{IND},\; \text{SRV\_TOT},\; B1,\; B2,\; B3,\; B4,\; B5,\; B6,\; B7,\; B8\big)' = \mathbf{S}\,\mathbf{b}_t$$

matricea de însumare $\mathbf{S} \in \{0,1\}^{11 \times 8}$ este definită exact prin:

$$\mathbf{S} = \begin{bmatrix}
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
\end{bmatrix}$$

> **Condiție de aditivitate în prețuri comparabile:** În Conturile Naționale SEC 2010, volumele înlănțuite la anul de referință (`chain-linked volumes, 2020=100`) **NU** sunt exact aditive datorită efectului de înlănțuire Laspeyres. Reconcilierea $\mathbf{y}_t = \mathbf{S}\mathbf{b}_t$ trebuie efectuată **exclusiv în prețurile medii ale anului precedent (PYP — *Previous Year Prices*)**, unde aditivitatea este exactă matematic, iar apoi seriile reconciliate sunt înlănțuite (*annual overlap*) în indici de volum și creșteri procentuale (detaliat în Volumul 05).

---

## 2. Tranziția CAEN Rev. 2 ↔ CAEN Rev. 3 (NACE Rev. 2.1) și Protocolul de *Backcasting*

Începând cu **1 ianuarie 2025** (Ordinul INS nr. 377/2024), statisticile oficiale românești au adoptat **CAEN Rev. 3** (corespondență 1:1 cu **NACE Rev. 2.1**), cu o perioadă de tranziție la ONRC prelungită succesiv (HG nr. 284/2025 și HG nr. 788/2026) până în **martie–aprilie 2027**. Această revizuire schimbă radical literele secțiunilor de servicii și delimitează mult mai curat sectorul IT.

### 2.1. Tabel complet de corespondență pentru cele 6 sectoare

| Domeniu Economic | CAEN Rev. 2 (NACE Rev. 2) | CAEN Rev. 3 (NACE Rev. 2.1) | Modificări structurale critice și impact asupra seriilor |
| :--- | :--- | :--- | :--- |
| **Agricultură, silvicultură, pescuit** | Secțiunea **A** (`01–03`) | Secțiunea **A** (`01–03`) | Fără schimbare la nivel de secțiune; ajustări minore interne la activități suport. |
| **Industrie** | **B** (`05–09`), **C** (`10–33`), **D** (`35`), **E** (`36–39`) | **B** (`05–09`), **C** (`10–33`), **D** (`35`), **E** (`36–39`) | Stabilitate la nivel de secțiuni. În `D` și `E` sunt rafinate clasificările pentru producția din surse regenerabile, stocare energie și intermediere energetică. |
| **Construcții** | Secțiunea **F** (`41–43`) | Secțiunea **F** (`41–43`) | Stabilitate la nivel de secțiune; clarificări privind activitățile de intermediere pentru construcții și lucrările specializate. |
| **Comerț** | Secțiunea **G** (`45–47`) | Secțiunea **G** (`46–47`) | **Eliminarea distincției canal fizic vs. online** la comerțul cu amănuntul (împărțirea se face după *ce* se vinde, nu *cum* se vinde) și integrarea reparațiilor auto (`45` mutat în alte diviziuni / `T`). |
| **Logistică: Transport și depozitare** | Secțiunea **H** (`49–53`) | Secțiunea **H** (`49–53`) | Stabilitate la nivel de secțiune. În div. `52` (în special `522` / `523`), clarificări explicite pentru **casele de expediții, intermediere în transporturi și centrele logistice**. |
| **HoReCa** | Secțiunea **I** (`55–56`) | Secțiunea **I** (`55–56`) | Stabilitate la nivel de secțiune; integrarea platformelor de intermediere cazare/livrări. |
| **Editare, Media, Conținut** | Parte din vechea **J** (`58–60`) | **Noua Secțiune J** (`58–60`) | **SCINDARE MAJORĂ:** Media, editarea (inclusiv editare de software în anumite realocări) și difuzarea se separă de IT&C! |
| **Telecom & IT (Programare, Cloud)** | Parte din vechea **J** (`61–63`) | **Noua Secțiune K** (`61–63`) | **SCINDARE MAJORĂ:** `61` (`6110`, `6120`, `6190` telecomunicații), **`62`** (`6210` soft la comandă, `6220` consultanță IT, `6290` alte servicii IT), **`63`** (`6310` prelucrare date/hosting/cloud, `6391/6399`). Izolează curat IT-ul! |
| **Servicii financiare și asigurări** | Vechea **K** (`64–66`) | **Noua Secțiune L** (`64–66`) | Decalare de literă (`K → L`). Nu confundați noul `K` (IT/Telecom!) cu vechiul `K` (Finanțe!). |
| **Tranzacții imobiliare** | Vechea **L** (`68`) | **Noua Secțiune M** (`68`) | Decalare de literă (`L → M`). |
| **Profesionale, științifice și tehnice** | Vechea **M** (`69–75`) | **Noua Secțiune N** (`69–75`) | Decalare de literă (`M → N`). |
| **Administrative și suport** | Vechea **N** (`77–82`) | **Noua Secțiune O** (`77–82`) | Decalare de literă (`N → O`). |
| **Administrație publică, Învățământ, Sănătate** | Vechile **O, P, Q** | **Noile Secțiuni P, Q, R** | Decalare cu o poziție (`O→P`, `P→Q`, `Q→R`). |
| **Arte, alte servicii, gospodării, extrateritoriale** | Vechile **R, S, T, U** | **Noile Secțiuni S, T, U, V** | Expansionare totală la **22 de secțiuni (`A–V`)** față de 21 (`A–U`) în Rev. 2. |

### 2.2. Protocolul operațional de *Splicing* și *Backcasting* (2000–2026+)

1. **Perioada de suprapunere (*overlap*):** Păstrăm în baza de date internă o cheie canonică stabilă (`B1_AGR`..`B8_SRV_FIN_B2B_PUB`) și *nu* referențiem codurile de literă brute în codul modelelor.
2. **Splicing multiplicativ pe serii de indici (STS & VAB):** Când INS/Eurostat publică seria recalculată în Rev. 3 pornind din perioada $t^*$, seriile istorice Rev. 2 sunt legate multiplicativ prin factorul de suprapunere pe minimum 4 trimestre (sau 12 luni) comune:
   $$I_t^{\text{spliced}} = I_t^{\text{Rev2}} \cdot \frac{\frac{1}{m}\sum_{s=t^*}^{t^*+m-1} I_s^{\text{Rev3}}}{\frac{1}{m}\sum_{s=t^*}^{t^*+m-1} I_s^{\text{Rev2}}}, \quad t < t^*$$
3. **Alocarea secțiunii `J` vs. `K` (Media vs. IT&C):** Dacă INS raportează încă `J+K` agregat pe trimestrial în `namq_10_a10` pentru comparabilitate istorică, cele două rămân împreună în `B6_ITC`. De îndată ce seriile backcastate pe `K` (`61–63`) acoperă istoricul complet, se actualizează vectorul de ponderi și se păstrează un *dummy* de verificare a rupturii structurale în 2025Q1 (test Chow / Bai-Perron pe seriile de creștere trimestrială).
4. **Atenție la datele de registru (`FOM105I` / `ONRC`):** Deoarece firmele au termen până în martie–aprilie 2027 pentru actualizarea codurilor la ONRC, în 2025–2026 este obligatorie agregarea după **tabelele de corespondență oficiale INS Rev. 2 ↔ Rev. 3** și verificarea fluxurilor de angajați/cifră de afaceri care pot „migra” artificial între vechiul `6201`→`6210`, `6202`→`6220` sau `5829` (editare software) → `62xx`.

---

## 3. Catalogul Exhaustiv al Surselor de Date (INS TEMPO, Eurostat, BNR, MF, Alternative)

### 3.1. Surse Oficiale Naționale (INS TEMPO-Online)

| Domeniu | Cod Matrice TEMPO | Descriere Indicator | Frecvență | Decalaj Publicare | Sectoare Țintă / Utilizare |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Conturi Naționale** | `CON106` *(serie A..)* | PIB trimestrial și VAB pe ramuri (prețuri curente, comparabile PYP, indici de volum, brute și ajustate sezonier) | Trimestrial | `T+65` (`P1`), `T+95` (`P2`) | **Variabilă țintă principală** pentru toate cele 6 sectoare |
| **Ocupare & Productivitate** | `CON108C`, `CON109C`, `CON110E/F` | Populație ocupată, ore lucrate, productivitatea muncii și productivitatea orară pe ramuri | Trimestrial | `T+70`–`T+95` | Calcul ULC sectorial și constrângeri ofertă |
| **Industrie (IPI)** | `IND104K/L/M` (2015=100), **`IND104N/O/P`** (2021=100) | Indicele Producției Industriale pe diviziuni CAEN (brut, ajustat zile lucrătoare, ajustat sezonier) | Lunar | `T+42`–`T+45` zile | **Industrie** (nowcast `Q0` + dinamică `B2_IND_C`, `B3_IND_BDE`) |
| **Industrie (Cifră afaceri)** | `IND101H/I/J` | Indicii valorici ai cifrei de afaceri din industrie (total, piața internă, piața externă) | Lunar | `T+40`–`T+45` zile | **Industrie** + deflatare cu IPPI pentru proxy volum |
| **Industrie (Comenzi noi)** | `IND102` *(familii lunare)* | Indicii valorici ai comenzilor noi din industria prelucrătoare (total, intern, extern) | Lunar | `T+40`–`T+45` zile | **Industrie** (*leading indicator* cu lead de 2–6 luni!) |
| **Construcții (Volum)** | `CNS105I/J/K` | Indicii volumului lucrărilor de construcții (clădiri rezidențiale, nerezidențiale, inginerești) | Lunar | `T+45` zile | **Construcții** (dezaggregare obligatorie pe 3 sub-segmente) |
| **Construcții (Autorizații)** | `LOC108D/E` | Autorizații de construire eliberate (număr și suprafață utilă m², brut și ajustat sezonier) | Lunar | `T+30` zile | **Construcții** (*leading indicator* cu lead de 6–12 luni) |
| **Servicii B2B, IT & Transport** | `PSC108G/H/I` | Indicii valorici ai cifrei de afaceri pentru servicii de piață prestate în principal întreprinderilor (include IT, telecom, transport, depozitare, B2B) | Lunar | `T+45` zile | **IT**, **Logistică**, **Servicii B2B** (se deflatează!) |
| **Comerț cu amănuntul** | `COM101B`, `COM102B` | Cifra de afaceri și indicii de volum în comerțul cu amănuntul (alimentar, nealimentar, carburanți) | Lunar | `T+35` zile | **Servicii (`B7`)** & consum privat + spillover spre **Logistică** |
| **Transporturi fizice** | `TRN135A`, `TRN137A/B` | Pasageri transportați și mărfuri transportate (tone, tone-km) pe moduri de transport | Trimestrial / Anual | `T+60`–`T+90` zile | **Logistică (`B5_LOG`)** — verificare fizică vs. cifră afaceri |
| **Agricultură** | `AGR101A`, `AGR103A` + comunicate producție vegetală/animală | Fond funciar, suprafețe însămânțate, producție cereale/oleaginoase, efective animale | Anual / Sezonier | Variabil (iul–oct pt. recolte) | **Agricultură (`B1_AGR`)** |
| **Piața muncii (Lunar)** | `FOM105I`, `FOM106G` | Efectivul salariaților și câștigul salarial mediu net lunar pe secțiuni și diviziuni CAEN | Lunar | `T+42` zile | **Toate sectoarele** (masa salarială reală pentru **Servicii**; ocupare în **IT div. 62** și **Construcții**) |
| **Prețuri / Deflatori** | `IPC` lunar, `IPPI` (`PRE` familii) | Indicele Prețurilor de Consum și Indicele Prețurilor Producției Industriale (intern/extern) | Lunar | `T+12` (`IPC`), `T+32` (`IPPI`) | Deflatare `IND101`, `IND102`, `PSC108`, salarii reale |

### 3.2. Surse Europene (Eurostat SDMX API — Extracție Automatizată)

| Cod Dataset Eurostat | Conținut Exact | Frecvență | Rol Strategic în Model |
| :--- | :--- | :--- | :--- |
| `namq_10_a10` | Conturi Naționale Trimestriale — VAB pe 10 ramuri principale (`RO`, `DE`, `PL`, `CZ`, `HU`, `EA20`) | Trimestrial | Serie țintă armonizată + **bloc extern CEE-4 și Zona Euro** pentru cross-learning ML |
| `namq_10_a64` | Conturi Naționale Trimestriale — VAB pe **64 ramuri detaliate** | Trimestrial | **Izolarea `J62_J63` (IT pur)** și `H49`–`H53` (Logistică) + date pentru panel global DL |
| `sts_inpr_m` / `sts_inno_m` | Producție și comenzi noi în industrie (lunare, `SCA`) | Lunar | Nowcast și *leading* pentru **Industrie** (`RO` și `DE`/`EA20`) |
| `sts_copr_m` / `sts_cobp_m` | Producție în construcții și autorizații de construire (`RO`, `EA20`) | Lunar | **Construcții** (`B4_CON`) |
| `sts_setu_m` / `sts_trtu_m` | Cifră de afaceri în servicii (dezagregată `H49–H53`, `J61–J63`, `M–N`) și comerț cu amănuntul | Lunar | **IT**, **Logistică**, **Servicii** — acoperire granulară de înaltă frecvență |
| `naio_10_cp1700` | Tabele Input-Output Simetrice (produs × produs, prețuri de bază) pentru România | Anual (lag 2–3 ani) | **Calculul matricei Leontief $(\mathbf{I}-\mathbf{A})^{-1}$** și al spillover-urilor |
| **FIGARO** (Eurostat/JRC) | Multi-Regional Input-Output (MRIO) la nivelul UE și partenerilor globali | Anual | Expunerea României la lanțurile valorice europene (Germania Auto, energie, IT) |

### 3.3. Surse Macro-Financiare, Sondaje și Date Alternative (*Nowcasting & Leading Edge*)

| Categorie | Sursă / Indicator | Frecvență | Decalaj | Sectoare Impactate |
| :--- | :--- | :--- | :--- | :--- |
| **Banca Națională a României (BNR)** | Balanța de Plăți (exporturi servicii **IT&C** și **transport rutier**, mil. EUR); creditare sectorială (consum, ipotecar, corporate pe ramuri); rate dobânzi (`ROBOR`, `IRCC`, rata cheie); `EUR/RON`, `REER` | Lunar | `T+40`–`T+45` (BoP), `T+25` (credit), zilnic (rate/FX) | **IT**, **Logistică**, **Construcții (Rezidențial)**, **Servicii**, **Industrie** |
| **Ministerul Finanțelor (MF)** | Execuția bugetară lunară: cheltuieli de capital, proiecte cu finanțare din fonduri externe nerambursabile (**FEN / PNRR**), transferuri sociale / pensii | Lunar | `T+28` zile | **Construcții (Inginerești)**, **Servicii** (venit disponibil) |
| **Sondaje de Conjunctură** | **BCR Romania Manufacturing PMI** (S&P Global: New Orders, Output, Employment, Backlogs); **DG ECFIN ESI/BCI** pe România și Germania (Industrie, Construcții, Servicii, Retail, Consum); **Ifo Germania** | Lunar | `T+1 zi` (PMI), `T-2 zile` (ESI — în ultima săptămână a lunii!) | **Industrie**, **Servicii**, **Construcții**, **Logistică** (cele mai timpurii semnale!) |
| **Energie & Utilități** | **Transelectrica** (sarcină electrică industrială/sistem național, orar → zilnic); **OPCOM PZU** (preț energie electrică România); **TTF Gas** & **Brent / motorină** | Zilnic / Lunar | `T+0`–`T+1` zi | **Industrie** (`B2`, `B3`), **Logistică** (cost combustibil) |
| **Agro-Meteo & Satelitar** | **Copernicus ERA5** (**SPEI-3 / SPEI-6**, anomalii temperatură maximă >35°C, precipitații pe regiuni NUTS-2); **Sentinel-2 / MODIS** (**NDVI / VCI**); **JRC MARS Crop Monitoring Bulletin** (prognoza lunară de randamente la ha pentru România); cotații **MATIF** (grâu, porumb, rapiță) și preț uree/îngrășăminte | Zilnic / Decadal / Lunar | `T+2`–`T+15` zile | **Agricultură (`B1_AGR`)** — singurii predictori reali ai șocurilor de ofertă agricolă! |
| **Mobilitate & Real Estate** | Trafic mărfuri **Portul Constanța**; fluxuri rutiere **CNAIR** / km noi autostradă; tranzacții imobiliare **ANCPI**; indici agregați fiscali (*RO e-Factura / RO e-Transport* dacă sunt accesibili) | Lunar / Trimestrial | `T+10`–`T+30` zile | **Logistică (`B5_LOG`)**, **Construcții (`B4_CON`)** |
| **Tech Global (pentru IT RO)** | **US BEA** *Private Fixed Investment in Software & R&D* (trimestrial); **Eurozone Services PMI**; **NASDAQ-100 / IGV Software CapEx** & indicatori de *IT hiring sentiment* | Lunar / Trimestrial | `T+1`–`T+45` zile | **IT (`B6_ITC` / `J62–63`)** — lead de 2–3 trimestre asupra exportului românesc de software |

---

## 4. Feature Engineering Macro-Sectorial și Operatorul de Rețea Leontief

### 4.1. Ajustarea Sezonieră și Calendarul Ortodox Românesc (`JDemetra+`)
Pachetele implicite de ajustare sezonieră (ex. X-13ARIMA-SEATS configurat pentru vestul Europei) **eșuează** pe datele României deoarece tratează Paștele catolic, nu **Paștele ortodox** și zilele punte bugetare (*Rusaliile*, *Sf. Maria*, *1 Decembrie*). Protocolul standard:
- Definirea unui fișier explicit de regresie calendaristică în **`JDemetra+` (TRAMO/SEATS sau X-13)**: zile lucrătoare (*6 regressors*), an bisect, **variabilă mobilă Paște ortodox** (`fereastră pre-Paște = 7 zile`), și *outliers* de tip `AO` (*Additive Outlier*) / `LS` (*Level Shift*) fixați doar pe evenimente reale cunoscute (`2020Q2`, `2025Q1 Schengen`).
- În **backtesting**, ajustarea sezonieră se re-estimează la fiecare fereastră *vintage* (evitând *look-ahead bias* introdus de filtrele simetrice Henderson).

### 4.2. Staționarizare, Rotații Moving-Average și Aliniere *Skip-Sampling*
1. **Transformări țintă:** Pentru toate modelele (cu excepția celor explicit cointegrate `VECM`/`ARDL`), ținta trimestrială la orizontul $h$ este exprimată în rată de creștere logaritmică anualizată sau cumulată (`chain-linked` sau `PYP`):
   - Creștere trimestrială: $g_{i,t} = 100 \cdot (\ln Y_{i,t} - \ln Y_{i,t-1})$
   - Creștere cumulată pe orizontul $h$ (stabilizează drastic predicțiile pe `h = 4..8Q` / 12–24 luni!):
     $$g_{i,t+h}^{(h)} = \frac{400}{h} \cdot (\ln Y_{i,t+h} - \ln Y_{i,t})$$
   - Pentru modelele de arbori ML (`LightGBM`/`HistGBDT`), se testează explicit și ținta *YoY* ($\Delta_4 \ln Y_{i,t+h}$) sau reziduul față de componenta liniară (`FA-GBDT`).
2. **Rotații Moving-Average (Goulet Coulombe, 2022):** Înlocuirea lag-urilor individuale zgomotoase $\{x_{t-1}, x_{t-2}, x_{t-3}, x_{t-4}\}$ cu filtre ortogonalizate/medii mobile (`MA1`, `MA2`, `MA4`, `MA8`) reduce colinearitatea severă și îmbunătățește implicit regularizarea modelelor de ML pe eșantioane scurte (`Small-T`).
3. **Alinierea *Skip-Sampling* fără *data leakage*:** Pentru prognoza trimestrului $T+h$ folosind informația disponibilă la data de *cutoff* $t_0$ (ex. a 15-a zi a lunii $m_0$), fiecare predictor lunar $X_j$ intră cu cel mai recent indice publicat efectiv la $t_0$:
   $$m_{\text{avail}}(j, t_0) = \max \{m : \text{release\_date}(X_{j,m}) \le t_0\}$$
   iar pentru valorile lipsă din trimestrul curent (*ragged-edge*) se aplică mai întâi completarea prin filtrul Kalman (`RA-DFM`) sau specificarea `U-MIDAS` *with lead alignment* pe ultimul bloc disponibil.

### 4.3. Operatorul de Spillover Inter-Sectorial Leontief (`naio_10_cp1700` & `FIGARO`)

Din tabelul simetric Input-Output al României (`naio_10_cp1700`), agregat conform celor 8 noduri frunză ale noastre (`B1..B8`), construim matricea coeficienților tehnici $\mathbf{A} \in \mathbb{R}^{8 \times 8}$ unde $a_{ij} = Z_{ij} / X_j$ reprezintă ponderea inputului livrat de sectorul $i$ în producția totală a sectorului $j$. **Inversa Leontief** este:

$$\mathbf{L} = (\mathbf{I}_8 - \mathbf{A})^{-1} = \mathbf{I}_8 + \mathbf{A} + \mathbf{A}^2 + \mathbf{A}^3 + \cdots$$

Pornind de la $\mathbf{L}$ (cu diagonala setată la zero, $\tilde{\mathbf{L}} = \mathbf{L} - \text{diag}(\mathbf{L})$, și normalizată pe rânduri/coloane), definim **doi predictori structurali dinamici** pentru fiecare sector $i$:

1. **Spillover *Downstream Demand* (șocuri venite de la clienții sectorului $i$):**
   $$S^{\text{down}}_{i,t} = \sum_{j \neq i} w^{\text{row}}_{ij}\, g_{j,t}, \qquad w^{\text{row}}_{ij} = \frac{\tilde{l}_{ij}}{\sum_{k \neq i} \tilde{l}_{ik}}$$
   *Exemplu România:* Un șoc pozitiv în `B4_CON` (investiții PNRR) și `B2_IND_C` (auto/export) se propagă imediat ca cerere *downstream* în **`B5_LOG` (Logistică)** și **`B3_IND_BDE` (Energie/Materiale)**.

2. **Spillover *Upstream Supply/Cost* (șocuri de ofertă/cost venite de la furnizorii sectorului $i$):**
   $$S^{\text{up}}_{i,t} = \sum_{j \neq i} w^{\text{col}}_{ji}\, \pi^{\text{PPI}}_{j,t}, \qquad w^{\text{col}}_{ji} = \frac{\tilde{l}_{ji}}{\sum_{k \neq i} \tilde{l}_{ki}}$$
   *Exemplu România:* Un șoc de preț în `B3_IND_BDE` (electricitate/gaze OPCOM/TTF) și `B5_LOG` (transport rutier/motorină) presează direct marjele și VAB-ul real al **`B2_IND_C` (Industrie prelucrătoare)** și **`B1_AGR` (Agricultură)**.

> **Verificare practică:** În `config/ro_sectoral_schema.json` este inclusă matricea tehnică calibrată $\mathbf{A}$ pe cele 8 ramuri ale României, iar clasa `LeontiefSpilloverBuilder` din `reference_pipeline/sectoral_forecaster_ro.py` calculează automat $\mathbf{L} = (\mathbf{I}-\mathbf{A})^{-1}$ și feature-urile $S^{\text{down}}_{i,t}$ și $S^{\text{up}}_{i,t}$ fără scurgere de informație viitoare (*strict causal lags*).
