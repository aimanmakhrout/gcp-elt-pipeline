"""Load: read raw JSON files of one day and append them to the BigQuery raw table."""
import json
from datetime import date, datetime, timedelta, timezone

from google.cloud import bigquery

from src.config import Settings, get_settings


SCHEMA = [
    bigquery.SchemaField("city", "STRING"),
    bigquery.SchemaField("latitude", "FLOAT"),
    bigquery.SchemaField("longitude", "FLOAT"),
    bigquery.SchemaField("time", "STRING"),
    bigquery.SchemaField("temperature_2m", "FLOAT"),
    bigquery.SchemaField("relative_humidity_2m", "FLOAT"),
    bigquery.SchemaField("precipitation", "FLOAT"),
    bigquery.SchemaField("wind_speed_10m", "FLOAT"),
    bigquery.SchemaField("extract_date", "DATE"),
    bigquery.SchemaField("ingested_at", "TIMESTAMP"),
]


def to_rows(payload: dict, day: date, ingested_at: str) -> list[dict]:
    hourly = payload["hourly"]
    rows = []
    for i, ts in enumerate(hourly["time"]):
        rows.append({
            "city": payload["city"],
            "latitude": payload["latitude"],
            "longitude": payload["longitude"],
            "time": ts,
            "temperature_2m": hourly["temperature_2m"][i],
            "relative_humidity_2m": hourly["relative_humidity_2m"][i],
            "precipitation": hourly["precipitation"][i],
            "wind_speed_10m": hourly["wind_speed_10m"][i],
            "extract_date": day.isoformat(),
            "ingested_at": ingested_at,
        })
    return rows


def load_day(day: date, settings: Settings) -> int:
    folder = settings.local_raw_dir / f"date={day.isoformat()}"
    files = sorted(folder.glob("*.json"))
    if not files:
        raise FileNotFoundError(f"No raw files in {folder}. Run extract first.")

    ingested_at = datetime.now(timezone.utc).isoformat()
    rows = []
    for f in files:
        payload = json.loads(f.read_text(encoding="utf-8"))
        rows.extend(to_rows(payload, day, ingested_at))

    client = bigquery.Client(project=settings.project_id, location=settings.location)
    job_config = bigquery.LoadJobConfig(
        schema=SCHEMA,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        time_partitioning=bigquery.TimePartitioning(field="extract_date"),
    )
    job = client.load_table_from_json(rows, settings.raw_table_id, job_config=job_config)
    job.result()  # wait until the load job finishes
    print(f"Loaded {len(rows)} rows into {settings.raw_table_id}")
    return len(rows)


if __name__ == "__main__":
    yesterday = date.today() - timedelta(days=1)
    load_day(yesterday, get_settings())