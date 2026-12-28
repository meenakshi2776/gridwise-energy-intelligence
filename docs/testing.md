# Testing

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

Install Tesseract as well, or the text recognition tests are skipped.

| File | Covers |
|---|---|
| `tests/test_data.py` | Dataset preparation, the bill table, CSV import, dates, blanks, duplicates, negatives |
| `tests/test_bills.py` | PDF and image extraction, two bill layouts, locked and damaged files, tariffs, appliances |
| `tests/test_models.py` | Metrics, features, leakage, forecasting, model choice, anomaly checks |
| `tests/test_outputs.py` | Comparisons, suggestions, CSV and PDF exports |
| `tests/test_app.py` | Every page with and without data, saving a typed bill, reviewing an upload, tariff to prediction |

The leakage tests alter future values and check that nothing earlier changes.

`scripts/capture_screenshots.py` runs the app in a browser, from a photographed specimen bill through to the report, and saves the README screenshots. It fails if a page shows an error.

Not covered: real bills from actual providers, and heavy simultaneous use.
