# GridWise

**Understand your electricity usage. Predict your bills. Reduce energy waste.**

GridWise is a web app that helps households, students, shops and small offices make sense of their electricity bills. Upload a bill, type it in or import a CSV. GridWise shows how use is changing, estimates the next bill, points out unusual periods and suggests what to look at. It needs no smart meter and no account.

## Live app

| | Link |
|---|---|
| **Main (Streamlit)** | https://gridwise-energy-intelligence.streamlit.app/ |
| **Backup (Render)** | https://gridwise-6tc5.onrender.com/ |

Both are free servers that sleep when idle. On Streamlit, press the button on the page to wake it. Render wakes by itself in about a minute.

![Home page](screenshots/home.png)

## The problem

A bill gives one number for a month that has already passed. It rarely says whether that number is normal, what the next one might be, or what changed. Comparing bills by eye misleads too, because billing periods differ in length and seasons come and go.

## Objectives

- Turn bills people already have into a usable history.
- Compare periods fairly, by daily use.
- Forecast the next bill, and say so when there is too little history.
- Flag unusual periods with the reason, without claiming a cause.
- Give only suggestions that the user's own figures support.

## Features

| Page | What it does |
|---|---|
| **Bill Analyzer** | Reads PDF, JPG and PNG bills, shows each value with the line it came from, and saves only after review. Also takes typed bills and CSV files. |
| **Tariff** | Flat or slab rates, fixed charges and duty, all entered by the user. No provider's rates are built in. |
| **Consumption Dashboard** | Units, daily averages, trends, bill amounts and daily use. CSV and PDF downloads. |
| **Historical Comparison** | Any period against the one before, a year earlier, and the highest and lowest. |
| **Anomaly Detection** | Unusual bills and days, how unusual they are, why they were flagged and what to check. |
| **Bill Prediction** | Next period's units and cost with a range, and the coming week if daily readings exist. |
| **Appliance Estimator** | Monthly use and cost by appliance from wattage and hours. |
| **Energy Recommendations** | Suggestions that quote the figures behind them. |

| | |
|---|---|
| ![Dashboard](screenshots/dashboard.png) | ![Bill Analyzer](screenshots/bill_analyzer.png) |
| ![Bill Prediction](screenshots/prediction.png) | ![Anomaly Detection](screenshots/anomalies.png) |
| ![Appliance Estimator](screenshots/appliances.png) | ![Energy Recommendations](screenshots/recommendations.png) |

The screenshots come from the running app. The bill shown is an invented specimen, and the usage history is the public household dataset.

## Results

The model was trained on businesses and other customers in Portugal, then tested on months it had not seen and on a house in France from a different dataset.

| Average percentage miss (MAPE) | Portugal, Jul to Dec 2014 | French household, 34 months |
|---|---|---|
| Same as last bill | 8.6% | 21.3% |
| Average of last three bills | 12.3% | 30.1% |
| **GridWise model (linear regression)** | **6.5%** | **17.7%** |

- For a home user, the household column is the one to go by. The typical (median) miss there was 8.2%, with a few much worse months.
- Random forest, gradient boosting and XGBoost were compared as well. Linear regression was chosen on validation data. Boosting then did slightly better on the test months (6.0%), and the choice was not changed after the fact.
- With under a year of bills, no trained model clearly beat repeating the last bill's daily use, so GridWise does that and says so.
- The forecast range held about 3 in 4 actual bills.

Full tables for MAE, RMSE, MAPE, WAPE and R² are in [docs/model_evaluation.md](docs/model_evaluation.md).

## Data

| Dataset | Used for | Licence |
|---|---|---|
| [Individual Household Electric Power Consumption](https://doi.org/10.24432/C58K54), Hebrail and Berard, UCI. One French home, 2,075,259 minute readings, 2006 to 2010 | Analysis, daily models, outside test, in-app sample | CC BY 4.0 |
| [ElectricityLoadDiagrams20112014](https://doi.org/10.24432/C58C86), Trindade, UCI. 321 Portuguese clients, hourly, 2012 to 2014 | Training and testing | CC BY 4.0 |

Sources, copies used and checks: [docs/data_sources.md](docs/data_sources.md).

### What the data showed

- 1.25% of the household's minutes are missing, almost all in a few gaps longer than a day. Those days are left blank and not filled in.
- The house uses 26.2 kWh on an average day, and 19% more at weekends. Use peaks between 7 and 10 pm.
- Its January use is 2.6 times its August use. The Portuguese clients peak in July and August instead, which is why calendar month is not a model input.
- The water heater and air conditioner circuit takes 36% of the total. Half of the house's use is not separately metered.

![Household use by month](docs/figures/household_monthly.png)

More in [notebooks/01_exploratory_analysis.ipynb](notebooks/01_exploratory_analysis.ipynb).

### Preparation and features

Readings become daily and monthly totals, with strict rules for gaps, duplicates and mixed dates. Monthly features are ratios to the customer's recent average: the last three periods, their trend and spread, and what happened a year earlier. Daily features are weekly lags, rolling averages, weekend and time of year. All splits follow time, and tests check that no feature sees the future. Details: [docs/data_processing.md](docs/data_processing.md).

### Algorithms

- **Forecasting:** naive, moving average, same month last year, linear regression, random forest, gradient boosting, XGBoost.
- **Unusual periods:** robust deviation from the median, interquartile range, sudden change, year-earlier comparison, rolling median, Isolation Forest.

Reasoning: [docs/model_development.md](docs/model_development.md).

## Architecture

```mermaid
flowchart LR
  U[User] --> P[Streamlit pages]
  P --> X[Bill reading and CSV import]
  X -->|user confirms| B[Bill table in session memory]
  B --> F[Forecast] & A[Unusual periods] & C[Comparison]
  T[Tariff and appliances] --> F
  T --> R[Suggestions]
  A --> R
  F & R --> O[CSV and PDF]
  M[(Trained model)] --> F
```

Decisions and trade-offs: [docs/architecture.md](docs/architecture.md).

```text
app/            Streamlit entry point, pages, components, static files
src/gridwise/   Analysis package, independent of Streamlit
  data_processing/ feature_engineering/ forecasting/ anomaly_detection/
  bill_analysis/   recommendations/     evaluation/  reporting/
scripts/        Download, prepare, train, evaluate, capture screenshots
models/         Trained model and evaluation results
data/           Processed data and instructions for the raw files
notebooks/      Executed analysis notebooks
tests/          Pytest suite
docs/           Technical documentation
```

**Stack:** Python 3.13, Streamlit, pandas, NumPy, scikit-learn, Plotly, pdfplumber, pypdfium2, Tesseract, ReportLab, Docker. XGBoost and Matplotlib are used only for research.

## Run it locally

Needs Python 3.13. Tesseract is needed only for reading photos and scans (`apt install tesseract-ocr`, `brew install tesseract`, or the [Windows installer](https://github.com/UB-Mannheim/tesseract/wiki)).

```bash
git clone https://github.com/meenakshi2776/gridwise-energy-intelligence.git
cd gridwise-energy-intelligence
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/main.py
```

To rebuild the data and model:

```bash
pip install -r requirements-dev.txt
python scripts/download_data.py
python scripts/prepare_data.py
python scripts/train_models.py
python scripts/evaluate_anomalies.py
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

145 tests cover data handling, bill reading, tariffs, models, exports and every page of the app. See [docs/testing.md](docs/testing.md).

## Deployment

The main copy runs on Streamlit Community Cloud and a backup runs in Docker on Render, both on free plans. A [live check](.github/workflows/live-check.yml) walks through both in a browser every week. Steps and limits are in [docs/deployment.md](docs/deployment.md).

## Privacy

Data lives in memory for one browser session. Bills are never written to disk, connection numbers are masked and not kept, and there is no database, account or usage tracking. See [docs/privacy.md](docs/privacy.md).

## Limitations

- Forecasts and cost estimates are not official bills. They know nothing about weather, new appliances or rate changes.
- Accuracy for Indian users has not been measured. No suitable open dataset of Indian bills was found.
- If the same month last year was unusual, the forecast leans the wrong way.
- Bill reading was tested on invented layouts, not on bills from real providers. Expect to correct some fields.
- Text recognition works in English and is slow on the free server.
- Data is not saved between visits unless the user downloads it.

## Possible next steps

- Test bill reading on consented, anonymised bills from Indian providers.
- Reduce the pull of an unusual month from the previous year.
- Recognise bills in Hindi and Telugu.
- Retrain on a household dataset covering many homes.

## Author

**Meenakshi Singanamala** ([@meenakshi2776](https://github.com/meenakshi2776))

Code is under the [MIT licence](LICENSE). The datasets are CC BY 4.0 and belong to their authors. The Barlow typeface is by Jeremy Tribby, under the SIL Open Font License.
