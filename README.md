# Base Operations – Data Engineering Technical Challenge

This repository implements a focused Python ETL pipeline for the Base Operations technical challenge. It ingests additional 2021 protest events from the **Crowd Counting Consortium** (CCC), enriches them with county boundaries, deduplicates them against an existing dataset, and loads the curated events into a **Postgres/PostGIS** table. The goal is clarity, reproducibility, and a foundation for future enhancements.

---

## 1. Features & Functionality

### 1.1 Data Sources
- Local baseline dataset: `Data Engineer Test Dataset.geojson`.
- Incremental CCC dataset (2021–2024) retrieved from Harvard Dataverse.
- U.S. county GeoJSON (FIPS-coded polygons) from Plotly’s public dataset.

### 1.2 Pipeline Overview
1. Download the CCC `.tab` (TSV) export via HTTPS (no intermediate files).
2. Filter events to the 2021 subset.
3. Normalize columns to the target schema (`event_id`, `event_date`, `event_state`, `event_city`, `event_type`, `event_source`, `geometry`).
4. Create a GeoDataFrame and spatially join it with counties to populate `event_county`.
5. Deduplicate against the local baseline on `(event_date, event_state, event_city, event_type)`.
6. Persist new rows into Postgres/PostGIS using `GeoPandas.to_postgis`.

### 1.3 Tech Stack
- Python, Pandas, GeoPandas, Shapely, Requests.
- SQLAlchemy, psycopg2, GeoAlchemy2.
- Postgres 13+ with PostGIS extension.

---

## 2. Project Layout

```text
.
├── scripts/
│   └── setup_project.sh           # bootstrap virtualenv + dependencies
├── etl/
│   ├── __init__.py
│   ├── config.py                  # URLs, local paths, database config
│   ├── data_sources.py            # data loading utilities
│   ├── transformations.py         # cleaning, spatial join, dedupe logic
│   ├── db.py                      # engine helpers and PostGIS loaders
│   └── pipeline.py                # orchestration entrypoint
├── main.py                        # CLI wrapper around the pipeline
├── requirements.txt
├── README.md
├── .gitignore
└── Data Engineer Test Dataset.geojson
```

---

## 3. Setup & Installation

### 3.1 Prerequisites
- Python 3.8+
- Postgres with the PostGIS extension enabled
- `bash` (for running the setup script on macOS/Linux)

### 3.2 Clone & Prepare

```bash
# from your preferred parent directory
git clone <your-repo-url> base_ops_etl
cd base_ops_etl

# ensure the provided GeoJSON sits at the repo root
ls "Data Engineer Test Dataset.geojson"
```

### 3.3 Run the Setup Script

```bash
chmod +x scripts/setup_project.sh
./scripts/setup_project.sh
```

This creates `.venv/`, installs dependencies from `requirements.txt`, and ensures the `etl/` package is ready. The ETL expects the Harvard Dataverse `.tab` file (TSV); adjust `DataverseConfig.file_format` if you download a different export.

### 3.4 Configure the Database Connection

Set the `DATABASE_URL` environment variable so SQLAlchemy can connect:

```bash
export DATABASE_URL="postgresql+psycopg2://user:password@localhost:5432/base_ops"
```

The pipeline will automatically create an `events` table (if needed) and append new deduplicated rows.

---

## 4. Running the ETL

```bash
cd base_ops_etl
source .venv/bin/activate

# ensure DATABASE_URL is exported (see §3.4)
python main.py
```

Logs will describe each stage (download, filter, join, dedupe, load). Errors include actionable messages for debugging.

---

## 5. Data Model & Schema

Target table: `events`

```sql
CREATE TABLE IF NOT EXISTS events (
    event_id SMALLINT,
    event_date DATE,
    event_state TEXT,
    event_county TEXT,
    event_city TEXT,
    event_type TEXT,
    event_source TEXT,
    geometry geometry(Point, 4326)
);
```

Recommended follow-ups:
- Promote `event_id` to a primary key or introduce a surrogate key.
- Index `event_date`, `(event_state, event_city)`, and `geometry` for faster filtering.
- Add `NOT NULL` constraints for required attributes.

---

## 6. Data Quality & Future Improvements

### 6.1 Acquisition
- Add retries, exponential backoff, and streaming for large CCC files.
- Parameterize the Dataverse file ID for versioned reproducibility.

### 6.2 Validation
- Capture malformed rows into quarantine tables/files.
- Enforce state abbreviations, non-null event types, and realistic coordinates.

### 6.3 Error Handling
- Route unprocessable records to an `events_error` table with error metadata.
- Provide lightweight dashboards or reports for analyst review.

### 6.4 Warehousing Strategy
- **Landing:** Raw CCC dumps (e.g., `ccc_raw_2021_2024`).
- **Staging:** Cleaned and standardized CCC events.
- **Core:** Final fact table plus supporting dimensions (locations, event types).
- **Marts:** Aggregations for dashboards and alerting.

### 6.5 Performance & Operations
- Consider running spatial joins in PostGIS for heavy volumes.
- Introduce structured logging, Prometheus-style metrics, and alerting on anomalies (e.g., days without new events).

---

## 7. Useful Links
- Crowd Counting Consortium: <https://dataverse.harvard.edu/dataverse/crowdcountingconsortium>
- CCC 2021–2024 Dataset: <https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/9MMYDI>
- Plotly FIPS County GeoJSON: <https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json>
- GeoPandas Docs: <https://geopandas.org/>
- PostGIS Docs: <https://postgis.net/documentation/>

---

## 8. Extending the Project
1. Adjust `etl/config.py` to point at different Dataverse files, switch the `.file_format` (CSV/TSV), or change the target table.
2. Modify `year_filter` or add CLI arguments to load multiple years.
3. Expand `transformations.py` with richer matching/dedup strategies or ID generation.
4. Add automated tests and CI to keep transformations reliable.

---

Copy the files to your preferred workspace, place `Data Engineer Test Dataset.geojson` alongside them, run `scripts/setup_project.sh`, export `DATABASE_URL`, and execute:

```bash
python main.py
```
