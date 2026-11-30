"""Central configuration: reads environment variables (from .env locally,
from GitHub Secrets in CI). No secret is hard-coded here."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Project root = parent of src/
ROOT_DIR = Path(__file__).resolve().parent.parent

# Load .env if present (local dev). In CI, variables come from the environment.
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class City:
    name: str
    lat: float
    lon: float


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _parse_cities(raw: str) -> list[City]:
    """Parse 'Name:lat:lon;Name:lat:lon' into City objects."""
    cities = []
    for item in raw.split(";"):
        item = item.strip()
        if not item:
            continue
        name, lat, lon = item.split(":")
        cities.append(City(name.strip(), float(lat), float(lon)))
    return cities


@dataclass(frozen=True)
class Settings:
    project_id: str
    location: str
    raw_dataset: str
    clean_dataset: str
    raw_table: str
    cities: list[City]
    local_raw_dir: Path
    http_timeout: int
    http_retries: int

    @property
    def raw_table_id(self) -> str:
        """Fully qualified id: project.dataset.table"""
        return f"{self.project_id}.{self.raw_dataset}.{self.raw_table}"


def get_settings() -> Settings:
    return Settings(
        project_id=_required("GCP_PROJECT_ID"),
        location=os.getenv("BQ_LOCATION", "EU"),
        raw_dataset=os.getenv("BQ_RAW_DATASET", "raw_weather"),
        clean_dataset=os.getenv("BQ_CLEAN_DATASET", "clean_weather"),
        raw_table=os.getenv("BQ_RAW_TABLE", "weather_raw"),
        cities=_parse_cities(_required("CITIES")),
        local_raw_dir=ROOT_DIR / os.getenv("LOCAL_RAW_DIR", "data/raw"),
        http_timeout=int(os.getenv("HTTP_TIMEOUT", "10")),
        http_retries=int(os.getenv("HTTP_RETRIES", "3")),
    )


if __name__ == "__main__":
    s = get_settings()
    print(f"Project : {s.project_id} ({s.location})")
    print(f"Raw table: {s.raw_table_id}")
    print(f"Cities  : {[c.name for c in s.cities]}")
    print(f"Raw dir : {s.local_raw_dir}")
