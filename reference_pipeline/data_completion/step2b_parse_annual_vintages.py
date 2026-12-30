#!/usr/bin/env python3
"""
Step 2b: Extract the 4 local annual INS GDP/GVA vintage PDFs that had
numar_tabele_validate = 0 in Acoperire_PIB_VAB_vintages.csv:
  - pib_2023r_def.pdf
  - pib_2023r_semidef.pdf
  - pib_2024r_semidef.pdf
  - pib_2025r_semidef.pdf
Also extracts Tabel 1 (nominal GDP in mil RON, din., defl.) + Tabel 2 (A10 din., defl.).
"""

import csv
import hashlib
import os
import re
import subprocess

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
ORIG_DIR = os.path.join(BASE_DRIVE, "INS_vintages_originale")
OUT_DIR = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "02_INS_vintages_si_OECD",
)
PDF_BIN = (
    "/Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/"
    "Professional/AI/Sectoral Model/reference_pipeline/data_completion/pdf_extract"
)

SECTOR_PATTERNS = [
    ("A", r"Agricultur[ăa],?\s*silvicultur[ăa]\s*[şșs]i\s*pescuit"),
    ("B-E", r"^\s*Industrie\b"),
    ("F", r"^\s*Construc[ţțt]ii\b"),
    ("G-I", r"(?:Comer[ţțt]\s*cu\s*ridicata.*?restaurante|restaurante)"),
    ("J", r"Informa[ţțt]ii\s*[şșs]i\s*comunica[ţțt]ii"),
    ("K", r"Intermedieri\s*financiare"),
    ("L", r"Tranzac[ţțt]ii\s*imobiliare"),
    ("M-N", r"servicii\s*suport"),
    ("O-Q", r"asisten[ţțt][ăa]\s*social[ăa]"),
    ("R-U", r"uz\s*casnic"),
    ("B1G", r"Valoare[a]?\s*ad[ăa]ugat[ăa]\s*brut[ăa]"),
    ("D21-D31", r"Impozite\s*nete\s*pe\s*produs"),
    ("B1GQ", r"^\s*Produs(?:ul)?\s*Intern\s*Brut\b"),
]

TARGETS = [
    ("2023", "definitive", "semidefinitive", "pib_2023r_def.pdf", "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_2023r_def.pdf"),
    ("2023", "semidefinitive", "provizorii", "pib_2023r_semidef.pdf", "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_2023r_semidef.pdf"),
    ("2024", "semidefinitive", "provizorii", "pib_2024r_semidef.pdf", "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_2024r_semidef.pdf"),
    ("2025", "semidefinitive", "provizorii", "pib_2025r_semidef.pdf", "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_2025r_semidef.pdf"),
]


def sha256_file(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def num_ro(s: str) -> str:
    s = s.strip().replace("\xa0", "").replace(" ", "").replace("−", "-")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return f"{float(s):.1f}"
    except ValueError:
        return ""


def parse_annual_pdf(yr: str, ed_cur: str, ed_prev: str, fname: str, url: str) -> list[dict]:
    path = os.path.join(ORIG_DIR, fname)
    if not os.path.exists(path):
        print(f"MISSING local PDF: {path}")
        return []
    r = subprocess.run([PDF_BIN, path, "--pages"], capture_output=True, text=True)
    text = r.stdout
    digest = sha256_file(path)

    # Extract publication date if present
    pub_date = ""
    m_d = re.search(r"(\d{1,2}\s+(?:ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie)\s+20\d{2})", text, re.I)
    if m_d:
        pub_date = m_d.group(1)

    # Tabel 1 nominal GDP
    nom_prev, nom_cur = "", ""
    m_nom = re.search(r"Milioane\s+lei\s+pre[ţțt]uri\s+curente\s+([\d.,]+)\s+([\d.,]+)", text, re.I)
    if m_nom:
        nom_prev = num_ro(m_nom.group(1))
        nom_cur = num_ro(m_nom.group(2))

    # Extract Tabel 2 page chunk (handles split heading across page 2 -> page 3)
    pages = text.split("<<<PAGE_")
    t2_text = ""
    t2_page = ""
    for pch in pages[1:]:
        pnum, _, body = pch.partition(">>>\n")
        if "Agricultur" in body and "Valoarea adăugată brută" in body and "Impozite nete" in body:
            t2_text = body
            t2_page = pnum
            break
    if not t2_text:
        print(f"  Could not locate Tabel 2 in {fname}")
        return []

    # Collapse wrapped multi-line rows in Tabel 2
    start_idx = t2_text.lower().find("agricultur")
    end_idx = t2_text.lower().find("tabel 2", start_idx)
    if end_idx == -1:
        end_idx = t2_text.lower().find("categorii de utiliz", start_idx)
    block = t2_text[start_idx:end_idx if end_idx != -1 else len(t2_text)]
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in block.splitlines() if ln.strip()]

    # Join lines belonging to the same row until 4 numbers appear at the end
    merged_lines = []
    buf = ""
    num4_re = re.compile(r"(\d{2,3},\d)\s+(\d{2,3},\d)\s+(\d{2,3},\d)\s+(\d{2,3},\d)\s*$")
    for ln in lines:
        if any(skip in ln.lower() for skip in ("date semidef", "date proviz", "date def", "dinamic", "deflator", "în %")):
            continue
        buf = (buf + " " + ln).strip() if buf else ln
        if num4_re.search(buf):
            merged_lines.append(buf)
            buf = ""

    rows = []
    for ml in merged_lines:
        m4 = num4_re.search(ml)
        if not m4:
            continue
        label_part = ml[:m4.start()].strip()
        v_prev, v_cur, d_prev, d_cur = [num_ro(x) for x in m4.groups()]
        matched_code = None
        for code, pat in SECTOR_PATTERNS:
            if re.search(pat, label_part, re.I):
                matched_code = code
                break
        if not matched_code:
            continue
        # Record both editions (comparative previous + current)
        for ed_name, vol_v, defl_v, nom_v in [
            (ed_prev, v_prev, d_prev, nom_prev if matched_code == "B1GQ" else ""),
            (ed_cur, v_cur, d_cur, nom_cur if matched_code == "B1GQ" else ""),
        ]:
            rows.append({
                "an": yr,
                "editie": ed_name,
                "comunicat_sursa": fname,
                "data_publicare_detectata": pub_date,
                "cod_CAEN_agregat": matched_code,
                "denumire_sursa": label_part[:90],
                "preturi_curente_milioane_RON": nom_v,
                "indice_volum_pct_sursa": vol_v,
                "indice_pret_pct_sursa": defl_v,
                "pagina_pdf": t2_page,
                "url": url,
                "sha256": digest,
            })
    print(f"  {fname}: extracted {len(rows)} rows (unique codes={len(set(r['cod_CAEN_agregat'] for r in rows))}, nom_PIB={nom_cur})")
    return rows


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    all_rows = []
    for yr, ed_cur, ed_prev, fname, url in TARGETS:
        all_rows.extend(parse_annual_pdf(yr, ed_cur, ed_prev, fname, url))

    out_csv = os.path.join(OUT_DIR, "02_INS_vintages_anuale_2023_2025_recuperate.csv")
    if all_rows:
        with open(out_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(all_rows)
        print(f"Saved {out_csv}: {len(all_rows)} rows")


if __name__ == "__main__":
    main()
