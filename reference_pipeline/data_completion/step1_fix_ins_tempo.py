#!/usr/bin/env python3
"""
Step 1: Repair the 10 INS TEMPO matrices whose stored CSVs omitted sub-unitary
values written without a leading zero (e.g. '.49' or '-.32').

Reads raw /pivot CSV parts directly from:
  Date sectoare/surse_originale_istoric_2026-12-28/
    surse_originale_istoric_2026-12-28_sectoral_INS_TEMPO_climat_agricultura.zip

Writes repaired CSVs (NON-DESTRUCTIVE) to:
  Date sectoare/date_suplimentare_completare_2026-12-28/01_INS_TEMPO_reparate_subunitare/
"""

import csv
import hashlib
import io
import os
import re
import zipfile
from decimal import Decimal, InvalidOperation

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
ZIP_PATH = os.path.join(
    BASE_DRIVE,
    "surse_originale_istoric_2026-12-28",
    "surse_originale_istoric_2026-12-28_sectoral_INS_TEMPO_climat_agricultura.zip",
)
STORED_DIR = os.path.join(BASE_DRIVE, "INS_TEMPO")
OUT_DIR = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "01_INS_TEMPO_reparate_subunitare",
)

CODES = [
    "AGR202A",
    "CON106I",
    "CON106N",
    "CON111A",
    "CON111D",
    "CON114A",
    "CON114B",
    "IND104O",
    "IND104P",
    "TRN137B",
]

SUBUNIT_RE = re.compile(r"^[+-]?\.\d+(?:[eE][+-]?\d+)?$")
NUM_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_value(raw: str) -> tuple[str, bool, bool]:
    """Return (normalized_str, is_valid_numeric, was_subunit_no_leading_zero)."""
    s = raw.strip()
    if s == "" or s in {":", "-", "..", "*", "c", "x", "n/a", "N/A", "NA", "null"}:
        return "", False, False
    is_sub = bool(SUBUNIT_RE.match(s))
    if not NUM_RE.match(s):
        return "", False, False
    try:
        d = Decimal(s)
    except InvalidOperation:
        return "", False, False
    # Format cleanly without scientific notation if reasonable, strip trailing zeros after dot
    if is_sub:
        if s.startswith("+."):
            norm = "0" + s[1:]
        elif s.startswith("-."):
            norm = "-0" + s[1:]
        else:
            norm = "0" + s
    else:
        norm = s
    # Validate round-trip numerically
    _ = float(d)
    return norm, True, is_sub


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    report_rows = []

    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        all_members = zf.namelist()
        for code in CODES:
            prefix = f"INS_TEMPO/folder_Adrian/{code}.raspunsuri_pivot/"
            parts = sorted(m for m in all_members if m.startswith(prefix) and m.endswith(".csv"))
            if not parts:
                raise RuntimeError(f"No raw pivot parts found for {code}")

            # Load stored keys to verify exact delta
            stored_path = os.path.join(STORED_DIR, f"{code}.csv")
            stored_keys = set()
            stored_count = 0
            stored_header = None
            with open(stored_path, "r", encoding="utf-8-sig", newline="") as sf:
                sr = csv.reader(sf)
                stored_header = [c.strip() for c in next(sr)]
                for row in sr:
                    if not row:
                        continue
                    key = tuple(c.strip() for c in row[:-1])
                    stored_keys.add(key)
                    stored_count += 1

            # Parse raw pivot parts
            seen_keys = set()
            raw_header = None
            repaired_rows = []
            subunit_recovered = 0
            non_sub_extra = 0
            duplicates_dropped = 0
            non_numeric_dropped = 0
            example_sub = ""
            example_row_str = ""

            for part in parts:
                raw_bytes = zf.read(part)
                text = raw_bytes.decode("utf-8-sig", errors="replace")
                reader = csv.reader(io.StringIO(text))
                header = next(reader, None)
                if header is None:
                    continue
                h_clean = [c.strip() for c in header]
                if raw_header is None:
                    raw_header = h_clean
                ncols = len(raw_header)

                for row in reader:
                    if not row or all(c.strip() == "" for c in row):
                        continue
                    if len(row) != ncols:
                        # Defensive handling if a stray comma exists
                        continue
                    key = tuple(c.strip() for c in row[:-1])
                    raw_val = row[-1]
                    norm_val, is_num, is_sub = normalize_value(raw_val)
                    if not is_num:
                        non_numeric_dropped += 1
                        continue
                    if key in seen_keys:
                        duplicates_dropped += 1
                        continue
                    seen_keys.add(key)
                    if key not in stored_keys:
                        if is_sub:
                            subunit_recovered += 1
                            if not example_sub:
                                example_sub = f"{raw_val.strip()} -> {norm_val}"
                                example_row_str = " | ".join(key)
                        else:
                            non_sub_extra += 1
                    repaired_rows.append(list(key) + [norm_val])

            out_path = os.path.join(OUT_DIR, f"{code}_reparat.csv")
            with open(out_path, "w", encoding="utf-8", newline="") as out_f:
                writer = csv.writer(out_f, lineterminator="\n")
                writer.writerow(raw_header)
                writer.writerows(repaired_rows)

            missing_from_raw = len(stored_keys - seen_keys)
            digest = sha256_file(out_path)
            report_rows.append({
                "cod_matrice": code,
                "nr_parti_pivot": len(parts),
                "randuri_stocate_inainte": stored_count,
                "randuri_reparate_dupa": len(repaired_rows),
                "celule_subunitare_recuperate": subunit_recovered,
                "alte_randuri_in_plus": non_sub_extra,
                "randuri_stocate_absente_in_raw": missing_from_raw,
                "duplicate_eliminate": duplicates_dropped,
                "celule_nonnumerice_omise": non_numeric_dropped,
                "exemplu_valoare_recuperata": example_sub,
                "exemplu_cheie": example_row_str,
                "header_identic_cu_stocat": "DA" if raw_header == stored_header else "NU",
                "sha256": digest,
            })
            print(
                f"{code}: stored={stored_count} -> repaired={len(repaired_rows)} "
                f"(+{subunit_recovered} subunit, +{non_sub_extra} other, "
                f"-{missing_from_raw} missing_in_raw, {duplicates_dropped} dup) "
                f"ex={example_sub}"
            )

    report_path = os.path.join(OUT_DIR, "01_raport_celule_subunitare_recuperate.csv")
    fieldnames = list(report_rows[0].keys())
    with open(report_path, "w", encoding="utf-8", newline="") as rf:
        w = csv.DictWriter(rf, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        w.writerows(report_rows)

    total_rec = sum(r["celule_subunitare_recuperate"] for r in report_rows)
    total_miss = sum(r["randuri_stocate_absente_in_raw"] for r in report_rows)
    print(f"\nDONE Step 1: Total subunitary cells recovered = {total_rec}, missing_in_raw = {total_miss}")
    print(f"Report saved to: {report_path}")


if __name__ == "__main__":
    main()
