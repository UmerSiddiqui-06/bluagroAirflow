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

# Load environment variables
load_dotenv()

# --- App Code Imports ---
from utils.logger import setup_logger
from utils.infer_gender import infer_gender
from utils.mssql_database import MSSQLDatabase
from utils.magento_api_client import MagentoAPIClient
from utils.magento_api_helper import ApiHelper

# --- Setup ---
logger = setup_logger('DAG1.log')

CustomerRecord = namedtuple('CustomerRecord', [
    'Name', 'MainDeliveryContact_Email', 'MainInvoicingAddress_Address1',
    'MainInvoicingAddress_Address2', 'MainInvoicingAddress_Address3', 'MainInvoicingAddress_Address4',
    'MainInvoicingAddress_ZipCode', 'MainInvoicingAddress_City', 'MainInvoicingAddress_State',
    'MainInvoicingAddress_CountryIsoCode', 'MainInvoicingContact_Phone','MainInvoicingContact_CellPhone',
    'MainInvoicingContact_Email',
    'SubFamilyId', 'IntracommunityVATNumber', 'SIREN',
    'MainDeliveryAddress_Address1', 'MainDeliveryAddress_Address2',
    'MainDeliveryAddress_Address3', 'MainDeliveryAddress_Address4',
    'MainDeliveryAddress_ZipCode', 'MainDeliveryAddress_City',
    'MainDeliveryAddress_CountryIsoCode', 'MainDeliveryAddress_State',
    'MainDeliveryContact_Civility', 'MainDeliveryContact_FirstName',
    'MainDeliveryContact_Name', 'MainDeliveryContact_Phone',
    'MainDeliveryContact_CellPhone', 'MainDeliveryContact_Email_2',
    'SettlementModeId', 'xx_Seuil_frais_de_port_gratuit_web',
    'sysModifiedDate'
])

# --- Helpers ---
class CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)

def get_last_dag_run_successful_date(dag_id):
    """
    Get the execution date of the last successful run of the DAG
    
    Args:
        dag_id: The ID of the DAG to check
        
    Returns:
        datetime or None: The execution date of the last successful run, or None if no successful runs exist
    """
    try:
        # Get all dag runs for this DAG, ordered by execution date (descending)
        dag_runs = DagRun.find(dag_id=dag_id)
        
        if not dag_runs:
            logger.info(f"No DAG runs found for {dag_id}")
            return None
            
        # Filter for successful runs and get the most recent one
        successful_runs = [
            dr for dr in dag_runs 
            if dr.state == State.SUCCESS and dr.execution_date is not None
        ]
        
        if not successful_runs:
            logger.info(f"No successful runs found for {dag_id}")
            return None
            
        # Get the run with the latest execution date
        last_successful_run = max(successful_runs, key=lambda x: x.execution_date)
        logger.info(f"Last successful run found with execution_date: {last_successful_run.execution_date}")
        return last_successful_run.execution_date
        
    except Exception as e:
        logger.error(f"Error getting last successful DAG run: {str(e)}", exc_info=True)
        return None

# --- Payload Generators ---
def generate_customer_payload(record):
    return {
        "email": record.MainDeliveryContact_Email,
        "firstname": record.MainDeliveryContact_FirstName,
        "lastname": record.MainDeliveryContact_Name,
        "prefix": record.MainDeliveryContact_Civility,
        "gender": infer_gender(record.MainDeliveryContact_Civility),
        "custom_attributes": [
            {"attribute_code": "modalite_paiement", "value": str(record.SettlementModeId)},
            {"attribute_code": "franco_port", "value": str(int(record.xx_Seuil_frais_de_port_gratuit_web))}
        ]
    }

def generate_shipping_address_payload(record):  
    return {
        "customer_id": ApiHelper.contact_email_to_customer_id(record.MainDeliveryContact_Email),
        "firstname": record.MainDeliveryContact_FirstName,
        "lastname": record.MainDeliveryContact_Name,
        "prefix": record.MainDeliveryContact_Civility,
        "telephone": record.MainDeliveryContact_Phone or record.MainDeliveryContact_CellPhone,
        "street": [
            record.MainDeliveryAddress_Address1,
            record.MainDeliveryAddress_Address2,
            record.MainDeliveryAddress_Address3,
            record.MainDeliveryAddress_Address4,
        ],
        "postcode": record.MainDeliveryAddress_ZipCode,
        "city": record.MainDeliveryAddress_City,
        "region": {
            "region": record.MainDeliveryAddress_State
        },
        "country_id": record.MainDeliveryAddress_CountryIsoCode,
        "custom_attributes": [
            {
                "attribute_code": "email_contact",
                "value": record.MainDeliveryContact_Email
            }
        ],
        "company": record.Name,
        "vat_id": record.IntracommunityVATNumber,
        "default_shipping": True
    }

def generate_billing_address_payload(record):
    return {
        "customer_id": ApiHelper.contact_email_to_customer_id(record.MainDeliveryContact_Email),
        "firstname": record.MainDeliveryContact_FirstName,
        "lastname": record.MainDeliveryContact_Name,
        "prefix": record.MainDeliveryContact_Civility,
        "telephone": record.MainDeliveryContact_Phone or record.MainDeliveryContact_CellPhone,
        "street": [
            record.MainInvoicingAddress_Address1,
            record.MainInvoicingAddress_Address2,
            record.MainInvoicingAddress_Address3,
            record.MainInvoicingAddress_Address4,
        ],
        "postcode": record.MainInvoicingAddress_ZipCode,
        "city": record.MainInvoicingAddress_City,
        "region": {
            "region": record.MainInvoicingAddress_State
        },
        "country_id": record.MainInvoicingAddress_CountryIsoCode,
        "custom_attributes": [
            {
                "attribute_code": "email_contact",
                "value": record.MainDeliveryContact_Email
            }
        ],
        "company": record.Name,
        "vat_id": record.IntracommunityVATNumber,
        "default_billing": True
    }

def generate_company_payload(record):
    return {
        "company_name": record.Name,
        "legal_name": record.Name,
        "super_user_id": ApiHelper.contact_email_to_customer_id(record.MainDeliveryContact_Email),
        "company_email": record.MainInvoicingContact_Email,
        "telephone": record.MainInvoicingContact_Phone or record.MainInvoicingContact_CellPhone,
        "vat_id": record.IntracommunityVATNumber,
        "customer_group_id": ApiHelper.CustomerSubFamily_caption_to_CustomerGroup_id(
            db.get_customersubfamily_caption(record.SubFamilyId)
        ),
        "street": [
            record.MainInvoicingAddress_Address1,
            record.MainInvoicingAddress_Address2,
            record.MainInvoicingAddress_Address3,
            record.MainInvoicingAddress_Address4,
        ],
        "postcode": record.MainInvoicingAddress_ZipCode,
        "city": record.MainInvoicingAddress_City,
        "country_id": record.MainInvoicingAddress_CountryIsoCode,
        "extension_attributes": {
            "amcompany_custom_attributes": {
                "_1747233074347_347": record.SIREN
            }
        }
    }

def generate_customer_group_payload(subfamily_id, caption):
    return {
        "code": caption,
        "tax_class_id": 3  # Typically 3 for customer groups (verify for your Magento)
    }
# --- Send Functions ---
def send_customer_payload(payload):
    status = ApiHelper.check_payload_status('customer', payload)
    if status == -1:
        logger.info("Creating customer...")
        MagentoAPIClient.create_customer(payload)
        logger.info("Customer created successfully")
    elif status == 1:
        logger.info("Updating customer...")
        MagentoAPIClient.update_customer(payload)
        logger.info("Customer updated successfully")

def send_address_payload(payload):
    typ = 'shipping_address' if payload.get('default_shipping') else 'billing_address'
    status = ApiHelper.check_payload_status(typ, payload)
    if status == -1:
        logger.info(f"Creating {typ}...")
        MagentoAPIClient.create_customer_address(payload)
        logger.info(f"{typ} created successfully")
    elif status == 1:
        logger.info(f"Updating {typ}...")
        MagentoAPIClient.update_customer_address(payload)
        logger.info(f"{typ} updated successfully")

def send_company_payload(payload):
    status = ApiHelper.check_payload_status('company', payload)
    if status == -1:
        logger.info("Creating company...")
        MagentoAPIClient.create_company(payload)
        logger.info("Company created successfully")
    elif status == 1:
        logger.info("Updating company...")
        MagentoAPIClient.update_company(payload)
        logger.info("Company updated successfully")

def send_customer_group_payload(subfamily_id, caption):
    payload = generate_customer_group_payload(subfamily_id, caption)
    logger.info(f"Processing customer group {caption}...")
    
    status = ApiHelper.check_payload_status("customer_group", payload)
    if status == -1:
        logger.info("Creating customer group...")
        MagentoAPIClient.create_customer_group(payload)
        logger.info("Customer group created successfully")
    elif status == 1:
        logger.info("Updating customer group...")
        MagentoAPIClient.update_customer_group(payload)
        logger.info("Customer group updated successfully")

# --- Main Task Function for DAG ---
def sync_all_customers(**kwargs):
    db = MSSQLDatabase(
        server=os.getenv("DB_SERVER"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )
    
    try:
        db.connect()
        logger.info("DB connected successfully")
        
        # Get the last successful DAG run time
        last_run_date = get_last_dag_run_successful_date('erp_to_magento_sync')
        
        if last_run_date:
            logger.info(f"Fetching customers modified since last successful run: {last_run_date}")
            rows = db.get_modified_customers_since(last_run_date)
        else:
            logger.info("No previous successful run found. Fetching all customers.")
            rows = db.get_all_customers()
            
        if not rows:
            logger.warning("No customers found")
            return
            
        logger.info(f"Found {len(rows)} customers to process")
        for i, row in enumerate(rows, start=1):
            try:
                record = CustomerRecord(*row)                
                # Process customer
                logger.info(f"Processing customer {i}")
                send_customer_payload(generate_customer_payload(record))
                logger.info(f"Customer {i} processed successfully")
                # Process shipping address
                logger.info(f"Processing shipping address for customer {i}")
                send_address_payload(generate_shipping_address_payload(record))
                logger.info(f"Shipping address for customer {i} processed successfully")

                # Process billing address
                logger.info(f"Processing billing address for customer {i}")
                send_address_payload(generate_billing_address_payload(record))
                logger.info(f"Billing address for customer {i} processed successfully")
                
                # Process company
                # logger.info(f"Processing company for {record.MainDeliveryContact_Email}")
                # send_company_payload(generate_company_payload(record))
                # logger.info(f"Company for {record.MainDeliveryContact_Email} processed successfully")
                
            except Exception as e:
                logger.error(f"Failed to process customer row: {str(e)}", exc_info=True)
                continue  # Continue with next customer even if one fails
                
    except Exception as e:
        logger.error(f"Error in sync_all_customers: {str(e)}", exc_info=True)
        raise  # Re-raise to mark task as failed in Airflow
    finally:
        db.disconnect()
        logger.info("DB disconnected")

def sync_customer_subfamilies(**kwargs):
    db = MSSQLDatabase(
        server=os.getenv("DB_SERVER"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )
    
    try:
        db.connect()
        logger.info("DB connected successfully for customer subfamilies sync")
        
        subfamilies = db.get_all_customersubfamilies()
        if not subfamilies:
            logger.warning("No customer subfamilies found")
            return
            
        logger.info(f"Found {len(subfamilies)} customer subfamilies to process")
        for subfamily_id, caption in subfamilies.items():
            try:
                send_customer_group_payload(subfamily_id, caption)
            except Exception as e:
                logger.error(f"Failed to process subfamily {subfamily_id}: {str(e)}", exc_info=True)
                continue
                
    except Exception as e:
        logger.error(f"Error in sync_customer_subfamilies: {str(e)}", exc_info=True)
        raise
    finally:
        db.disconnect()
        logger.info("DB disconnected for customer subfamilies sync")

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
        task_id='sync_customer_subfamilies',
        python_callable=sync_customer_subfamilies,
    )

    sync_customers_task = PythonOperator(
        task_id='sync_all_customers',
        python_callable=sync_all_customers,
    )

    # Set the task dependencies
    sync_subfamilies_task >> sync_customers_task

# If you need to run this directly for testing
if __name__ == "__main__":
    sync_customer_subfamilies()
    sync_all_customers()