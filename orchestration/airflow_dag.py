# orchestration/airflow_dag.py
# Minimal Airflow DAG illustrating retries/backoff, params, and logging.
# This is illustrative; you do not need to run a full Airflow stack.
# If you have Airflow locally, drop this file into your DAGs folder.

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator

def run_pipeline(**context):
    import subprocess, sys
    # Invoke the same pipeline used by the Prefect example
    result = subprocess.run([sys.executable, "src/pipeline.py"], capture_output=True, text=True)
    print(result.stdout)
    if result.returncode != 0:
        print(result.stderr)
        raise RuntimeError("pipeline failed")

default_args = {
    "owner": "candidate",
    "retries": 2,
    "retry_delay": timedelta(seconds=30),
}

with DAG(
    dag_id="daily_data_pipeline_airflow",
    default_args=default_args,
    start_date=datetime(2025, 1, 1),
    schedule_interval="@daily",
    catchup=False,
    dagrun_timeout=timedelta(minutes=20),
    tags=["assessment", "daily"],
) as dag:

    run_task = PythonOperator(
        task_id="run_pipeline",
        python_callable=run_pipeline,
        op_kwargs={"run_date": "{{ ds }}"},
    )

    run_task
