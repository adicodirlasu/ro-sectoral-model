#!/usr/bin/env python3
"""
Step 2: Probe & fetch missing INS GDP/GVA vintages from insse.ro / Wayback:
  - 2016-Q1 Provizoriu (2) (published 08.07.2016)
  - 4 annual PDFs marked numar_tabele_validate=0 in Acoperire_PIB_VAB_vintages.csv
  - INS Flash Semnal (T+45) releases 2015-Q1..2026-Q3
  - OECD SDMX API check for Revisions / QNA database coverage for Romania (ROU)
"""

import csv
import hashlib
import json
import os
import re
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
OUT_DIR = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "02_INS_vintages_si_OECD",
)
RAW_VINT_DIR = os.path.join(
    BASE_DRIVE, "date_suplimentare_completare_2026-12-28", "raw_surse", "ins_vintages"
)
RAW_SEM_DIR = os.path.join(
    BASE_DRIVE, "date_suplimentare_completare_2026-12-28", "raw_surse", "ins_semnal"
)
PDF_BIN = (
    "/Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/"
    "Professional/AI/Sectoral Model/reference_pipeline/data_completion/pdf_extract"
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ro-RO,ro;q=0.9,en;q=0.8",
}

CTX = ssl.create_default_context()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch_url(url: str, timeout: int = 20) -> tuple[int, bytes, str]:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            return resp.getcode(), resp.read(), resp.geturl()
    except urllib.error.HTTPError as e:
        return e.code, b"", url
    except Exception as e:
        return -1, str(e).encode("utf-8", errors="replace"), url


def is_pdf(b: bytes) -> bool:
    return b[:5] == b"%PDF-"


def extract_pdf_text(pdf_path: str) -> str:
    r = subprocess.run([PDF_BIN, pdf_path, "--pages"], capture_output=True, text=True)
    if r.returncode != 0:
        return ""
    return r.stdout


def parse_ro_num(s: str) -> str:
    s = s.strip().replace("\xa0", "").replace(" ", "")
    if not s or s in {"-", "–", "—", ":", ".."}:
        return ""
    # Romanian format: 12.345,6 or 12345,6 or 104,2
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    s = s.replace("−", "-")
    try:
        return f"{float(s):.1f}" if "." in s else str(int(float(s)))
    except ValueError:
        try:
            return str(float(s))
        except ValueError:
            return ""


def parse_ins_sectoral_text(text: str, meta: dict) -> list[dict]:
    """Extract standard A10 + B1G + D21-D31 + B1GQ rows from INS quarterly press release PDF text."""
    rows = []
    pages = text.split("<<<PAGE_")
    patterns = [
        ("A", r"Agricultur[ăa],?\s*silvicultur[ăa]\s*[şșs]i\s*pescuit"),
        ("B-E", r"^\s*Industrie\b"),
        ("F", r"^\s*Construc[ţțt]ii\b"),
        ("G-I", r"Comer[ţțt]\s*cu\s*ridicata"),
        ("J", r"Informa[ţțt]ii\s*[şșs]i\s*comunica[ţțt]ii"),
        ("K", r"Intermedieri\s*financiare"),
        ("L", r"Tranzac[ţțt]ii\s*imobiliare"),
        ("M-N", r"Activit[ăa][ţțt]i\s*profesionale"),
        ("O-Q", r"Administra[ţțt]ie\s*public[ăa]"),
        ("R-U", r"Activit[ăa][ţțt]i\s*de\s*spectacole"),
        ("B1G", r"Valoare[a]?\s*ad[ăa]ugat[ăa]\s*brut[ăa]"),
        ("D21-D31", r"Impozite\s*nete\s*pe\s*produs"),
        ("DISC", r"Discrepan[ţțt][ăa]\s*statistic[ăa]"),
        ("B1GQ", r"^\s*Produs(?:ul)?\s*Intern\s*Brut\b"),
    ]
    num_tok = re.compile(r"[-−]?\d{1,3}(?:[.\s\xa0]\d{3})*,\d+|[-−]?\d+,\d+|[-−]?\d+(?:\.\d+)?")
    for pchunk in pages[1:]:
        pnum_str, _, body = pchunk.partition(">>>\n")
        try:
            pnum = int(pnum_str)
        except ValueError:
            pnum = 0
        low = body.lower()
        if "resurs" not in low and "categorie" not in low and "valoare" not in low:
            continue
        if "brut" in low and ("neajustat" in low or "serie brută" in low or "serii brute" in low or "date brute" in low):
            adj = "NSA"
        elif "ajustat" in low and "sezonier" in low:
            adj = "SA"
        else:
            adj = ""
        if not adj:
            continue
        lines = body.splitlines()
        page_rows = []
        seen_codes = set()
        for line in lines:
            for code, pat in patterns:
                if code in seen_codes:
                    continue
                if re.search(pat, line, flags=re.IGNORECASE):
                    nums = num_tok.findall(line)
                    # Filter out footnote marker like "1)"
                    nums = [n for n in nums if n != "1" or len(nums) > 3]
                    if len(nums) >= 3:
                        cp = parse_ro_num(nums[-3])
                        vol = parse_ro_num(nums[-2])
                        prc = parse_ro_num(nums[-1])
                        page_rows.append({
                            **meta,
                            "ajustare": adj,
                            "cod_CAEN_agregat": code,
                            "denumire_sursa": re.sub(r"\s+", " ", line).strip()[:100],
                            "preturi_curente_milioane_RON": cp,
                            "indice_volum_pct_sursa": vol,
                            "indice_pret_pct_sursa": prc,
                            "pagina_pdf": str(pnum),
                        })
                        seen_codes.add(code)
                    elif code == "DISC" and len(nums) >= 1:
                        page_rows.append({
                            **meta,
                            "ajustare": adj,
                            "cod_CAEN_agregat": code,
                            "denumire_sursa": re.sub(r"\s+", " ", line).strip()[:100],
                            "preturi_curente_milioane_RON": parse_ro_num(nums[0]),
                            "indice_volum_pct_sursa": "",
                            "indice_pret_pct_sursa": "",
                            "pagina_pdf": str(pnum),
                        })
                        seen_codes.add(code)
                    break
        if len(seen_codes) >= 10:
            rows.extend(page_rows)
    return rows


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RAW_VINT_DIR, exist_ok=True)
    os.makedirs(RAW_SEM_DIR, exist_ok=True)

    probe_log = []

    # 1. Check 2016-Q1 P2
    print("=== 1. Searching INS 2016-Q1 Provizoriu (2) ===")
    p2_candidates = [
        "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_tr1r2016_2.pdf",
        "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_tr1r2016_2_0.pdf",
        "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_tr1r2016_2_1.pdf",
        "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_trim1r2016_2.pdf",
        "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_trim1r2016_2_0.pdf",
        "https://insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_tr1r2016_2.PDF",
        "https://insse.ro/cms/sites/default/files/com_presa/anexa_date/pib_tr1r2016_2.xls",
        "https://insse.ro/cms/sites/default/files/com_presa/anexa_date/pib_tr1r2016_2.xlsx",
        "https://insse.ro/cms/sites/default/files/com_presa/anexa_date/pib_trim1r2016_2.xls",
        "https://insse.ro/cms/sites/default/files/com_presa/anexa_date/pib_trim1r2016_2.xlsx",
    ]
    found_2016 = None
    for url in p2_candidates:
        code, data, final_url = fetch_url(url, timeout=15)
        ok_bin = code == 200 and (is_pdf(data) or data[:4] in (b"PK\x03\x04", b"\xd0\xcf\x11\xe0"))
        print(f"  [{code}] len={len(data)} bin={ok_bin} {url}")
        probe_log.append({"item": "2016-Q1_P2", "url": url, "http_status": code, "size": len(data), "valid_binary": ok_bin})
        if ok_bin and found_2016 is None:
            found_2016 = (final_url, data, os.path.basename(urllib.parse.urlparse(url).path))
            out_f = os.path.join(RAW_VINT_DIR, found_2016[2])
            with open(out_f, "wb") as f:
                f.write(data)
            print(f"  -> SAVED {out_f} sha256={sha256_bytes(data)}")

    # Also query INS press release page / Wayback CDX if not found directly
    if found_2016 is None:
        print("  Checking Wayback CDX for 2016-Q1 P2...")
        cdx_urls = [
            "https://web.archive.org/cdx/search/cdx?url=insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_tr*2016*&output=json&limit=50",
            "https://web.archive.org/cdx/search/cdx?url=insse.ro/cms/sites/default/files/com_presa/com_pdf/pib_trim*2016*&output=json&limit=50",
        ]
        for cu in cdx_urls:
            code, data, _ = fetch_url(cu, timeout=25)
            print(f"  CDX [{code}] len={len(data)} {cu}")
            if code == 200 and data:
                txt = data.decode("utf-8", errors="replace")[:1500]
                print("   ", txt[:600])

    # 2. Check INS comunicate listing for 2016-07-08 and 2023-2025 annual PDFs
    print("\n=== 2. Checking INS press release archive pages ===")
    ins_pages = [
        ("ins_2016_07", "https://insse.ro/cms/ro/comunicate-de-presa-view?field_domain_value=All&created_1=01.07.2016&created=15.07.2016"),
        ("ins_2023_def_search", "https://insse.ro/cms/ro/tags/pib?page=0"),
        ("ins_2023_def_p1", "https://insse.ro/cms/ro/tags/pib?page=1"),
    ]
    for label, url in ins_pages:
        code, data, _ = fetch_url(url, timeout=20)
        print(f"  [{code}] len={len(data)} {label}: {url}")
        if code == 200:
            html = data.decode("utf-8", errors="replace")
            matches = sorted(set(re.findall(r'[^"\']+pib[^"\']*\.(?:pdf|xls|xlsx)', html, flags=re.IGNORECASE)))
            for m in matches[:25]:
                print("    LINK:", m)
            if matches:
                with open(os.path.join(RAW_VINT_DIR, f"{label}.html"), "wb") as f:
                    f.write(data)

    # 3. Check local annual PDFs that had 0 validated tables
    print("\n=== 3. Checking 4 annual PDFs with 0 validated tables ===")
    annual_targets = [
        ("2023", "definitive", "pib_2023r_def.pdf"),
        ("2023", "semidefinitive", "pib_2023r_semidef.pdf"),
        ("2024", "semidefinitive", "pib_2024r_semidef.pdf"),
        ("2025", "semidefinitive", "pib_2025r_semidef.pdf"),
    ]
    for yr, ed, fname in annual_targets:
        local_orig = os.path.join(BASE_DRIVE, "INS_vintages_originale", fname)
        local_copy = os.path.join(BASE_DRIVE, "INS_vintages_copii_publice", fname)
        found_local = None
        for lp in (local_orig, local_copy):
            if os.path.exists(lp):
                found_local = lp
                break
        if found_local:
            print(f"  LOCAL EXISTS: {found_local} ({os.path.getsize(found_local)} bytes)")
            txt = extract_pdf_text(found_local)
            out_txt = os.path.join(OUT_DIR, f"_debug_{fname}.txt")
            with open(out_txt, "w", encoding="utf-8") as tf:
                tf.write(txt[:8000])
            print(f"    Extracted {len(txt)} chars -> {out_txt}")
        else:
            # Try downloading variants
            for variant in [fname, fname.replace(".pdf", "_0.pdf"), fname.replace(".pdf", "_1.pdf")]:
                u = f"https://insse.ro/cms/sites/default/files/com_presa/com_pdf/{variant}"
                code, data, _ = fetch_url(u, timeout=15)
                print(f"  DL [{code}] len={len(data)} pdf={is_pdf(data)} {u}")
                if code == 200 and is_pdf(data):
                    sp = os.path.join(RAW_VINT_DIR, variant)
                    with open(sp, "wb") as f:
                        f.write(data)
                    txt = extract_pdf_text(sp)
                    print(f"    SAVED & EXTRACTED {len(txt)} chars")
                    break

    # 4. Probe INS Flash Semnal (T+45) releases 2015-Q1..2026-Q3
    print("\n=== 4. Fetching INS Semnal (T+45) releases 2015-Q1..2026-Q3 ===")
    semnal_rows = []
    for yr in range(2015, 2027):
        for q in range(1, 5):
            if yr == 2026 and q == 4:
                continue
            period = f"{yr}-Q{q}"
            # Check if already in Drive
            drive_existing = os.path.join(BASE_DRIVE, "INS_vintages", f"{period}_semnal_pib_tr{q}r{yr}.pdf")
            if os.path.exists(drive_existing):
                txt = extract_pdf_text(drive_existing)
                semnal_rows.append({"perioada": period, "sursa": "DRIVE_EXISTENT", "fisier": os.path.basename(drive_existing), "url": "", "sha256": sha256_bytes(open(drive_existing, "rb").read()), "text_len": len(txt), "pdf_path": drive_existing})
                continue
            found = False
            for tpl in [f"pib_tr{q}r{yr}.pdf", f"pib_tr{q}r{yr}_0.pdf", f"pib_trim{q}r{yr}.pdf", f"pib_trim{q}r{yr}_0.pdf", f"pib_tr{q}r{yr}_s.pdf", f"pib_tr{q}r{yr}_semnal.pdf"]:
                u = f"https://insse.ro/cms/sites/default/files/com_presa/com_pdf/{tpl}"
                code, data, _ = fetch_url(u, timeout=12)
                if code == 200 and is_pdf(data):
                    sp = os.path.join(RAW_SEM_DIR, f"{period}_semnal_{tpl}")
                    with open(sp, "wb") as f:
                        f.write(data)
                    txt = extract_pdf_text(sp)
                    semnal_rows.append({"perioada": period, "sursa": "OFICIAL_INS_DESCARCAT", "fisier": os.path.basename(sp), "url": u, "sha256": sha256_bytes(data), "text_len": len(txt), "pdf_path": sp})
                    print(f"  [OK] {period} -> {tpl} ({len(data)} B, {len(txt)} chars)")
                    found = True
                    break
            if not found:
                print(f"  [MISS] {period}")
                semnal_rows.append({"perioada": period, "sursa": "INDISPONIBIL_VARIANTA_URL", "fisier": "", "url": "", "sha256": "", "text_len": 0, "pdf_path": ""})

    # Parse headline growth rates from semnal PDFs
    parsed_semnal = []
    for r in semnal_rows:
        pdate = ""
        yoy_nsa = ""
        yoy_sa = ""
        qoq_sa = ""
        snippet = ""
        if r["pdf_path"] and os.path.exists(r["pdf_path"]):
            txt = extract_pdf_text(r["pdf_path"])
            m_dt = re.search(r"(\d{1,2}\s+(?:ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie)\s+20\d{2})", txt, re.IGNORECASE)
            if m_dt:
                pdate = m_dt.group(1)
            m_qoq = re.search(r"(?:fa[ţțt][ăa]\s+de\s+trimestrul\s+(?:anterior|precedent)|comparativ\s+cu\s+trimestrul\s+(?:anterior|precedent))[^%]{0,120}?([+-−]?\d+[.,]\d+)\s*%", txt, re.IGNORECASE)
            if m_qoq:
                qoq_sa = parse_ro_num(m_qoq.group(1))
            # Check explicit decrease/increase wording
            for m in re.finditer(r"((?:mai\s+mare|mai\s+mic|crescut|sc[ăa]zut|r[ăa]mas\s+neschimbat)[^.]{0,140}?\d+[.,]\d+\s*%)", txt, re.IGNORECASE):
                s_clean = re.sub(r"\s+", " ", m.group(1))
                if "brut" in s_clean.lower() and not yoy_nsa:
                    m_v = re.search(r"(\d+[.,]\d+)\s*%", s_clean)
                    if m_v:
                        sign = "-" if any(w in s_clean.lower() for w in ("mai mic", "scăzut", "scazut")) else ""
                        yoy_nsa = sign + parse_ro_num(m_v.group(1))
                if "sezonier" in s_clean.lower() and not yoy_sa:
                    m_v = re.search(r"(\d+[.,]\d+)\s*%", s_clean)
                    if m_v:
                        sign = "-" if any(w in s_clean.lower() for w in ("mai mic", "scăzut", "scazut")) else ""
                        yoy_sa = sign + parse_ro_num(m_v.group(1))
            snippet = re.sub(r"\s+", " ", txt[:450])
        parsed_semnal.append({
            "perioada": r["perioada"],
            "data_publicare_extrasa": pdate,
            "PIB_QoQ_SA_pct_extras": qoq_sa,
            "PIB_YoY_NSA_pct_extras": yoy_nsa,
            "PIB_YoY_SA_pct_extras": yoy_sa,
            "sursa_status": r["sursa"],
            "fisier": r["fisier"],
            "url": r["url"],
            "sha256": r["sha256"],
            "fragment_verificare": snippet[:220],
        })

    sem_csv = os.path.join(OUT_DIR, "02_INS_PIB_semnal_T45_2015_2026.csv")
    with open(sem_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(parsed_semnal[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(parsed_semnal)
    print(f"Saved {sem_csv}: {sum(1 for x in parsed_semnal if x['fisier'])}/{len(parsed_semnal)} PDFs present")

    # 5. OECD SDMX Revisions / QNA API Check
    print("\n=== 5. Checking OECD SDMX API for Revisions / ROU ===")
    oecd_rows = []
    df_url = "https://sdmx.oecd.org/public/rest/dataflow/all/all/latest"
    code, data, _ = fetch_url(df_url, timeout=35)
    print(f"  OECD dataflows [{code}] len={len(data)}")
    if code == 200 and data:
        txt = data.decode("utf-8", errors="replace")
        matches = re.findall(r'dataflow[^>]*id="([^"]*(?:REV|QNA|MEI|NAAG)[^"]*)"[^>]*>.*?<common:Name[^>]*xml:lang="en"[^>]*>([^<]+)</common:Name>', txt, flags=re.IGNORECASE | re.DOTALL)
        for did, dname in matches[:40]:
            if any(k in (did + dname).lower() for k in ("revis", "original", "qna", "vintage")):
                print(f"    {did}: {dname}")
                oecd_rows.append({"dataflow_id": did, "nume": dname, "test_ROU_http": "", "observatii_ROU": "", "url": df_url})
        # Specifically test common revision/QNA dataflows for ROU
        test_urls = [
            ("MEI_REV_check", "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI/ROU.......?startPeriod=2020-01&format=csvfile"),
            ("QNA_ROU_check", "https://sdmx.oecd.org/public/rest/data/OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA_EXPENDITURE_GROWTH_OECD/Q..ROU.S1..B1GQ......?startPeriod=2020-Q1&format=csvfile"),
            ("REV_NA_check", "https://sdmx.oecd.org/public/rest/data/OECD.SDD.NAD,DSD_REV_NA@DF_REV_NA/Q..ROU...?startPeriod=2020-Q1&format=csvfile"),
            ("REV_MEI_check", "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_REV_MEI@DF_REV_MEI/Q..ROU...?startPeriod=2020-Q1&format=csvfile"),
        ]
        for label, tu in test_urls:
            c2, d2, _ = fetch_url(tu, timeout=25)
            nlines = len(d2.splitlines()) if c2 == 200 else 0
            print(f"  TEST {label}: HTTP {c2}, lines={nlines}")
            oecd_rows.append({"dataflow_id": label, "nume": f"Direct ROU API probe", "test_ROU_http": str(c2), "observatii_ROU": str(max(0, nlines - 1)), "url": tu})
    else:
        oecd_rows.append({"dataflow_id": "ALL", "nume": "dataflow catalog", "test_ROU_http": str(code), "observatii_ROU": "0", "url": df_url})

    oecd_csv = os.path.join(OUT_DIR, "02_verificare_OECD_revisions_API.csv")
    with open(oecd_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["dataflow_id", "nume", "test_ROU_http", "observatii_ROU", "url"], lineterminator="\n")
        w.writeheader()
        w.writerows(oecd_rows)

    with open(os.path.join(OUT_DIR, "_probe_log.json"), "w", encoding="utf-8") as pf:
        json.dump({"timestamp": datetime.now(ZoneInfo("Europe/Bucharest")).isoformat(), "probe_2016": probe_log}, pf, indent=2)
    print("\nDONE Step 2 probe.")


if __name__ == "__main__":
    main()
