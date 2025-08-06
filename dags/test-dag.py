from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime

import logging
from datetime import datetime

def write_file():
    logging.info("write_file() called at %s", datetime.now())

    with open("/home/ubuntu/airflow/dags/my_output.txt", "w") as f:
        f.write(f"Hello from Airflow at {datetime.now()}")



with DAG(
    dag_id="write_file_dag",
    start_date=datetime(2023, 1, 1),
    schedule_interval=None,
    catchup=False,
) as dag:
    t1 = PythonOperator(
        task_id="write_to_file",
        python_callable=write_file,
    )
