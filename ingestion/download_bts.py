"""Download one month of BTS On-Time Performance data (raw zip)."""
import argparse
from pathlib import Path

import requests

BASE_URL = "https://transtats.bts.gov/PREZIP"
FILE_PATTERN = (
    "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{year}_{month}.zip"
)


def build_url(year: int, month: int) -> str:
    """Return the download URL for a given year and month."""
    if not 1 <= month <= 12:
        raise ValueError(f"month must be between 1 and 12, got {month}")
    return f"{BASE_URL}/{FILE_PATTERN.format(year=year, month=month)}"


def download_month(year: int, month: int, dest_dir: str = "data/raw") -> Path:
    """Download one month's zip file. Skips if it already exists."""
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)

    url = build_url(year, month)
    target = dest / Path(url).name

    if target.exists():
        print(f"Already downloaded: {target}")
        return target

    print(f"Downloading {url}")
    partial = target.with_suffix(".part")
    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        with open(partial, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
    partial.replace(target)

    print(f"Saved: {target} ({target.stat().st_size / 1_000_000:.1f} MB)")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download BTS on-time data")
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--month", type=int, required=True)
    args = parser.parse_args()
    download_month(args.year, args.month)