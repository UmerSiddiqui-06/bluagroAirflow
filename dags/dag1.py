from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import json
import os
from decimal import Decimal
from collections import namedtuple
from dotenv import load_dotenv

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
    'MainInvoicingAddress_CountryIsoCode', 'MainInvoicingContact_Phone', 'MainInvoicingContact_Email',
    'SubFamilyId', 'IntracommunityVATNumber', 'SIREN',
    'MainDeliveryAddress_Address1', 'MainDeliveryAddress_Address2',
    'MainDeliveryAddress_Address3', 'MainDeliveryAddress_Address4',
    'MainDeliveryAddress_ZipCode', 'MainDeliveryAddress_City',
    'MainDeliveryAddress_CountryIsoCode', 'MainDeliveryAddress_State',
    'MainDeliveryContact_Civility', 'MainDeliveryContact_FirstName',
    'MainDeliveryContact_Name', 'MainDeliveryContact_Phone',
    'MainDeliveryContact_CellPhone', 'MainDeliveryContact_Email_2',
    'SettlementModeId', 'xx_Seuil_frais_de_port_gratuit_web'
])

# --- Helpers ---
class CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)

def log_customer_row(fields, row):
    logger.info("--- Customer Row Fields ---")
    for field, value in zip(fields, row):
        value = float(value) if isinstance(value, Decimal) else value
        logger.info(f"{field}: {value}")
    logger.info("--- End of Row ---")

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
        "telephone": record.MainInvoicingContact_Phone,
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

# --- Send Functions ---
def send_customer_payload(payload):
    logger.info("Processing customer payload...")
    logger.debug(json.dumps(payload, indent=2, cls=CustomEncoder))
    status = ApiHelper.check_payload_status('customer', payload)
    if status == -1:
        MagentoAPIClient.create_customer(payload)
    elif status == 1:
        MagentoAPIClient.update_customer(payload)

def send_address_payload(payload):
    typ = 'shipping_address' if payload.get('default_shipping') else 'billing_address'
    logger.info(f"Processing {typ}...")
    logger.debug(json.dumps(payload, indent=2, cls=CustomEncoder))
    status = ApiHelper.check_payload_status(typ, payload)
    if status == -1:
        MagentoAPIClient.create_customer_address(payload)
    elif status == 1:
        MagentoAPIClient.update_customer_address(payload)

def send_company_payload(payload):
    logger.info("Processing company...")
    logger.debug(json.dumps(payload, indent=2, cls=CustomEncoder))
    status = ApiHelper.check_payload_status('company', payload)
    if status == -1:
        MagentoAPIClient.create_company(payload)
    elif status == 1:
        MagentoAPIClient.update_company(payload)

# --- Main Task Function for DAG ---
def sync_all_customers():
    db = MSSQLDatabase(
        server=os.getenv("DB_SERVER"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )
    try:
        db.connect()
        rows = db.get_all_customers()
        if not rows:
            logger.warning("No customers found")
            return
        for row in rows:
            try:
    
                record = CustomerRecord(*row)
                log_customer_row(db.customer_fields, row)
                send_customer_payload(generate_customer_payload(record))
                # send_address_payload(generate_shipping_address_payload(record))
                # send_address_payload(generate_billing_address_payload(record))
                # send_company_payload(generate_company_payload(record))
            except Exception as e:
                logger.error(f"Failed to process customer row: {str(e)}", exc_info=True)
    finally:
        db.disconnect()
        logger.info("DB disconnected")

# --- Airflow DAG Configuration ---
default_args = {
    'owner': 'airflow',
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    dag_id='erp_to_magento_sync',
    default_args=default_args,
    description='Sync ERP customers to Magento',
    schedule=None,
    start_date=datetime(2025, 7, 18),  # Explicit datetime instead of days_ago
    catchup=False,
    tags=['erp', 'magento']
)

sync_task = PythonOperator(
    task_id='sync_all_customers',
    python_callable=sync_all_customers,
    dag=dag
)


if __name__ == "__main__":
    with dag:
        sync_task.execute(context={})
    logger.info("DAG execution completed")
    