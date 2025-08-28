from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv('./app/.env')

# --- Task Imports ---
from app.tasks.magento_to_SMB.sync_unified import sync_unified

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
    dag_id='magento_to_erp_sync',
    default_args=default_args,
    description='Sync Magento entities to ERP',
    tags=['magento', 'erp'],
    max_active_runs=1,
) as dag:

    sync_unified_task = PythonOperator(
        task_id='sync_unified',
        python_callable=sync_unified,
        dag=dag,
    )