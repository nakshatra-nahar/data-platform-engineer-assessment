# Candidate Brief — Data Platform Engineer Assessment (Remote)

**Timebox:** ~2 hours of focused work (+ completely optional 3–5 min screen recording)
- Time taken to configure your environment doesn't count, but please note it in the `WORKLOG.md`

**Window:** 48 hours from when you receive this brief (or longer if needed, just let us know)

**Submission:** Repo link or zip containing:
- `README.md` (how to run your solution — your runbook)
- `sql/`, `src/`, `orchestration/`, `infra/`, `tests/`
- `answers.md` (short written responses)
- `WORKLOG.md` (time spent + AI usage: where/how - doesn't need to be a perfect accounting, just time per task number is helpful)
  - **Don't just slap the whole zip into chatgpt and tell it to solve it/do each task.**
  - Do this like you would real work to a reasonable extent. Ideally, AI can help you with a component of a task at a time. Remember you need to be able to explain your answers when we connect.

**Tooling:** Python 3.x and SQL of your choice. **Azure preferred** (AWS OK). **Prefect preferred** (Airflow/Dagster OK). **Terraform required** (plan-ready or pseudo-HCL, no need to deploy).

**AI policy:** Use AI assistants to accelerate, but log usage in `WORKLOG.md` and ensure the code is yours.
- Please try to comment/indicate the stuff you write vs. AI output
---

## Data model (provided)
Small sample dataset is under `sample_data/`:
- `orders.csv` — `(order_id, customer_id, order_ts, status, total_amount)`
- `order_items.csv` — `(order_id, sku, qty, unit_price)`
- `customers.csv` — `(customer_id, email, country, created_ts)`
- `events.ndjson` — `(event_id, customer_id, ts, event_type, metadata_json)`

You may augment data if useful (20–100 rows total is fine).

---

## Tasks (complete within ~2 hours)

### 1) SQL & Modeling
- **T1.1**: Top 5 SKUs by **revenue** in the **last 7 days**.
- **T1.2**: Identify **late-arriving orders** vs a **15-minute SLA** (describe how you link events→orders).
- **T1.3**: DDL for a `fact_orders` table with PK/UK, useful indexes, and a note on partitioning/clustering.  
Place queries/DDL in `sql/queries.sql` with brief comments. If you can’t execute, add `EXPLAIN`-style commentary.

### 2) Python Pipeline
Implement a small **ingest → transform → write** pipeline:
- Read the sample sources (CSV + NDJSON + a tiny API stub you create).
- Tolerate **schema drift** (e.g., a new field in `events.metadata_json` shouldn’t break runs).
- Emit a curated output (e.g., daily orders + revenue + event_count per customer).
- Include basic **data-quality checks** (e.g., null/dup detection) and **unit tests** for at least two functions.

### 3) Orchestration & IaC
- **Orchestration:** Build a **daily** Prefect flow **or** Airflow DAG with:
  - retries/backoff, a timeout, tags, and a **date parameter**
  - task-level logging and a simple **result artifact** (e.g., row counts)
  > If you want to change the file structure, feel free
- **Terraform:** Author minimal IaC that provisions:
  - **Azure:** Storage Account + container + least-privilege access (or)
  - **AWS:** S3 bucket + IAM role/policy with least privilege
    - If you are choosing AWS, take an extra 15 minutes to scaffold like we did for Azure.
  - Include variables, outputs, and a 2–3 line note on **state** and **workspaces**.
  - Don't deploy it, just ensure it's plan-ready.

### 4) APIs & Auth (short design)
In `answers.md`, design a REST endpoint to retrieve **daily revenue**:
- Params: `start_date`, `end_date`, `country`, `page`, `page_size`
- JSON response shape + pagination strategy
- Auth approach (OAuth2/OIDC/JWT) and where **idempotency** matters for writes

### 5) Observability & Reliability (short design)
In `answers.md`:
- Logs/metrics/traces you’d emit
- **Two SLOs** (with thresholds) and why they matter
- A brief **runbook** (3–5 bullets) for first steps on a failed run; include notes on **retries vs replay**

### 6) Written Scenario
In `answers.md` (≤200 words): choose **CDC** or **batch** for orders ingestion and justify:
- Cost considerations
- Operability and failure modes
- Governance/PII implications

---

## What to submit
- `README.md` (your runbook with exact steps to run your solution)
- `WORKLOG.md` (time spent; where/how you used AI)
- Code/SQL/tests and `answers.md`

**Optional:** Share an unlisted **Loom** (≤3 min) walking through one successful run, where to see logs/artifacts, and a quick design call-out. No sensitive data.

---

## Getting started
- Templates are blank on purpose — please write your own SQL & short responses.  
- The Python/Orchestration/Terraform files are **scaffolds** to save setup time; reorganize if you prefer. Feel free to add dependencies as needed.
- Orchestration examples: `orchestration/prefect_flow.py`, `orchestration/airflow_dag.py`.  
- Terraform shouldn't be deployed, just **plan-ready**; explain what would be provisioned.

Thanks for taking the time — we’re looking forward to your solution!
