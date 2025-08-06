from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv
from airflow.models import DagRun

from utils.logger import logger
# Load environment variables
load_dotenv()

# --- App Code Imports ---
from core.core_utils.infer_gender import infer_gender
from core.erp_database_client import ERPDatabaseClient
from core.magento_api_client import MagentoAPIClient

# --- Task Imports ---
from tasks.erp_to_magento.customersubfamily_to_magento import sync_customersubfamily_to_magento
from tasks.erp_to_magento.contact_to_magento import sync_contact_to_magento
from tasks.erp_to_magento.customer_to_magento import sync_customer_to_magento
from tasks.erp_to_magento.thirdreference_to_magento import sync_third_reference_to_magento
from utils.dag_run_time import store_successful_run_time
from utils.logger import send_buffered_errors
# --- Setup ---

# make hello.txt file
with open('hello.txt', 'w') as f:
    f.write('hello')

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
    schedule='@daily',
    start_date=datetime(2025, 7, 18),
    catchup=False,
    tags=['erp', 'magento'],
    max_active_runs=1,
) as dag:

    sync_subfamilies_task = PythonOperator(
        task_id='sync_customersubfamily_to_magento',
        python_callable=sync_customersubfamily_to_magento,
    )
    # sync_contact_to_magento_task = PythonOperator(
    #     task_id='sync_contact_to_magento',
    #     python_callable=sync_contact_to_magento,
    # )
    # sync_customer_to_magento_task = PythonOperator(
    #     task_id='sync_customer_to_magento',
    #     python_callable=sync_customer_to_magento,
    # )
    # sync_third_reference_to_magento_task = PythonOperator(
    #     task_id='sync_third_reference_to_magento',
    #     python_callable=sync_third_reference_to_magento,
    # )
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

    # Set the task dependencies
    # sync_subfamilies_task >> sync_contact_to_magento_task >> sync_customer_to_magento_task >> sync_third_reference_to_magento_task >> store_success_time_task >> send_buffered_errors_task
    sync_subfamilies_task >> store_success_time_task >> send_buffered_errors_task
