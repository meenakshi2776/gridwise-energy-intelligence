# Data

`processed/` is committed because it is small. `raw/` is not: run the two scripts below to rebuild everything.

```bash
python scripts/download_data.py   # about 38 MB, checksums verified
python scripts/prepare_data.py
```

| File | Rows | Contents |
|---|---|---|
| `processed/household_daily.csv` | 1,442 days | Daily kWh for one house near Paris, with sub-metered circuits and the share of minutes measured. Blank where under 90% was measured. |
| `processed/household_hourly_profile.csv` | 24 | Average kWh in each hour of the day, weekday and weekend. |
| `processed/clients_monthly.csv.gz` | 11,556 | Average daily use per client and month, for 321 clients in Portugal, 2012 to 2014. |

Both sources are licensed CC BY 4.0. The files here are derived from them by resampling. Full credits are in [docs/data_sources.md](../docs/data_sources.md).

No customer bills are stored in this repository. `docs/samples/specimen_bill.pdf` is invented.
