# Architecture

```mermaid
flowchart LR
  subgraph Browser
    U[User]
  end
  subgraph App["Streamlit app (app/)"]
    P[Pages] --> S[(Session memory)]
  end
  subgraph Package["src/gridwise"]
    X[Bill extraction] --> R[Field parser]
    I[CSV import]
    B[Bill table]
    F[Forecasting]
    A[Anomaly checks]
    T[Tariff and appliances]
    E[Suggestions]
    O[CSV and PDF reports]
  end
  U --> P
  P --> X
  P --> I
  R -->|user confirms| B
  I --> B
  B --> F & A & T
  A --> E
  T --> E
  F --> O
  E --> O
  M[(models/)] --> F
```

```mermaid
flowchart LR
  D[download_data.py] --> C[prepare_data.py] --> PR[(data/processed)]
  PR --> N[notebooks]
  PR --> TR[train_models.py] --> MO[(models/)]
  PR --> EA[evaluate_anomalies.py] --> MO
```

## Decisions

**One bill table.** Uploads, typed bills, CSV files and daily readings all become the same table (`data_processing/bills.py`). Every page reads that, so a rule such as "compare by day" lives in one place.

**The package does not know about Streamlit.** `src/gridwise` can be tested and reused without the app. Pages only collect input and show results.

**Session memory, no database.** Nobody needs an account, and there is nothing to leak or delete later. The cost is that users must download their data to keep it. User data never goes through Streamlit's shared cache.

**pdfplumber and pypdfium2, not PyMuPDF.** PyMuPDF is AGPL, which would affect how this MIT-licensed project can be reused.

**Tesseract through a pipe.** The usual Python wrapper writes images to temporary files. Calling the program directly keeps bills off the disk.

**Label patterns, not templates.** Layouts differ between providers, so the parser looks for labels and says how sure it is. Anything not found stays empty.

**Docker.** Tesseract is a system package, which Render's Python runtime cannot install.
