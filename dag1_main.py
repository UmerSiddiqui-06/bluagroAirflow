import json
from decimal import Decimal
from collections import namedtuple
from utils.infer_gender import infer_gender
from utils.mssql_database import MSSQLDatabase
from utils.magento_api_client import MagentoAPIClient
from utils.magento_api_helper import ApiHelper 
from utils.logger import setup_logger
import os
from dotenv import load_dotenv
load_dotenv()

logger = setup_logger('DAG1.log')
db = MSSQLDatabase(
    server=os.getenv("DB_SERVER"),
    port=os.getenv("DB_PORT"),
    database=os.getenv("DB_NAME"),
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
)

# -------------------- Data Structure --------------------
CustomerRecord = namedtuple('CustomerRecord', [
    'Name', 
    'MainDeliveryContact_Email',
    'MainInvoicingAddress_Address1',
    'MainInvoicingAddress_Address2',
    'MainInvoicingAddress_Address3',
    'MainInvoicingAddress_Address4',
    'MainInvoicingAddress_ZipCode',
    'MainInvoicingAddress_City',
    'MainInvoicingAddress_State',
    'MainInvoicingAddress_CountryIsoCode',
    'MainInvoicingContact_Phone',
    'MainInvoicingContact_Email',
    'SubFamilyId',
    'IntracommunityVATNumber',
    'SIREN',
    'MainDeliveryAddress_Address1',
    'MainDeliveryAddress_Address2',
    'MainDeliveryAddress_Address3',
    'MainDeliveryAddress_Address4',
    'MainDeliveryAddress_ZipCode',
    'MainDeliveryAddress_City',
    'MainDeliveryAddress_CountryIsoCode',
    'MainDeliveryAddress_State',
    'MainDeliveryContact_Civility',
    'MainDeliveryContact_FirstName',
    'MainDeliveryContact_Name',
    'MainDeliveryContact_Phone',
    'MainDeliveryContact_CellPhone',
    'MainDeliveryContact_Email_2',
    'SettlementModeId',
    'xx_Seuil_frais_de_port_gratuit_web'
])

# -------------------- Custom JSON Encoder --------------------
class CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)

# -------------------- Log Customer Row --------------------
def log_customer_row(fields, row):
    logger.info("--- Customer Row Fields ---")
    for field, value in zip(fields, row):
        value = float(value) if isinstance(value, Decimal) else value
        logger.info(f"{field}: {value}")
    logger.info("--- End of Row ---")

# -------------------- Payload Generators --------------------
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
        "region": record.MainDeliveryAddress_State,
        "country_id": record.MainDeliveryAddress_CountryIsoCode,
        "email": record.MainDeliveryContact_Email,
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
        "region": record.MainInvoicingAddress_State,
        "country_id": record.MainInvoicingAddress_CountryIsoCode,
        "email": record.MainDeliveryContact_Email,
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

# -------------------- Enhanced Sending Functions --------------------
def send_customer_payload(payload):
    """Send customer data to Magento using create or update based on payload status"""
    logger.info("Processing customer payload...")
    logger.debug(json.dumps(payload, indent=2, cls=CustomEncoder))
    
    try:
        status = ApiHelper.check_payload_status('customer', payload)
        customer_email = payload['email']
        
        if status == -1:
            logger.info(f"Creating new customer for email: {customer_email}")
            MagentoAPIClient.create_customer(payload)
            logger.info(f"Successfully created customer: {customer_email}")
        elif status == 1:
            logger.info(f"Updating existing customer: {customer_email}")
            MagentoAPIClient.update_customer(payload)
            logger.info(f"Successfully updated customer: {customer_email}")
        else:
            logger.info(f"Customer payload requires no action, skipping: {customer_email}")
    
    except Exception as e:
        logger.error(f"Error processing customer payload: {str(e)}", exc_info=True)

def send_address_payload(payload):
    """Send address data to Magento using create or update based on payload status"""
    if payload.get('default_shipping'):
        address_type = 'shipping_address'
    elif payload.get('default_billing'):
        address_type = 'billing_address'

    logger.info(f"Processing {address_type} address payload...")
    logger.debug(json.dumps(payload, indent=2, cls=CustomEncoder))
    try:
        status = ApiHelper.check_payload_status(address_type, payload)
        customer_email = payload['email']
        
        if status == -1:
            logger.info(f"Creating new {address_type} address for customer: {customer_email}")
            MagentoAPIClient.create_customer_address(payload)
            logger.info(f"Successfully created {address_type} address for customer: {customer_email}")
        elif status == 1:
            logger.info(f"Updating existing {address_type} address for customer: {customer_email}")
            MagentoAPIClient.update_customer_address(payload)
            logger.info(f"Successfully updated {address_type} address for customer: {customer_email}")
        else:
            logger.info(f"{address_type.capitalize()} address payload requires no action, skipping for customer: {customer_email}")
    
    except Exception as e:
        logger.error(f"Error processing {address_type} address payload: {str(e)}", exc_info=True)

def send_company_payload(payload):
    """Send company data to Magento using create or update based on payload status"""
    logger.info("Processing company payload...")
    logger.debug(json.dumps(payload, indent=2, cls=CustomEncoder))
    
    try:
        status = ApiHelper.check_payload_status('company', payload)
        siren = payload.get('extension_attributes', {}).get('amcompany_custom_attributes', {}).get('_1747233074347_347')
        
        if status == -1:
            logger.info(f"Creating new company with SIREN: {siren}")
            MagentoAPIClient.create_company(payload)
            logger.info(f"Successfully created company with SIREN: {siren}")
        elif status == 1:
            logger.info(f"Updating existing company with SIREN: {siren}")
            MagentoAPIClient.update_company(payload)
            logger.info(f"Successfully updated company with SIREN: {siren}")
        else:
            logger.info(f"Company payload requires no action, skipping for SIREN: {siren}")
    
    except Exception as e:
        logger.error(f"Error processing company payload: {str(e)}", exc_info=True)

# -------------------- Main Processing Function --------------------
def process_customer_row(record):
    """Process a single customer record through all steps with create/update logic"""
    try:
        # Step 1: Process customer
        customer_payload = generate_customer_payload(record)
        send_customer_payload(customer_payload)
        
        # Step 2: Process addresses
        try:
            shipping_payload = generate_shipping_address_payload(record)
            send_address_payload(shipping_payload)
        except ValueError as e:
            logger.error(f"Error generating shipping address: {str(e)}", exc_info=True)
        
        try:
            billing_payload = generate_billing_address_payload(record)
            send_address_payload(billing_payload)
        except ValueError as e:
            logger.error(f"Error generating billing address: {str(e)}", exc_info=True)
        
        # Step 3: Process company
        try:
            company_payload = generate_company_payload(record)
            # send_company_payload(company_payload)    # uncomment later when company API is ready
        except ValueError as e:
            logger.error(f"Error generating company payload: {str(e)}", exc_info=True)
            
    except Exception as e:
        logger.error(f"Error processing customer row: {str(e)}", exc_info=True)

# -------------------- Main Execution --------------------
if __name__ == "__main__":
    # Initialize database connection
    try:
        db.connect()
        rows = db.get_all_customers()
        
        if not rows:
            logger.warning("No customer data found in database")
        else:
            logger.info(f"Found {len(rows)} customer records to process")
            
            for row in rows:
                try:
                    record = CustomerRecord(*row)
                    log_customer_row(db.customer_fields, row)
                    process_customer_row(record)
                except Exception as e:
                    logger.error(f"Error processing customer row: {str(e)}", exc_info=True)
                    continue
            
            logger.info("Processing completed for all customers")
            
    except Exception as e:
        logger.error(f"Error processing customers: {str(e)}", exc_info=True)
    finally:
        db.disconnect()
        logger.info("Database connection closed")