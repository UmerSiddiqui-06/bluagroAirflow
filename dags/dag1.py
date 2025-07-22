from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import json
import os
from decimal import Decimal
from collections import namedtuple
from dotenv import load_dotenv
from airflow.utils.state import State
from airflow.models import DagRun

from utils.dag_run_time import store_last_run_time
from utils.logger import logger
# Load environment variables
load_dotenv()

# --- App Code Imports ---
from core.core_utils.infer_gender import infer_gender
from core.database_helper import DatabaseHelper
from core.api_client import MagentoAPIClient
from core.api_client_helper import ApiClientHelper

# --- Task Imports ---
from tasks.customersubfamily_to_customergroup import sync_customersubfamily_to_magento
from tasks.customer_to_magento import sync_customer_to_magento
# --- Setup ---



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
    description='Sync ERP customers to Magento',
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

    sync_customers_task = PythonOperator(
        task_id='sync_customer_to_magento',
        python_callable=sync_customer_to_magento,
    )
    
    store_success_time_task = PythonOperator(
        task_id='store_successful_run_time',
        python_callable=store_successful_run_time,
        trigger_rule='all_success',
    )

    # Set the task dependencies
    sync_subfamilies_task >> sync_customers_task >> store_success_time_task

# If you need to run this directly for testing
if __name__ == "__main__":
    sync_customersubfamily_to_magento()
    # sync_customer_to_magento()

