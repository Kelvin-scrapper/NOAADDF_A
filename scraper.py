"""
NOAADDF_A scraper — NOAA Actual Daily Degree Day Data
Source: https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_data/

Navigation flow:
  1. Find most recent year directory
  2. Download Population.Cooling.txt, Population.Heating.txt, UtilityGas.Heating.txt
  3. Parse Region header row for date columns (YYYYMMDD)
  4. Parse CONUS row values for each date
  5. Return all (date, cooling, heating, heating_gas) records for the year

Note: Each file contains the full year's data as one row per region with date columns.
      Multiple new dates may be available at once (weekends are included).

Returns:
  {
    "records": [{"date": "YYYY-MM-DD", "cooling": float, "heating": float, "heating_gas": float}, ...],
    "release_dt": "DD-Mon-YYYY HH:MM"
  }
  or {} if extraction failed.

Usage:
  from scraper import fetch_actual
  data = fetch_actual()
"""

import os
import re
import sys

import requests
from bs4 import BeautifulSoup

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_URL = "https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_data/"
FILES = ["Population.Cooling.txt", "Population.Heating.txt", "UtilityGas.Heating.txt"]
_HEADERS = {"User-Agent": "Mozilla/5.0"}


def _latest_year(url: str) -> tuple[str, str]:
    """Return (year_name, last_modified) for the most recent numeric year directory."""
    r = requests.get(url, headers=_HEADERS, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    entries = []
    for row in soup.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 2:
            continue
        a = cells[0].find("a", href=True)
        if not a:
            continue
        href = a["href"].rstrip("/")
        if not re.match(r"^\d{4}$", href):
            continue
        modified = cells[1].get_text(strip=True)
        entries.append((href, modified))
    if not entries:
        raise ValueError(f"No year entries found at {url}")
    entries.sort(key=lambda x: int(x[0]))
    return entries[-1]


def _parse_txt(text: str) -> dict[str, float]:
    """
    Parse a degree-day actual data txt file.
    Returns {date_str: value} for each date in the CONUS row (YYYY-MM-DD → float).
    """
    lines = text.strip().splitlines()
    dates = []
    values_map = {}

    for line in lines:
        parts = line.strip().split("|")
        if len(parts) < 2:
            continue

        label = parts[0].strip()

        if label == "Region":
            for raw in parts[1:]:
                raw = raw.strip()
                if re.match(r"^\d{8}$", raw):
                    dates.append(f"{raw[:4]}-{raw[4:6]}-{raw[6:]}")

        if label == "CONUS":
            for i, raw in enumerate(parts[1:]):
                if i >= len(dates):
                    break
                raw = raw.strip()
                if raw == "":
                    continue
                try:
                    values_map[dates[i]] = float(raw)
                except ValueError:
                    pass

    return values_map


def fetch_actual(downloads_dir: str = "downloads") -> dict:
    """
    Download actual degree day data for the most recent year and return all records.
    """
    os.makedirs(downloads_dir, exist_ok=True)

    year_name, year_modified = _latest_year(BASE_URL)
    year_url = BASE_URL + year_name + "/"
    print(f"[scraper] Latest year: {year_name}  (modified: {year_modified})")

    # Get file-level last modified from the year directory listing
    r = requests.get(year_url, headers=_HEADERS, timeout=30)
    soup = BeautifulSoup(r.text, "html.parser")
    release_dt = ""
    for row in soup.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 2:
            continue
        a = cells[0].find("a", href=True)
        if a and a["href"] == "Population.Cooling.txt":
            release_dt = cells[1].get_text(strip=True)
            break

    # Download and parse each file
    parsed = {}
    for fname in FILES:
        url = year_url + fname
        resp = requests.get(url, headers=_HEADERS, timeout=30)
        resp.raise_for_status()
        save_path = os.path.join(downloads_dir, f"{year_name}_{fname}")
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(resp.text)
        print(f"[scraper] Downloaded: {fname} ({len(resp.text)} bytes)")
        parsed[fname] = _parse_txt(resp.text)

    cooling_map = parsed["Population.Cooling.txt"]
    heating_map = parsed["Population.Heating.txt"]
    gas_map = parsed["UtilityGas.Heating.txt"]

    # Build records for dates present in all three files
    all_dates = sorted(set(cooling_map) | set(heating_map) | set(gas_map))
    records = []
    for d in all_dates:
        if d in cooling_map and d in heating_map and d in gas_map:
            records.append({
                "date": d,
                "cooling": cooling_map[d],
                "heating": heating_map[d],
                "heating_gas": gas_map[d],
            })

    print(f"[scraper] Parsed {len(records)} date records ({records[0]['date']} → {records[-1]['date']})")
    return {"records": records, "release_dt": release_dt}


if __name__ == "__main__":
    data = fetch_actual()
    print("Records:", len(data["records"]), "| Release:", data["release_dt"])
    for rec in data["records"][-5:]:
        print(rec)
