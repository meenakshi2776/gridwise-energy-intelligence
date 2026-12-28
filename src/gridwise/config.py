"""Paths and limits shared by the scripts and the app."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
MODEL_DIR = ROOT / "models"
FIGURE_DIR = ROOT / "docs" / "figures"

HOUSEHOLD_RAW = RAW_DIR / "household_power_consumption.zip"
CLIENTS_RAW = RAW_DIR / "electricity.txt.gz"
HOUSEHOLD_DAILY = PROCESSED_DIR / "household_daily.csv"
HOUSEHOLD_HOURLY_PROFILE = PROCESSED_DIR / "household_hourly_profile.csv"
CLIENTS_MONTHLY = PROCESSED_DIR / "clients_monthly.csv.gz"

MAX_UPLOAD_MB = 5
MAX_PDF_PAGES = 6
MAX_CSV_ROWS = 20_000
RANDOM_STATE = 42
