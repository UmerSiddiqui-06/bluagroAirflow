from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

from utils.logger import logger
from utils.dag_run_time import store_successful_run_time
from utils.logger import send_buffered_errors

# Load .env variables (for DB, Magento keys, etc.)
load_dotenv()

# --- Import the actual sync function ---
from tasks.erp_to_magento.order_to_magento import sync_order_to_magento
from tasks.erp_to_magento.invoice_to_magento import sync_invoice_to_magento

# --- Airflow Default Arguments ---
default_args = {
    'owner': 'airflow',
    'depends_on_past': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
    'email_on_failure': True,
    'email_on_retry': False,
}

# --- DAG Definition ---
with DAG(
    dag_id='erp_sales_documents_to_magento',
    default_args=default_args,
    description='Sync ERP Sales Orders (DocumentType=8) to Magento',
    schedule='@daily',
    start_date=datetime(2025, 7, 18),
    catchup=False,
    max_active_runs=1,
    tags=['erp', 'magento', 'sales'],
) as dag:

    sync_order_task = PythonOperator(
        task_id='sync_order_to_magento',
        python_callable=sync_order_to_magento,
        provide_context=True,
    )

    sync_invoice_task = PythonOperator(
        task_id='sync_invoice_to_magento',
        python_callable=sync_invoice_to_magento,
        provide_context=True,
    )

    store_success_time_task = PythonOperator(
        task_id='store_successful_run_time',
        python_callable=store_successful_run_time,
        trigger_rule='all_success',
    )

    send_buffered_errors_task = PythonOperator(
        task_id='send_buffered_errors',
        python_callable=send_buffered_errors,
        trigger_rule='all_success',
    )

    # Set task dependencies
    sync_order_task >> sync_invoice_task >> syncstore_success_time_task >> send_buffered_errors_task
