#!/usr/bin/env python3
"""
Step 3: Recover missing ANCPI monthly press releases, county tables, and metadata:
  - Missing national press releases: 2026-06 (and check 2026-12)
  - Missing county months: 2024-02, 2024-06, 2025-03, 2025-10, 2025-11, 2026-05, 2026-06, 2026-10, 2026-11
Sources checked:
  1. www.ancpi.ro WordPress REST API (posts + media) & direct slugs & /statistici/
  2. web.archive.org CDX API (archived ancpi.ro XLSX/XLS/PDF/pages)
  3. data.gov.ro CKAN API
"""

import csv
import hashlib
import json
import os
import re
import ssl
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
    "03_ANCPI_completare",
)
RAW_DIR = os.path.join(
    BASE_DRIVE, "date_suplimentare_completare_2026-12-28", "raw_surse", "ancpi"
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/html,application/xhtml+xml,*/*",
    "Accept-Language": "ro-RO,ro;q=0.9,en;q=0.8",
}
CTX = ssl.create_context() if hasattr(ssl, "create_context") else ssl.create_default_context()


def fetch_url(url: str, timeout: int = 25) -> tuple[int, bytes, str]:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            return resp.getcode(), resp.read(), resp.geturl()
    except urllib.error.HTTPError as e:
        return e.code, b"", url
    except Exception as e:
        return -1, str(e).encode("utf-8", errors="replace"), url


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def strip_html(html: str) -> str:
    txt = re.sub(r"<script.*?</script>", " ", html, flags=re.S | re.I)
    txt = re.sub(r"<style.*?</style>", " ", txt, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = txt.replace("&nbsp;", " ").replace("&#8211;", "-").replace("&amp;", "&")
    txt = txt.replace("&#259;", "ă").replace("&#351;", "ș").replace("&#355;", "ț")
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def parse_ro_int(s: str) -> str:
    s = s.strip().replace(".", "").replace(" ", "").replace("\xa0", "")
    return s if s.isdigit() else ""


def parse_ancpi_text(text: str) -> dict:
    res = {
        "imobile_vandute_total": "",
        "ipoteci_total": "",
        "top_judete": "",
        "min_judete": "",
        "bunuri_viitoare": "",
    }
    m_v = re.search(r"au\s+fost\s+v[âa]ndute[^.]{0,55}?(\d{1,3}(?:\.\d{3})+|\d{4,6})\s+(?:de\s+)?imobile", text, re.I)
    if m_v:
        res["imobile_vandute_total"] = parse_ro_int(m_v.group(1))
    m_ip = re.search(r"num[ăa]rul\s+ipotecilor[^.]{0,70}?de\s+(\d{1,3}(?:\.\d{3})+|\d{4,6})", text, re.I)
    if not m_ip:
        m_ip = re.search(r"(\d{1,3}(?:\.\d{3})+|\d{4,6})\s+de\s+ipoteci|(\d{1,3}(?:\.\d{3})+|\d{4,6})\s+ipoteci", text, re.I)
    if m_ip:
        g = next(x for x in m_ip.groups() if x)
        res["ipoteci_total"] = parse_ro_int(g)
    m_top = re.search(r"Cele\s+mai\s+multe\s+v[âa]nz[ăa]ri[^.]{0,200}\.", text, re.I)
    if m_top:
        res["top_judete"] = m_top.group(0)[:220]
    m_min = re.search(r"Jude[țţt]ele\s+cu\s+cele\s+mai\s+pu[țţt]ine[^.]{0,200}\.", text, re.I)
    if m_min:
        res["min_judete"] = m_min.group(0)[:220]
    m_bv = re.search(r"(\d{1,3}(?:\.\d{3})+|\d{1,5})\s+(?:de\s+)?opera[țţt]iuni[^.]{0,40}bunuri\s+viitoare|bunuri\s+viitoare[^.]{0,40}(\d{1,3}(?:\.\d{3})+|\d{1,5})", text, re.I)
    if m_bv:
        g = next(x for x in m_bv.groups() if x)
        res["bunuri_viitoare"] = parse_ro_int(g)
    return res


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    target_months = [
        ("2024-02", "februarie-2024"),
        ("2024-06", "iunie-2024"),
        ("2025-03", "martie-2025"),
        ("2025-10", "octombrie-2025"),
        ("2025-11", "noiembrie-2025"),
        ("2026-05", "mai-2026"),
        ("2026-06", "iunie-2026"),
        ("2026-10", "octombrie-2026"),
        ("2026-11", "noiembrie-2026"),
        ("2026-12", "decembrie-2026"),
    ]

    # 1. Check ANCPI direct slugs & statistici page
    print("=== 1. Checking ANCPI direct slugs & /statistici/ ===")
    code, stat_html, _ = fetch_url("https://www.ancpi.ro/statistici/", timeout=20)
    print(f"  /statistici/ HTTP {code}, len={len(stat_html)}")
    stat_links = []
    if code == 200:
        with open(os.path.join(RAW_DIR, "ancpi_statistici.html"), "wb") as f:
            f.write(stat_html)
        html_str = stat_html.decode("utf-8", errors="replace")
        stat_links = sorted(set(re.findall(r'https?://[^"\']+\.(?:xlsx?|csv|pdf)', html_str, re.I)))
        print(f"  Found {len(stat_links)} file links on /statistici/:")
        for l in stat_links:
            if any(y in l for y in ("2024", "2025", "2026", "oct", "noi", "nov", "mai", "iun", "dec", "tranz")):
                print("   ", l)

    # Also check WP REST API
    print("\n=== 2. Checking ANCPI WP REST API ===")
    wp_files = []
    for endpoint in [
        "https://www.ancpi.ro/wp-json/wp/v2/media?per_page=100&search=tranzactii",
        "https://www.ancpi.ro/wp-json/wp/v2/media?per_page=100&search=vanzari",
        "https://www.ancpi.ro/wp-json/wp/v2/media?per_page=100&search=ipoteci",
        "https://www.ancpi.ro/wp-json/wp/v2/posts?per_page=50&search=tranzactii",
    ]:
        c, d, _ = fetch_url(endpoint, timeout=20)
        print(f"  WP API [{c}] len={len(d)} {endpoint}")
        if c == 200 and d.startswith(b"["):
            items = json.loads(d.decode("utf-8", errors="replace"))
            print(f"    items={len(items)}")
            for it in items:
                u = it.get("source_url") or it.get("link") or ""
                dt = it.get("date", "")
                if any(y in u or y in dt for y in ("2024", "2025", "2026")):
                    wp_files.append((dt[:10], u, it.get("title", {}).get("rendered", "")))
            fn = re.sub(r"[^a-zA-Z0-9]+", "_", endpoint.split("v2/")[-1]) + ".json"
            with open(os.path.join(RAW_DIR, fn), "wb") as f:
                f.write(d)

    # Download any relevant XLSX/XLS discovered for 2024-2026
    all_xlsx_candidates = set(stat_links) | {u for _, u, _ in wp_files if re.search(r"\.xlsx?$", u, re.I)}
    downloaded_xlsx = []
    for u in sorted(all_xlsx_candidates):
        if any(k in u.lower() for k in ("2024", "2025", "2026")):
            c, d, _ = fetch_url(u, timeout=20)
            ok = c == 200 and d[:4] in (b"PK\x03\x04", b"\xd0\xcf\x11\xe0")
            if ok:
                bn = os.path.basename(urllib.parse.urlparse(u).path)
                sp = os.path.join(RAW_DIR, bn)
                with open(sp, "wb") as f:
                    f.write(d)
                downloaded_xlsx.append({"fisier": bn, "url": u, "size": len(d), "sha256": sha256_bytes(d)})
                print(f"  DL XLSX OK: {bn} ({len(d)} B)")

    # Check direct monthly press release slugs
    print("\n=== 3. Checking direct ANCPI press release slugs ===")
    press_rows = []
    for ym, slug in target_months:
        u = f"https://www.ancpi.ro/media/tranzactii-imobiliare-{slug}/"
        c, d, _ = fetch_url(u, timeout=20)
        print(f"  {ym} [{c}] len={len(d)} {u}")
        if c == 200 and len(d) > 2000:
            with open(os.path.join(RAW_DIR, f"ancpi_media_{ym}.html"), "wb") as f:
                f.write(d)
            txt = strip_html(d.decode("utf-8", errors="replace"))
            parsed = parse_ancpi_text(txt)
            # extract date
            m_dt = re.search(r"(\d{1,2}\s+(?:ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie)\s+20\d{2})", txt, re.I)
            press_rows.append({
                "luna": ym,
                "sursa_tip": "OFICIAL_ANCPI_MEDIA",
                "url": u,
                "http_status": c,
                "data_comunicat": m_dt.group(1) if m_dt else "",
                **parsed,
                "sha256": sha256_bytes(d),
            })
        else:
            press_rows.append({
                "luna": ym,
                "sursa_tip": "NEGASIT_ANCPI_MEDIA",
                "url": u,
                "http_status": c,
                "data_comunicat": "",
                "imobile_vandute_total": "",
                "ipoteci_total": "",
                "top_judete": "",
                "min_judete": "",
                "bunuri_viitoare": "",
                "sha256": "",
            })

    # 4. Query Wayback CDX for ancpi.ro uploads (2024-2026)
    print("\n=== 4. Checking Wayback Machine CDX for ANCPI ===")
    wb_rows = []
    for cdx in [
        "https://web.archive.org/cdx/search/cdx?url=www.ancpi.ro/wp-content/uploads/2024/*&output=json&limit=100",
        "https://web.archive.org/cdx/search/cdx?url=www.ancpi.ro/wp-content/uploads/2025/*&output=json&limit=100",
        "https://web.archive.org/cdx/search/cdx?url=www.ancpi.ro/wp-content/uploads/2026/*&output=json&limit=100",
        "https://web.archive.org/cdx/search/cdx?url=www.ancpi.ro/media/tranzactii-imobiliare-iunie-2026*&output=json&limit=10",
        "https://web.archive.org/cdx/search/cdx?url=www.ancpi.ro/media/tranzactii-imobiliare-octombrie-2025*&output=json&limit=10",
        "https://web.archive.org/cdx/search/cdx?url=www.ancpi.ro/media/tranzactii-imobiliare-noiembrie-2025*&output=json&limit=10",
    ]:
        c, d, _ = fetch_url(cdx, timeout=25)
        print(f"  CDX [{c}] len={len(d)} {cdx}")
        if c == 200 and d.startswith(b"["):
            arr = json.loads(d.decode("utf-8", errors="replace"))
            print(f"    rows={len(arr)}")
            for row in arr[1:]:
                if len(row) >= 3:
                    orig = row[2]
                    if re.search(r"(tranz|vanz|ipot|stat|iunie-2026|octombrie-2025|noiembrie-2025)", orig, re.I):
                        wb_rows.append({"timestamp": row[1], "original": orig, "status": row[4] if len(row) > 4 else ""})

    # 5. Query data.gov.ro CKAN API
    print("\n=== 5. Checking data.gov.ro CKAN API ===")
    ckan_url = "https://data.gov.ro/api/3/action/package_search?q=ancpi&rows=50"
    c, d, _ = fetch_url(ckan_url, timeout=25)
    print(f"  CKAN [{c}] len={len(d)}")
    ckan_resources = []
    if c == 200 and d.startswith(b"{"):
        with open(os.path.join(RAW_DIR, "datagov_ancpi_search.json"), "wb") as f:
            f.write(d)
        obj = json.loads(d.decode("utf-8", errors="replace"))
        for pkg in obj.get("result", {}).get("results", []):
            title = pkg.get("title", "")
            for r in pkg.get("resources", []):
                rname = r.get("name", "") or r.get("url", "")
                if any(y in (title + rname) for y in ("2024", "2025", "2026")):
                    ckan_resources.append({
                        "package": title,
                        "resource_name": r.get("name", ""),
                        "format": r.get("format", ""),
                        "url": r.get("url", ""),
                        "last_modified": r.get("last_modified", ""),
                    })
        print(f"  CKAN 2024-2026 resources found: {len(ckan_resources)}")
        for cr in ckan_resources[:20]:
            print("   ", cr["package"], "|", cr["resource_name"], "|", cr["format"])

    # Save outputs
    with open(os.path.join(OUT_DIR, "03_ANCPI_comunicate_verificate.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(press_rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(press_rows)

    with open(os.path.join(OUT_DIR, "03_ANCPI_descoperiri_surse.json"), "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": datetime.now(ZoneInfo("Europe/Bucharest")).isoformat(),
            "downloaded_xlsx": downloaded_xlsx,
            "wp_files_count": len(wp_files),
            "wp_files_sample": wp_files[:40],
            "wayback_matches": wb_rows[:60],
            "datagov_2024_2026": ckan_resources,
        }, f, indent=2, ensure_ascii=False)

    print("\nDONE Step 3 probe.")


if __name__ == "__main__":
    main()
