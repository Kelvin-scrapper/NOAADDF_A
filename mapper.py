"""
NOAADDF_A mapper — NOAA Actual Daily Degree Day Data

Raw source: three pipe-delimited .txt files from NOAA FTP (daily_data/{year}/).
Each file contains one row per region with all year dates as columns.

Output format: AfricaAI 2-header-row, daily-append model.
  Row 0: timeseries CODEs
  Row 1: timeseries descriptions
  Row 2+: YYYY-MM-DD | cooling | heating | heating_gas

Columns:
  [0] date (no code/description)
  [1] NOAADDF.COOLING.D
  [2] NOAADDF.HEATING.D
  [3] NOAADDF.HEATINGGAS.D
"""

import sys

import openpyxl
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

COLUMN_HEADERS = {
    "codes": [
        None,
        "NOAADDF.COOLING.D",
        "NOAADDF.HEATING.D",
        "NOAADDF.HEATINGGAS.D",
    ],
    "descriptions": [
        None,
        "Daily Cooling Degree Days: Population Weighted",
        "Daily Heating Degree Days: Population Weighted",
        "Daily Heating Degree Days: Utility Gas Weighted",
    ],
}


def _load_existing(existing_path: str) -> list[list]:
    """Load data rows (row 2+) from existing xlsx."""
    wb = openpyxl.load_workbook(existing_path)
    ws = wb.active
    rows = []
    for row in ws.iter_rows(min_row=3, values_only=True):
        if row[0] is not None:
            rows.append(list(row[:4]))
    return rows


def map_to_output(scraped: dict, existing_path: str = None) -> pd.DataFrame:
    """
    Merge scraped records into existing history and return a sorted DataFrame
    in AfricaAI 2-header-row format.

    scraped: {"records": [{"date", "cooling", "heating", "heating_gas"}, ...]}
    """
    rows = []

    if existing_path:
        rows = _load_existing(existing_path)
        print(f"[mapper] Loaded {len(rows)} existing rows")

    existing_dates = {str(r[0]) for r in rows}
    new_count = 0

    if scraped and scraped.get("records"):
        for rec in scraped["records"]:
            d = rec["date"]
            if d not in existing_dates:
                rows.append([d, rec["cooling"], rec["heating"], rec["heating_gas"]])
                existing_dates.add(d)
                new_count += 1

    if new_count:
        rows.sort(key=lambda r: str(r[0]))
        print(f"[mapper] Appended {new_count} new row(s)")
    else:
        print("[mapper] No new rows to append")

    header_codes = COLUMN_HEADERS["codes"]
    header_descs = COLUMN_HEADERS["descriptions"]
    out_rows = [header_codes, header_descs] + rows
    return pd.DataFrame(out_rows)


def build_metadata_rows() -> list[dict]:
    meta = []
    for code, desc in zip(COLUMN_HEADERS["codes"][1:], COLUMN_HEADERS["descriptions"][1:]):
        meta.append({
            "CODE": code,
            "DESCRIPTION": desc,
            "FREQUENCY": "D",
            "UNIT": "Degree Days",
            "SOURCE": "National Oceanic and Atmospheric Administration (NOAA)",
            "SOURCE_URL": "https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_data/",
            "NEXT_RELEASE_DATE": "",
        })
    return meta
