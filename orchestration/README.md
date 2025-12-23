# Orchestration options

You may choose **Prefect** or **Airflow**. Provide either a working flow/DAG or a clearly structured pseudo-implementation.

## Prefect
- File: `prefect_flow.py`
- Run locally with `python orchestration/prefect_flow.py` (this invokes `src/pipeline.py`).
- Include retries/backoff, timeout, params, and a small artifact/log.

## Airflow
- File: `airflow_dag.py`
- You do not need to run a full Airflow stack. If you have Airflow, drop the file into your DAGs folder to test locally.
- The DAG calls `src/pipeline.py` and sets retries/backoff, schedule, timeout, and tags.



## What to submit here
- A **Prefect flow** *or* an **Airflow DAG** that triggers your pipeline daily.
- Include **retries/backoff**, a **timeout**, and a **parameter** for date range.
- Log a simple **artifact** (e.g., row counts or duration).
- If you cannot run the scheduler locally, structure the code clearly and add comments indicating intended behavior.

> Do not spend time containerizing; clarity over completeness.
