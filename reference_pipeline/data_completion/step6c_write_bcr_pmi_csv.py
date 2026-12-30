#!/usr/bin/env python3
"""
Step 6c: Save the publicly verified BCR Romania Manufacturing PMI headline series
(2024-03 .. 2026-11, 33 consecutive months) from S&P Global / Erste Group Research / BCR
press releases. Undisclosed proprietary sub-index numeric values remain strictly empty ("").
"""

import csv
import os

BASE_DRIVE = (
    "/Users/adicodirlasu/Library/CloudStorage/"
    "GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Date sectoare"
)
OUT = os.path.join(
    BASE_DRIVE,
    "date_suplimentare_completare_2026-12-28",
    "06_BCR_PMI_si_Tech_EU",
    "06_BCR_Romania_Manufacturing_PMI_comunicate_publice.csv",
)

# Strictly sourced from verified public press releases (S&P Global / Erste Group / BCR / press).
# Sub-index numeric values are proprietary to S&P Global and intentionally left empty ("").
DATA = [
    ("2024-03", "49.3", "contractie_usoara", "spglobal.com / bcr.ro"),
    ("2024-04", "51.5", "prima_expansiune_serie", "spglobal.com"),
    ("2024-05", "52.0", "maxim_istoric_2024", "tradingeconomics.com / spglobal.com"),
    ("2024-06", "50.0", "neutru_stagnare", "seenews.com / spglobal.com"),
    ("2024-07", "47.8", "revenire_contractie", "spglobal.com"),
    ("2024-08", "48.4", "contractie", "unicredit.ro / spglobal.com"),
    ("2024-09", "47.3", "contractie", "spglobal.com"),
    ("2024-10", "48.1", "contractie", "myfxbook.com / spglobal.com"),
    ("2024-11", "48.0", "contractie", "spglobal.com"),
    ("2024-12", "46.4", "contractie_accentuata", "romania-insider.com / spglobal.com"),
    ("2025-01", "46.1", "minim_serie_la_acel_moment", "romania-insider.com / spglobal.com"),
    ("2025-02", "48.3", "contractie_moderata", "romania-insider.com / spglobal.com"),
    ("2025-03", "46.9", "contractie_comenzi_slabe", "spglobal.com"),
    ("2025-04", "47.5", "contractie_in_ameliorare", "europe-data.com / spglobal.com"),
    ("2025-05", "48.5", "contractie_in_ameliorare", "spglobal.com"),
    ("2025-06", "48.7", "contractie_usoara", "seenews.com / spglobal.com"),
    ("2025-07", "48.4", "contractie_temeri_fiscale", "seenews.com / spglobal.com"),
    ("2025-08", "49.3", "contractie_usoara_soc_TVA", "spglobal.com"),
    ("2025-09", "49.8", "aproape_neutru_maxim_15L", "romania-insider.com / spglobal.com"),
    ("2025-10", "47.6", "contractie", "spglobal.com"),
    ("2025-11", "47.2", "contractie", "romania-insider.com / spglobal.com"),
    ("2025-12", "48.9", "ameliorare_final_an_medie_2025_48.2", "erstegroup.com"),
    ("2026-01", "48.1", "contractie", "erstegroup.com"),
    ("2026-02", "45.3", "minim_istoric_serie", "spglobal.com / tradingeconomics.com"),
    ("2026-03", "46.6", "contractie_in_ameliorare", "spglobal.com"),
    ("2026-04", "47.5", "contractie_export_peste_50", "erstegroup.com / spglobal.com"),
    ("2026-05", "48.3", "contractie_in_ameliorare", "romaniajournal.ro / erstegroup.com"),
    ("2026-06", "48.8", "contractie_usoara", "romaniajournal.ro"),
    ("2026-07", "50.1", "expansiune_dupa_2_ani", "seenews.com / erstegroup.com"),
    ("2026-08", "51.1", "expansiune", "erstegroup.com"),
    ("2026-09", "50.9", "expansiune_Q3_medie_50.7", "csas.cz / erstegroup.com"),
    ("2026-10", "48.7", "revenire_contractie_energie", "spglobal.com / tradingeconomics.com"),
    ("2026-11", "47.8", "contractie_costuri_energie", "intellinews.com / tradingeconomics.com"),
]


def main() -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fieldnames = [
        "luna",
        "PMI_headline",
        "new_orders_val_publica",
        "output_val_publica",
        "employment_val_publica",
        "export_orders_val_publica",
        "stocks_finished_val_publica",
        "nota_directie_publica",
        "sursa_publica",
        "eticheta",
    ]
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        for luna, val, nota, src in DATA:
            w.writerow({
                "luna": luna,
                "PMI_headline": val,
                "new_orders_val_publica": "",
                "output_val_publica": "",
                "employment_val_publica": "",
                "export_orders_val_publica": "",
                "stocks_finished_val_publica": "",
                "nota_directie_publica": nota,
                "sursa_publica": src,
                "eticheta": "OFICIAL_COMUNICAT_PUBLIC_HEADLINE (subindici_numerici_sub_licenta_SP_Global)",
            })
    print(f"Saved {OUT}: {len(DATA)} consecutive months (2024-03..2026-11)")


if __name__ == "__main__":
    main()
