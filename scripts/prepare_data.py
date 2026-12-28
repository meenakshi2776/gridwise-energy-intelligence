"""Turn the raw downloads into the small processed files used by the project."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gridwise import config
from gridwise.data_processing import clients, household


def main() -> None:
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    minutes = household.load_minutes(config.HOUSEHOLD_RAW)
    daily = household.to_daily(minutes)
    daily.round(4).to_csv(config.HOUSEHOLD_DAILY)
    household.hourly_profile(minutes).round(4).to_csv(config.HOUSEHOLD_HOURLY_PROFILE)
    print(f"Household: {len(daily)} days, {daily['units_kwh'].isna().sum()} below coverage threshold")

    hourly = clients.load_hourly(config.CLIENTS_RAW)
    if not clients.calendar_is_aligned(hourly):
        raise SystemExit("Client data does not line up with the expected calendar.")
    monthly = clients.to_monthly(hourly)
    monthly.round({"use_per_day": 3}).to_csv(config.CLIENTS_MONTHLY, index=False)
    print(f"Clients: {monthly['client'].nunique()} clients, {len(monthly)} client-months")


if __name__ == "__main__":
    main()
