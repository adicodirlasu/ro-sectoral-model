#!/usr/bin/env python3
"""
Step 4: Re-parse all 128 local JRC MARS Bulletin PDFs in
  Date sectoare/JRC_MARS_Oficiul_Publicatiilor/
using native macOS PDFKit (pdf_extract), fixing TWO root causes of missing rows:
  1. Side-by-side dual crop tables on the same line (common in 2016 PDFs, e.g. 2016-04-26, 2016-06-20)
  2. Header-aware column order mapping (2016: prev_yr | fcst | 5yr_avg; 2017+: 5yr_avg | prev_yr | fcst)
  3. Spaced country label "R O" (common in 2026 PDFs)
Also checks EU Publications Office Cellar SPARQL for any December 2026 MARS bulletin.

Merges non-destructively with existing Prognoze_randament_agricol_RO_t_ha_20261227_234307.csv
and validates numeric consistency (% vs 5-yr avg and % vs prev yr).
"""

import csv
import json
import os
import re
import ssl
import subprocess
import urllib.request

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
MARS_DIR = os.path.join(BASE_DRIVE, "JRC_MARS_Oficiul_Publicatiilor")
OUT_DIR = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "04_JRC_MARS_completare",
)
PDF_BIN = (
    "/Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/"
    "Professional/AI/Sectoral Model/reference_pipeline/data_completion/pdf_extract"
)

CROP_MAP = [
    ("barley_spring", r"spring\s+barley"),
    ("barley_winter", r"winter\s+barley"),
    ("barley_total", r"total\s+barley"),
    ("wheat_soft", r"soft\s+wheat"),
    ("wheat_durum", r"durum\s+wheat"),
    ("wheat_total", r"total\s+wheat"),
    ("maize_grain", r"grain\s+maize"),
    ("rapeseed", r"rape\s+and\s+turnip\s+rape|rapeseed"),
    ("sunflower", r"sunflower"),
    ("soybean", r"soya\s*beans?|soybeans?"),
    ("sugar_beet", r"sugar\s+beet"),
    ("potatoes", r"potatoes"),
    ("rye", r"\brye\b"),
    ("triticale", r"\btriticale\b"),
    ("oats", r"\boats\b"),
]

# Matches either a yield number (e.g. 3.82 or 3,82) or missing dash
CELL_RE = re.compile(r"(?:[+±–−-]\s*\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?|[–−-])")


def to_float(tok: str):
    t = tok.strip().replace(" ", "").replace(",", ".").replace("–", "-").replace("−", "-").replace("±", "")
    if t in ("", "-", "n.a.", "na"):
        return None
    try:
        return float(t)
    except ValueError:
        return None


def detect_crops_in_page_header(lines: list[str], ro_idx: int) -> tuple[list[tuple[str, str]], list[str]]:
    """Find crop names and column layout near the table above ro_idx."""
    # Look backwards up to 45 lines for the nearest table heading line(s)
    header_slice = lines[max(0, ro_idx - 48):ro_idx]
    header_text = "\n".join(header_slice)

    # Find last occurrence(s) of crop names on lines containing "t/ha" or near "RO"
    crop_lines = []
    for i in range(len(header_slice) - 1, -1, -1):
        ln = header_slice[i]
        low = ln.lower()
        found_on_line = []
        for canon, pat in CROP_MAP:
            for m in re.finditer(pat, low):
                found_on_line.append((m.start(), canon, m.group(0)))
        if found_on_line:
            found_on_line.sort(key=lambda x: x[0])
            # Deduplicate overlapping e.g. wheat_total vs soft wheat
            cleaned = []
            used_pos = set()
            for pos, canon, raw in found_on_line:
                if any(abs(pos - up) < 4 for up in used_pos):
                    continue
                cleaned.append((canon, raw))
                used_pos.add(pos)
            # Filter out narrative sentences (crop header lines are short or contain t/ha or 20xx)
            if len(ln) < 130 or "t/ha" in low or "yield" in low or "avg" in low:
                crop_lines.append((i, cleaned, ln))
                if len(crop_lines) >= 2:
                    break

    crops = []
    if crop_lines:
        # Take the closest line to RO that looks like a crop header
        _, crops, _ = crop_lines[0]

    # Detect column order: 2016 uses [prev_yr, fcst, 5yr_avg, %prev, %5yr]
    # 2017+ uses [5yr_avg, prev_yr, fcst, %5yr, %prev] (optionally + diff vs prev forecast)
    low_hdr = header_text.lower()
    # Look specifically at the last "avg" / "20xx" column line
    col_order = "5yr_prev_fcst"
    for ln in reversed(header_slice[-15:]):
        ll = ln.lower()
        if ("avg" in ll or "5yrs" in ll or "5-yr" in ll) and re.search(r"20\d{2}", ll):
            avg_pos = ll.find("avg")
            if avg_pos == -1:
                avg_pos = ll.find("5y")
            yr_matches = list(re.finditer(r"20\d{2}", ll))
            if yr_matches and avg_pos != -1:
                # If avg appears AFTER the second year token, it's [prev_yr, fcst, 5yr_avg]
                if len(yr_matches) >= 2 and avg_pos > yr_matches[1].start():
                    col_order = "prev_fcst_5yr"
                elif avg_pos < yr_matches[0].start():
                    col_order = "5yr_prev_fcst"
                break

    return crops, col_order


def parse_block_5(tokens: list[str], col_order: str, crop_canon: str):
    """Parse one 5-or-6-token crop block for RO into dict or None."""
    if len(tokens) < 4:
        return None
    vals = [to_float(t) for t in tokens]
    if col_order == "prev_fcst_5yr":
        # [prev_yr, fcst, 5yr_avg, pct_vs_prev, pct_vs_5yr]
        prev_y, fcst, avg5 = vals[0], vals[1], vals[2]
        pct_prev = vals[3] if len(vals) > 3 else None
        pct_avg = vals[4] if len(vals) > 4 else None
    else:
        # [5yr_avg, prev_yr, fcst, pct_vs_5yr, pct_vs_prev]
        avg5, prev_y, fcst = vals[0], vals[1], vals[2]
        pct_avg = vals[3] if len(vals) > 3 else None
        pct_prev = vals[4] if len(vals) > 4 else None

    if fcst is None:
        return None
    # Plausibility bounds (t/ha)
    max_y = 95.0 if crop_canon in ("sugar_beet", "potatoes") else 12.0
    min_y = 0.4
    if not (min_y <= fcst <= max_y):
        return None
    # Cross-check pct consistency if avg5 or prev_y present
    if prev_y is not None and prev_y > 0 and pct_prev is not None:
        calc_p = (fcst - prev_y) / prev_y * 100.0
        if abs(calc_p - pct_prev) > 3.5:
            return None
    if avg5 is not None and avg5 > 0 and pct_avg is not None:
        calc_a = (fcst - avg5) / avg5 * 100.0
        if abs(calc_a - pct_avg) > 3.5:
            return None
    return {
        "prognoza_t_ha": round(fcst, 2),
        "medie_5_ani_t_ha": round(avg5, 2) if avg5 is not None else "",
        "an_precedent_t_ha": round(prev_y, 2) if prev_y is not None else "",
        "diferenta_pct_vs_an_precedent": round(pct_prev, 1) if pct_prev is not None else "",
        "diferenta_pct_vs_medie": round(pct_avg, 1) if pct_avg is not None else "",
    }


def extract_ro_rows_from_pdf(pdf_path: str, cellar_id: str, pub_date: str, url_pdf: str) -> list[dict]:
    r = subprocess.run([PDF_BIN, pdf_path, "--pages"], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout:
        return []
    harvest_year = pub_date[:4]
    found = []
    seen = set()

    pages = r.stdout.split("<<<PAGE_")
    for pchunk in pages[1:]:
        pnum_str, _, body = pchunk.partition(">>>\n")
        try:
            pnum = int(pnum_str)
        except ValueError:
            continue
        lines = body.splitlines()
        for idx, line in enumerate(lines):
            m_ro = re.match(r"^\s*(?:RO|R\s+O)\s+(.+)$", line)
            if not m_ro:
                continue
            rest = m_ro.group(1).strip()
            # Ensure it looks like a numeric table row (has digits and/or dashes)
            if not re.search(r"\d[.,]\d", rest):
                continue
            tokens = CELL_RE.findall(rest)
            if len(tokens) < 4:
                continue
            crops, col_order = detect_crops_in_page_header(lines, idx)
            if not crops:
                continue

            # Split tokens into blocks of 5 (or 6 if diff vs prev forecast column exists)
            n_crops = len(crops)
            blocks = []
            if n_crops == 1:
                blocks = [tokens[:6]]
            elif n_crops == 2:
                if len(tokens) >= 10:
                    # Try 5+5 or 6+6
                    if len(tokens) >= 12:
                        blocks = [tokens[:6], tokens[6:12]]
                    else:
                        blocks = [tokens[:5], tokens[5:10]]
                elif len(tokens) >= 5:
                    # Second block might be all dashes "- - - - -"
                    blocks = [tokens[:5]]
            else:
                step = 6 if len(tokens) >= n_crops * 6 else 5
                for k in range(n_crops):
                    sub = tokens[k * step:(k + 1) * step]
                    if len(sub) >= 4:
                        blocks.append(sub)

            for (canon, raw_crop), blk in zip(crops, blocks):
                parsed = parse_block_5(blk, col_order, canon)
                if parsed is None:
                    continue
                key = (pub_date, canon)
                if key in seen:
                    continue
                seen.add(key)
                found.append({
                    "data_publicare": pub_date,
                    "an_recolta": harvest_year,
                    "cultura": canon,
                    "cultura_sursa": raw_crop,
                    **parsed,
                    "pagina_pdf": str(pnum),
                    "rand_sursa": re.sub(r"\s+", " ", line).strip()[:180],
                    "metoda": f"PDFKit_header_aware_{col_order}",
                    "cellar_id": cellar_id,
                    "url_pdf": url_pdf,
                })
    return found


def check_cellar_dec_2026() -> list[dict]:
    """Query EU Publications Office Cellar SPARQL for any Dec 2026 JRC MARS bulletin."""
    sparql = """
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT ?work ?title ?date WHERE {
      ?work cdm:work_has_expression ?expr .
      ?expr cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> .
      ?expr cdm:expression_title ?title .
      ?work cdm:work_date_document ?date .
      FILTER (CONTAINS(LCASE(STR(?title)), "mars bulletin") && ?date >= "2026-10-01"^^xsd:date)
    } ORDER BY DESC(?date) LIMIT 10
    """
    import urllib.parse
    url = "https://publications.europa.eu/webapi/rdf/sparql?query=" + urllib.parse.quote(sparql) + "&format=application/json"
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/sparql-results+json"})
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
            obj = json.loads(resp.read().decode("utf-8", errors="replace"))
            return obj.get("results", {}).get("bindings", [])
    except Exception as e:
        print(f"  Cellar SPARQL check error: {e}")
        return []


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)

    # Load existing CSV
    existing_csv = os.path.join(MARS_DIR, "Prognoze_randament_agricol_RO_t_ha_20261227_234307.csv")
    existing_rows = []
    existing_keys = set()
    fieldnames = None
    with open(existing_csv, "r", encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        fieldnames = r.fieldnames
        for row in r:
            existing_rows.append(row)
            existing_keys.add((row["data_publicare"], row["cultura"]))
    print(f"Loaded existing MARS rows: {len(existing_rows)} ({len(existing_keys)} unique date×crop)")

    # Load catalog
    cat_csv = os.path.join(MARS_DIR, "Acoperire_editii_si_tabele_20261227_234307.csv")
    catalog = []
    with open(cat_csv, "r", encoding="utf-8-sig", newline="") as f:
        catalog = list(csv.DictReader(f))

    # Re-parse all PDFs with missing/low counts (and all PDFs to be thorough)
    new_rows = []
    audit_rows = []
    for entry in catalog:
        cid = entry["cellar_id"]
        pub = entry["data_publicare"]
        url_pdf = entry["url_pdf"]
        old_n = int(entry["observatii_RO"] or 0)
        pdf_path = os.path.join(MARS_DIR, f"MARS_{cid}.pdf")
        if not os.path.exists(pdf_path):
            audit_rows.append({"cellar_id": cid, "data_publicare": pub, "vechi_obs_RO": old_n, "noi_gasite": 0, "adaugate_unice": 0, "nota": "PDF_lipsa"})
            continue
        # Focus re-extraction on PDFs with < 9 rows (or spring/summer 2016-2026)
        extracted = extract_ro_rows_from_pdf(pdf_path, cid, pub, url_pdf)
        added = 0
        for row in extracted:
            k = (row["data_publicare"], row["cultura"])
            if k not in existing_keys:
                existing_keys.add(k)
                new_rows.append(row)
                added += 1
        if added > 0:
            print(f"  [+{added:2d}] {pub} (old={old_n}, pdfkit_found={len(extracted)}) crops={[x['cultura'] for x in extracted]}")
        audit_rows.append({
            "cellar_id": cid,
            "data_publicare": pub,
            "vechi_obs_RO": old_n,
            "noi_gasite": len(extracted),
            "adaugate_unice": added,
            "nota": "recuperat_nou" if added > 0 else ("fara_tabel_randament" if old_n == 0 and len(extracted) == 0 else "acoperit_existent"),
        })

    # Merge & sort
    combined = existing_rows + new_rows
    combined.sort(key=lambda r: (r["data_publicare"], r["cultura"]))

    out_csv = os.path.join(OUT_DIR, "04_Prognoze_randament_agricol_RO_t_ha_COMPLETAT.csv")
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        w.writerows(combined)

    audit_csv = os.path.join(OUT_DIR, "04_audit_editii_MARS.csv")
    with open(audit_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(audit_rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(audit_rows)

    print("\n=== Checking EU Publications Office Cellar for Dec 2026 MARS Bulletin ===")
    dec_hits = check_cellar_dec_2026()
    for h in dec_hits:
        print(" ", h.get("date", {}).get("value"), "|", h.get("title", {}).get("value"), "|", h.get("work", {}).get("value"))
    with open(os.path.join(OUT_DIR, "04_verificare_cellar_dec2026.json"), "w", encoding="utf-8") as f:
        json.dump(dec_hits, f, indent=2, ensure_ascii=False)

    print(f"\nDONE Step 4: existing={len(existing_rows)}, NEWLY_RECOVERED={len(new_rows)}, total_combined={len(combined)}")


if __name__ == "__main__":
    main()
