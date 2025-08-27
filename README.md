# Uptime Report API

A FastAPI service that ingests store status data from CSV files and generates uptime/downtime reports based on business hours and timezone-aware calculations.

## Features

- **CSV Data Ingestion**: Loads store status, business hours, and timezone data from CSV files
- **Business Hours Calculation**: Computes uptime/downtime only within configured business hours
- **Timezone Support**: Handles multiple timezones with DST awareness
- **Step/Hold Interpolation**: Uses right-continuous step interpolation for status changes
- **Background Processing**: Generates reports asynchronously
- **REST API**: Simple endpoints to trigger and retrieve reports

## Interpolation Policy

The system uses a step/hold interpolation policy:

1. **Right-continuous step**: Status remains constant until the next poll
2. **Carry-back rule**: If no poll exists before an interval start, the earliest poll inside/after the interval is carried backward
3. **Default inactive**: Stores with no polls are treated as inactive during business hours

### Example Calculation

For business hours 09:00-12:00 with polls at 10:14 (active) and 11:15 (inactive):

- 09:00-10:14: active (carry-back from 10:14) = 74 minutes uptime
- 10:14-11:15: active = 61 minutes uptime
- 11:15-12:00: inactive = 45 minutes downtime

**Total**: 135 minutes uptime, 45 minutes downtime

## Setup Instructions

### 1. Create Virtual Environment

```bash
python -m venv .venv
```

**On Windows (PowerShell):**
```powershell
.venv\Scripts\Activate.ps1
```

**On macOS/Linux:**
```bash
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Load Data

```bash
python ingest.py
```

This will:
- Create the SQLite database
- Load data from `C:\Users\HP\Downloads\store-monitoring-data\`
- Display summary of loaded data

**Note**: The ingestion process may take several minutes due to the large size of the store_status.csv file (134MB).

### 4. Start the API Server

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The API will be available at `http://127.0.0.1:8000`

## API Endpoints

### POST /trigger_report

Triggers a new report generation.

**Response:**
```json
{
  "report_id": "b7d9c6e2-3f7b-4d1c-9a8f-1f2e3d4c5b6a"
}
```

### GET /get_report?report_id=<id>

Gets report status or downloads the completed CSV.

**Responses:**

- **Running**: `{"status": "Running"}`
- **Complete**: Returns CSV file for download
- **Failed**: `{"status": "Failed", "error": "error message"}`
- **Not Found**: 404 error

## Usage Example

```bash
# Trigger a report
curl -X POST "http://127.0.0.1:8000/trigger_report"

# Check status (replace with actual report_id)
curl "http://127.0.0.1:8000/get_report?report_id=b7d9c6e2-3f7b-4d1c-9a8f-1f2e3d4c5b6a"

# Download completed report
curl "http://127.0.0.1:8000/get_report?report_id=b7d9c6e2-3f7b-4d1c-9a8f-1f2e3d4c5b6a" -o report.csv
```

## Input CSV Formats

Data Source: Place the downloaded CSV files in a folder named store-monitoring-data inside the project root


### store_status.csv
```csv
store_id,timestamp_utc,status
b5d0a65d-6d54-47aa-95e9-9312f0353326,2024-10-03 23:33:20.412748 UTC,active
a792089b-e23d-435f-bc18-113b7cc95e11,2024-10-03 23:33:36.781143 UTC,active
```

### menu_hours.csv (Business Hours)
```csv
store_id,dayOfWeek,start_time_local,end_time_local
d84a4552-3668-4075-ad1d-16840294f818,1,00:00:00,00:01:00
d84a4552-3668-4075-ad1d-16840294f818,4,00:00:00,00:01:00
```

**Notes:**
- `dayOfWeek`: 0=Monday, 6=Sunday
- Cross-midnight intervals are supported
- Missing entries = 24x7 operation

### timezones.csv
```csv
store_id,timezone_str
f6e4d870-a273-49cf-be4d-1bf529e26ff3,America/Boise
273c2570-da54-4526-ab33-175e4d7a1609,America/Boise
```

**Notes:**
- Uses IANA timezone names
- Missing entries default to America/Chicago

## Output CSV Format

```csv
store_id,uptime_last_hour(in minutes),uptime_last_day(in hours),uptime_last_week(in hours),downtime_last_hour(in minutes),downtime_last_day(in hours),downtime_last_week(in hours)
S1,45,20.50,110.25,15,3.50,7.75
```

## Time Windows

- **Last Hour**: (now - 1 hour, now] in minutes
- **Last Day**: (now - 24 hours, now] in hours (2 decimal places)
- **Last Week**: (now - 7 days, now] in hours (2 decimal places)

Where "now" = maximum timestamp_utc in store_status.csv

## Edge Cases Handled

- **Cross-midnight business hours**: Split into date-based intervals
- **DST transitions**: Proper timezone conversion using pytz
- **Missing business hours**: Assume 24x7 operation
- **Missing timezones**: Default to America/Chicago
- **No polls**: Treat as inactive during business hours
- **Sparse polls**: Apply step/hold interpolation with carry-back/forward

## Running Tests

```bash
pytest -q
```

Tests cover:
- Interpolation logic with various scenarios
- API endpoint functionality
- Cross-midnight business hours
- DST boundary handling

## Project Structure

```
├── main.py                 # FastAPI application
├── db.py                   # Database configuration
├── models.py               # SQLAlchemy models
├── ingest.py               # CSV data ingestion (uses your data files)
├── report_generator.py     # Core report generation logic
├── time_utils.py           # Timezone and business hours utilities
├── requirements.txt        # Python dependencies
├── samples/                # Sample files (for reference)
│   ├── store_status.csv    # Sample data format
│   ├── business_hours.csv  # Sample data format
│   ├── store_timezones.csv # Sample data format
│   └── report_sample.csv   # Example output format
├── tests/                  # Unit tests
│   ├── test_interpolation.py
│   └── test_api.py
└── reports/                # Generated report files (created at runtime)
```

**Data Source**: `C:\Users\HP\Downloads\store-monitoring-data\`
- `store_status.csv` (134MB) - Store polling data
- `menu_hours.csv` (1.9MB) - Business hours configuration
- `timezones.csv` (238KB) - Store timezone configuration

## Assumptions

1. **"Now" timestamp**: Uses maximum timestamp_utc from store_status.csv
2. **Missing business hours**: Store operates 24x7
3. **Missing timezone**: Defaults to America/Chicago
4. **No polls**: Store treated as inactive during business hours
5. **Duplicate timestamps**: Last record wins (deterministic by insertion order)

## Future Improvements
Move from SQLite to a more scalable database like PostgreSQL
Add background job support so large reports don’t block the app
Allow re-running only updated stores instead of scanning everything
Add Prometheus metrics tooo





//Manit Gera

