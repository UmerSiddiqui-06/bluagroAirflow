from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv('./app/.env')

# --- Task Imports ---
from app.tasks.erp_to_magento.sync_unified import sync_unified

# --- Airflow DAG Configuration ---
default_args = {
    'owner': 'airflow',
    'depends_on_past': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
    'email_on_failure': True,
    'email_on_retry': False,
}

with DAG(
    dag_id='erp_to_magento_sync',
    default_args=default_args,
    description='Sync ERP to Magento',
    tags=['erp', 'magento'],
    max_active_runs=1,
) as dag:
    # --- Tasks ---
    sync_unified_task = PythonOperator(
        task_id='sync_unified',
        python_callable=sync_unified,
        dag=dag,
    )