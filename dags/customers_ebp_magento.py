from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# --- Task Imports ---
from app.tasks.erp_to_magento.customersubfamily_to_magento import sync_customersubfamily_to_magento
from app.tasks.erp_to_magento.contact_to_magento import sync_contact_to_magento
from app.tasks.erp_to_magento.customer_to_magento import sync_customer_to_magento
from app.tasks.erp_to_magento.thirdreference_to_magento import sync_third_reference_to_magento
from app.tasks.cleanup.cleanup_stale_magento_customers import cleanup_stale_magento_customers
from app.tasks.cleanup.cleanup_stale_magento_companies import cleanup_stale_magento_companies
from app.utils.dag_run_time import store_successful_run_time
from app.utils.logger import send_buffered_alerts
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
    # cleanup_stale_magento_companies_task = PythonOperator(
    #     task_id='cleanup_stale_magento_companies',
    #     python_callable=cleanup_stale_magento_companies,
    # )
    # cleanup_stale_magento_customers_task = PythonOperator(
    #     task_id='cleanup_stale_magento_customers',
    #     python_callable=cleanup_stale_magento_customers,
    # )
    # sync_third_reference_to_magento_task = PythonOperator(
    #     task_id='sync_third_reference_to_magento',
    #     python_callable=sync_third_reference_to_magento,
    # )
    # store_success_time_task = PythonOperator(
    #     task_id='store_successful_run_time',
    #     python_callable=store_successful_run_time,
    #     trigger_rule='all_success',
    # )
    # send_buffered_alerts_task = PythonOperator(
    #     task_id='send_buffered_alerts',
    #     python_callable=send_buffered_alerts,
    #     trigger_rule='all_success',
    # )

    # Set the task dependencies
    sync_subfamilies_task #>> sync_contact_to_magento_task >> sync_customer_to_magento_task >> cleanup_stale_magento_companies_task >> cleanup_stale_magento_customers_task >> sync_third_reference_to_magento_task >> store_success_time_task >> send_buffered_alerts_task
