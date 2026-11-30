"""Pipeline entry point: extract -> load -> transform for one day."""
import argparse
from datetime import date, timedelta

from src.config import get_settings
from src.extract import extract_all
from src.load import load_day
from src.transform import transform_all


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the weather ELT pipeline.")
    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        default=date.today() - timedelta(days=1),
        help="Day to process (YYYY-MM-DD). Default: yesterday.",
    )
    return parser.parse_args()


def main() -> None:
    day = parse_args().date
    settings = get_settings()
    print(f"=== Pipeline for {day} ===")
    extract_all(day, settings)
    load_day(day, settings)
    transform_all(settings)
    print("=== Pipeline done ===")


if __name__ == "__main__":
    main()