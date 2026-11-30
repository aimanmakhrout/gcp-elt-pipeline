"""Transform: run the SQL files in BigQuery (raw -> hourly -> daily)."""
from google.cloud import bigquery

from src.config import ROOT_DIR, Settings, get_settings

SQL_DIR = ROOT_DIR / "sql"
SQL_FILES = ["01_hourly.sql", "02_daily.sql"]  # order matters: daily reads hourly


def run_sql_file(client: bigquery.Client, name: str, settings: Settings) -> None:
    sql = (SQL_DIR / name).read_text(encoding="utf-8").format(
        project=settings.project_id,
        raw_dataset=settings.raw_dataset,
        raw_table=settings.raw_table,
        clean_dataset=settings.clean_dataset,
    )
    client.query(sql).result()  # wait until the query finishes
    print(f"[transform] {name} done")


def transform_all(settings: Settings) -> None:
    client = bigquery.Client(project=settings.project_id, location=settings.location)
    for name in SQL_FILES:
        run_sql_file(client, name, settings)


if __name__ == "__main__":
    transform_all(get_settings())