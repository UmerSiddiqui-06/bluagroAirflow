from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Task imports
from tasks.erp_to_magento.invoice_pdf_to_magento import sync_invoice_to_magento
from tasks.erp_to_magento.delivery_pdf_to_magento import sync_delivery_to_magento
from tasks.erp_to_magento.quote_pdf_to_magento import sync_quote_to_magento
from utils.logger import send_buffered_errors

default_args = {
    'owner': 'airflow',
    'depends_on_past': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=3),
    'email_on_failure': True,
    'email_on_retry': False,
}

with DAG(
    dag_id='erp_to_magento_pdf_sync',
    default_args=default_args,
    description='Sync PDF documents (invoice, delivery, quote) from ERP to Magento',
    schedule='@daily',
    start_date=datetime(2025, 7, 31),
    catchup=False,
    tags=['erp', 'magento', 'pdf'],
    max_active_runs=1,
) as dag:

    sync_invoice_task = PythonOperator(
        task_id='sync_invoice_to_magento',
        python_callable=sync_invoice_to_magento,
    )

    sync_delivery_task = PythonOperator(
        task_id='sync_delivery_to_magento',
        python_callable=sync_delivery_to_magento,
    )

    sync_quote_task = PythonOperator(
        task_id='sync_quote_to_magento',
        python_callable=sync_quote_to_magento,
    )

    send_errors_task = PythonOperator(
        task_id='send_buffered_errors',
        python_callable=send_buffered_errors,
        trigger_rule='all_success',
    )

    # Set the task sequence
    sync_invoice_task >> sync_delivery_task >> sync_quote_task >> send_errors_task
