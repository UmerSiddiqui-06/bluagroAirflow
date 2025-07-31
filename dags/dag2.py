from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

from utils.logger import logger

# Load environment variables
load_dotenv()

# --- Task Imports ---
from tasks.magento_to_SMB.customer_group_to_erp import sync_customer_group_to_erp
from tasks.magento_to_SMB.company_to_erp import sync_company_to_erp
from tasks.magento_to_SMB.customer_to_erp import sync_customer_to_erp
from tasks.magento_to_SMB.customer_reference_to_erp import sync_custom_reference_to_erp
from utils.dag_run_time import store_successful_run_time
from utils.logger import send_buffered_errors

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
    schedule='@daily',
    start_date=datetime(2025, 7, 18),
    catchup=False,
    tags=['magento', 'erp'],
    max_active_runs=1,
) as dag:

    sync_customer_group_task = PythonOperator(
        task_id='sync_customer_group_to_erp',
        python_callable=sync_customer_group_to_erp,
    )

    sync_company_task = PythonOperator(
        task_id='sync_company_to_erp',
        python_callable=sync_company_to_erp,
    )

    sync_customer_task = PythonOperator(
        task_id='sync_customer_to_erp',
        python_callable=sync_customer_to_erp,
    )

    sync_custom_reference_task = PythonOperator(
        task_id='sync_custom_reference_to_erp',
        python_callable=sync_custom_reference_to_erp,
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
    sync_customer_group_task >> sync_company_task >> sync_customer_task >> sync_custom_reference_task >> store_success_time_task >> send_buffered_errors_task
