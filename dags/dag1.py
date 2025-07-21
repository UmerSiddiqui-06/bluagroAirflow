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
    Get the last successful run time from an external file
    """
    try:
        last_run_file = f"/tmp/last_run_{dag_id}.txt"
        if os.path.exists(last_run_file):
            with open(last_run_file, 'r') as f:
                last_run_str = f.read().strip()
                if last_run_str:
                    return datetime.fromisoformat(last_run_str)
        return None
    except Exception as e:
        logger.error(f"Error reading last run time: {str(e)}", exc_info=True)
        return None

def store_last_run_time(dag_id, execution_date):
    """
    Store the last successful run time to a file
    """
    try:
        last_run_file = f"/tmp/last_run_{dag_id}.txt"
        with open(last_run_file, 'w') as f:
            f.write(execution_date.isoformat())
    except Exception as e:
        logger.error(f"Error storing last run time: {str(e)}", exc_info=True)
def store_successful_run_time(execution_date=None, **kwargs):
    """
    Task to store the successful run time after all other tasks complete
    """
    try:
        if execution_date is None:
            execution_date = datetime.utcnow()
            logger.warning("Execution date not provided, using current time")
            
        dag_id = kwargs['dag'].dag_id
        
        logger.info(f"Attempting to store successful run time for {dag_id} at {execution_date}")
        store_last_run_time(dag_id, execution_date)
        logger.info(f"Successfully stored run time for {dag_id} at {execution_date}")
        return True
    except Exception as e:
        logger.error(f"Failed to store successful run time: {str(e)}", exc_info=True)
        raise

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
        "customer_id": ApiHelper.get_customer_id_by_email(record.MainDeliveryContact_Email),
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
        "customer_id": ApiHelper.get_customer_id_by_email(record.MainDeliveryContact_Email),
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
        "super_user_id": ApiHelper.get_customer_id_by_email(record.MainDeliveryContact_Email),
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
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_all_customers")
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
        
        # Get the last successful DAG run time
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_subfamilies")
        
        if last_run_date:
            logger.info(f"Fetching subfamilies modified since last successful run: {last_run_date}")
            subfamilies = db.get_modified_customersubfamilies_since(last_run_date)
        else:
            logger.info("No previous successful run found. Fetching all subfamilies.")
            subfamilies = db.get_all_customersubfamilies()
            
        if not subfamilies:
            logger.warning("No customer subfamilies found")
            return
            
        logger.info(f"Found {len(subfamilies)} customer subfamilies to process")
        for subfamily in subfamilies:
            try:
                # Access by index if rows are tuples/lists
                subfamily_id = subfamily[0]  # First column is Id
                caption = subfamily[1]      # Second column is Caption
                
                logger.info(f"Processing subfamily {subfamily_id} ({caption})")
                send_customer_group_payload(subfamily_id, caption)
                logger.info(f"Subfamily {subfamily_id} ({caption}) processed successfully")
            except Exception as e:
                logger.error(f"Failed to process subfamily: {str(e)}", exc_info=True)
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
    
    store_success_time_task = PythonOperator(
        task_id='store_successful_run_time',
        python_callable=store_successful_run_time,
        trigger_rule='all_success',
    )

    # Set the task dependencies
    sync_subfamilies_task >> sync_customers_task >> store_success_time_task

# If you need to run this directly for testing
if __name__ == "__main__":
    # sync_customer_subfamilies()
    # sync_all_customers()

    print(ApiHelper.get_customer_group_name(40))