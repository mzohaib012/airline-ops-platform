"""Convert one month of raw BTS zip into a bronze Parquet file."""
import argparse
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import duckdb

ZIP_PATTERN = (
    "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{year}_{month}.zip"
)


def sql_path(path: Path) -> str:
    """Format a path for use inside a DuckDB SQL string."""
    return path.as_posix().replace("'", "''")


def to_bronze(
    year: int,
    month: int,
    raw_dir: str = "data/raw",
    bronze_dir: str = "data/bronze/bts_ontime",
) -> Path:
    """Unzip the raw file and write it as Parquet. Safe to re-run."""
    src = Path(raw_dir) / ZIP_PATTERN.format(year=year, month=month)
    if not src.exists():
        raise FileNotFoundError(f"Raw file not found: {src}. Run download first.")

    out_dir = Path(bronze_dir) / f"year={year}" / f"month={month:02d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "data.parquet"

    loaded_at = datetime.now(timezone.utc).isoformat()

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(src) as zf:
            csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if len(csv_names) != 1:
                raise ValueError(f"Expected 1 CSV in zip, found: {csv_names}")
            zf.extract(csv_names[0], tmp)
            csv_path = Path(tmp) / csv_names[0]

        con = duckdb.connect()
        try:
            con.execute(
                f"""
                COPY (
                    SELECT *,
                           '{src.name}' AS _source_file,
                           '{loaded_at}' AS _loaded_at
                    FROM read_csv('{sql_path(csv_path)}',
                                  header = true, all_varchar = true)
                ) TO '{sql_path(out_file)}' (FORMAT PARQUET)
                """
            )
            rows, first_day, last_day, n_cols = con.execute(
                f"""
                SELECT count(*), min(FlightDate), max(FlightDate),
                       (SELECT count(*) FROM parquet_schema('{sql_path(out_file)}')) - 1
                FROM read_parquet('{sql_path(out_file)}')
                """
            ).fetchone()
        finally:
            con.close()

    size_mb = out_file.stat().st_size / 1_000_000
    print(f"Wrote {out_file} ({size_mb:.1f} MB)")
    print(f"Rows: {rows:,} | Dates: {first_day} to {last_day} | Columns: {n_cols}")
    return out_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Raw BTS zip -> bronze Parquet")
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--month", type=int, required=True)
    args = parser.parse_args()
    to_bronze(args.year, args.month)