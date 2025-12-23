# Data Platform Assessment — Candidate README

This README is the **runbook** for running the solution end-to-end.

---

## 1) Quickstart

### Prerequisites
- Python 3.9+ (tested with 3.11)
- pip (Python package manager)
- Terraform 1.5+ (for IaC validation only)

### Installation

```bash
# Clone the repo (if not already done)
cd blackdoglabs_data_platform_eng_assessment

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Environment Variables (optional)
No environment variables are required for local execution. The pipeline uses sample data from `sample_data/`.

---

## 2) Run the Pipeline

### Direct execution
```bash
# Run the main pipeline
python src/pipeline.py
```

**Expected output:**
```
2025-12-23 10:00:00 - INFO - Starting pipeline: build_curated_output
2025-12-23 10:00:00 - INFO - Step 1: Ingesting data sources...
...
2025-12-23 10:00:01 - INFO - Pipeline complete: Generated X curated rows
✓ Wrote X rows to /path/to/curated_daily_customer_metrics.csv
```

**Output file:** `curated_daily_customer_metrics.csv` in the project root.

### Sample output format
| customer_id | day | country | segment | revenue | order_count | event_count |
|-------------|-----|---------|---------|---------|-------------|-------------|
| 101 | 2025-09-10 | US | premium | 120.50 | 1 | 1 |
| 102 | 2025-09-10 | IN | standard | 55.00 | 1 | 1 |

---

## 3) Orchestration

### Chosen Tool: **Prefect**

### How to trigger locally
```bash
# Run with default date (today)
python orchestration/prefect_flow.py

# Run with specific date
python orchestration/prefect_flow.py 2025-09-10
```

### Configuration
| Feature | Location | Details |
|---------|----------|---------|
| Retries | `@task(retries=2, retry_delay_seconds=30)` | 2 retries with 30s backoff |
| Timeout | `@flow(timeout_seconds=60*20)` | 20-minute flow timeout |
| Date param | `daily_flow(run_date="YYYY-MM-DD")` | Optional date override |
| Tags | `tags=["etl", "daily"]` | For filtering in Prefect UI |

### Where to see logs/artifacts
- **Logs:** Console output (stdout) + Prefect task logs
- **Artifacts:** Created via `create_markdown_artifact()` and `create_table_artifact()`
  - View in Prefect UI under Artifacts tab (requires Prefect server)
- **Output files:** `curated_daily_customer_metrics_<date>.csv`

### Deployment (for scheduled runs)
```bash
# Build deployment with daily schedule
prefect deployment build orchestration/prefect_flow.py:daily_flow \
    --name daily-etl \
    --cron "0 2 * * *" \
    --tag daily --tag etl

# Apply deployment
prefect deployment apply daily_flow-deployment.yaml
```

---

## 4) Terraform / IaC

### What would be created
| Resource | Name | Purpose |
|----------|------|---------|
| Resource Group | `bdldata-dev-rg` | Container for all resources |
| Storage Account | `bdldatadevstore` | Data Lake Gen2 for pipeline data |
| Containers | `raw`, `curated`, `processed` | Bronze/Silver/Gold data layers |
| Managed Identity | `bdldata-dev-pipeline-mi` | Service identity for pipeline execution |
| RBAC Assignments | Per-container | Least-privilege blob access |
| Lifecycle Policy | Archive rules | Cost optimization via tiering |

### Least-privilege rationale
- **Storage Blob Data Contributor** scoped to specific containers (not account-wide)
- Pipeline identity can read/write blobs but cannot manage storage settings
- Separate read-only role available for analytics users

### Validate Terraform
```bash
cd infra/terraform

# Initialize
terraform init

# Validate syntax
terraform validate

# Plan (requires Azure credentials)
terraform plan -var="environment=dev"
```

### State & Workspaces
- **Remote state:** Configured for Azure Blob Storage backend (see `main.tf` comments)
- **Workspaces:** Use `terraform workspace` for dev/staging/prod isolation
- State files stored as: `env:<workspace>/data-platform.tfstate`

---

## 5) Tests

### Run tests
```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=src
```

### What they cover
- **DQ functions:** `check_nulls`, `check_duplicates`, `validate_data_types`
- **Transformations:** `safe_float`, `safe_int`, `parse_timestamp`, `extract_date`
- **I/O:** `read_csv`, `read_ndjson` with malformed input handling
- **Integration:** `build_curated_output()` returns expected structure

**Test count:** ~25 test cases across 10 test classes.

---

## 6) Assumptions & Decisions

### Schema drift handling
- NDJSON reader catches `JSONDecodeError` and skips malformed lines
- `get_nested_value()` returns defaults for missing keys in `metadata_json`
- New fields in events don't break parsing (additive changes safe)

### Data quality approach
- **Soft checks:** Log warnings for nulls/duplicates but don't fail the pipeline
- **Hard checks:** Type validation errors are logged; critical failures raise exceptions
- Allows pipeline to complete with partial data issues for investigation

### Revenue calculation
- Only `status='paid'` orders contribute to revenue
- Revenue = `total_amount` from orders table (not recalculated from items)

### Partitioning/indexing (SQL)
- `fact_orders` partitioned by `order_date_key` for efficient time-range queries
- Clustered by `customer_id` for customer-centric analytics
- Composite index `(order_date_key, customer_id)` for common query patterns

---

## 7) Known Limitations & Next Steps

### Gaps to close with more time
- [ ] Add end-to-end integration tests with mocked data
- [ ] Implement actual Azure Blob Storage writes (currently local CSV)
- [ ] Add data lineage tracking (e.g., OpenLineage)
- [ ] Implement backfill functionality for historical date ranges

### Hardening/scaling ideas
- **Incremental processing:** Track watermarks to process only new data
- **Parallel execution:** Use Prefect's `task.map()` for processing multiple files
- **Data contracts:** Define schemas with Pydantic or Pandera for validation
- **Monitoring:** Add Prometheus metrics export and Grafana dashboards
- **CI/CD:** GitHub Actions for test + `terraform plan` on PR

---

## File Structure

```
├── README.md              # This runbook
├── answers.md             # Written responses (Tasks 4-6)
├── WORKLOG.md             # Time tracking & AI usage log
├── requirements.txt       # Python dependencies
├── sample_data/           # Input data files
│   ├── customers.csv
│   ├── events.ndjson
│   ├── order_items.csv
│   └── orders.csv
├── sql/
│   └── queries.sql        # SQL queries and DDL (Task 1)
├── src/
│   └── pipeline.py        # Main pipeline code (Task 2)
├── tests/
│   └── test_pipeline.py   # Unit tests (Task 2)
├── orchestration/
│   └── prefect_flow.py    # Prefect flow (Task 3)
└── infra/terraform/
    ├── main.tf            # Infrastructure definition (Task 3)
    ├── variables.tf       # Input variables
    └── outputs.tf         # Output values
```

---

*Full instructions in `candidate_brief.md`*
