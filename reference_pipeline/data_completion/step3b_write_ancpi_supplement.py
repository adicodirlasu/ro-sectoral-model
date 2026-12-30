#!/usr/bin/env python3
"""
Step 3b: Save recovered ANCPI monthly totals & top-3 county highlights from
verifiable press republications of official ANCPI monthly press releases
(explicitly tagged PROXY_COMUNICAT_PRELUAT_PRESA, never overwriting direct ancpi.ro files),
plus month-by-month resolution status table covering all open ANCPI gaps.
"""

import csv
import os

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
OUT_DIR = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "03_ANCPI_completare",
)

PRESS_RECOVERED = [
    {
        "luna": "2024-02",
        "imobile_vandute_total_tara": "53793",
        "ipoteci_total_tara": "",
        "top3_judete_vanzari": "București (9130), Ilfov (3483), Iași (3231)",
        "sursa": "zf.ro / moneybuzz.ro (preluare comunicat oficial ANCPI)",
        "eticheta": "PROXY_COMUNICAT_PRELUAT_PRESA",
        "nota": "+44% MoM vs ian 2024, +13.8% YoY vs feb 2023; tabel județean complet indisponibil",
    },
    {
        "luna": "2025-10",
        "imobile_vandute_total_tara": "58502",
        "ipoteci_total_tara": "",
        "top3_judete_vanzari": "București (8829), Ilfov (3981), Cluj (2929)",
        "sursa": "agerpres.ro (preluare comunicat oficial ANCPI)",
        "eticheta": "PROXY_COMUNICAT_PRELUAT_PRESA",
        "nota": "+3242 MoM vs sep 2025, -9496 YoY vs oct 2024; tabel județean complet indisponibil",
    },
    {
        "luna": "2025-11",
        "imobile_vandute_total_tara": "50059",
        "ipoteci_total_tara": "",
        "top3_judete_vanzari": "București (7983), Ilfov (4029), Timiș (2804)",
        "sursa": "agendaconstructiilor.ro (preluare comunicat oficial ANCPI)",
        "eticheta": "PROXY_COMUNICAT_PRELUAT_PRESA",
        "nota": "-8443 MoM vs oct 2025, -8356 YoY vs nov 2024; tabel județean complet indisponibil",
    },
    {
        "luna": "2026-06",
        "imobile_vandute_total_tara": "51808",
        "ipoteci_total_tara": "",
        "top3_judete_vanzari": "București (10398), Ilfov (3971), Timiș (3165)",
        "sursa": "agendaconstructiilor.ro (preluare comunicat oficial ANCPI)",
        "eticheta": "PROXY_COMUNICAT_PRELUAT_PRESA",
        "nota": "+1494 MoM vs mai 2026 (50314!), +2615 YoY vs iun 2025; verificat aritmetic 50314+1494=51808",
    },
]

STATUS_MONTHS = [
    ("2024-02", "lipsa_tabel_judetean", "total_national_si_top3_recuperat_presa", "53793 imobile; B=9130, IF=3483, IS=3231"),
    ("2024-06", "lipsa_tabel_judetean", "indisponibil_public", "404 pe ancpi.ro/media; CDX 503; necesită cerere ANCPI"),
    ("2025-03", "lipsa_tabel_judetean", "indisponibil_public", "404 pe ancpi.ro/media; CDX 503; necesită cerere ANCPI"),
    ("2025-10", "lipsa_tabel_judetean", "total_national_si_top3_recuperat_presa", "58502 imobile; B=8829, IF=3981, CJ=2929"),
    ("2025-11", "lipsa_tabel_judetean", "total_national_si_top3_recuperat_presa", "50059 imobile; B=7983, IF=4029, TM=2804"),
    ("2026-05", "lipsa_tabel_judetean_oficial", "comunicat_oficial_existent_si_verificat_200", "50314 imobile (HTTP 200 ancpi.ro/media/tranzactii-imobiliare-mai-2026/)"),
    ("2026-06", "lipsa_comunicat_si_tabel", "total_national_si_top3_recuperat_presa", "51808 imobile; B=10398, IF=3971, TM=3165 (50314+1494=51808 exact)"),
    ("2026-10", "lipsa_tabel_judetean_oficial", "comunicat_oficial_existent_si_verificat_200", "55687 imobile (HTTP 200 ancpi.ro/media/tranzactii-imobiliare-octombrie-2026/)"),
    ("2026-11", "lipsa_tabel_judetean_oficial", "comunicat_oficial_existent_si_verificat_200", "45268 imobile (HTTP 200 ancpi.ro/media/tranzactii-imobiliare-noiembrie-2026/)"),
    ("2026-12", "nepublicat_la_28_12_2026", "asteptare_publicare_ian_2027", "HTTP 404 (uzual publicat ~10-15 ianuarie 2027)"),
]


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    p1 = os.path.join(OUT_DIR, "03_ANCPI_comunicate_recuperate_presa_2024_2026.csv")
    with open(p1, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(PRESS_RECOVERED[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(PRESS_RECOVERED)

    p2 = os.path.join(OUT_DIR, "03_status_luni_ANCPI.csv")
    with open(p2, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["luna", "gol_initial", "stare_dupa_completare", "detalii"])
        w.writerows(STATUS_MONTHS)
    print(f"Saved {p1} ({len(PRESS_RECOVERED)} rows) and {p2} ({len(STATUS_MONTHS)} rows)")


if __name__ == "__main__":
    main()
