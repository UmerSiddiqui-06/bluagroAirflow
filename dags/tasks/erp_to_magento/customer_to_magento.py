from collections import namedtuple


from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

# --- Setup ---
CustomerRecord = namedtuple('CustomerRecord', [
    'Name', 'MainDeliveryContact_Email', 'MainInvoicingAddress_Address1',
    'MainInvoicingAddress_Address2', 'MainInvoicingAddress_Address3', 'MainInvoicingAddress_Address4',
    'MainInvoicingAddress_ZipCode', 'MainInvoicingAddress_City', 'MainInvoicingAddress_State',
    'MainInvoicingAddress_CountryIsoCode', 
    'MainInvoicingContact_Civility', 'MainInvoicingContact_FirstName', 'MainInvoicingContact_Name',
    'MainInvoicingContact_Phone','MainInvoicingContact_CellPhone',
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
            {"attribute_code": "id_contact_ebp", "value": str(ERPDatabaseClient.get_main_delivery_contact_id_by_email(record.MainDeliveryContact_Email))}
        ]
    }

def generate_shipping_address_payload(record):  
    return {
        "customer_id": MagentoAPIClient.get_customer_id_by_contact_id(ERPDatabaseClient.get_main_delivery_contact_id_by_email(record.MainDeliveryContact_Email)),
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
        "customer_id": MagentoAPIClient.get_customer_id_by_contact_id(ERPDatabaseClient.get_main_delivery_contact_id_by_email(record.MainDeliveryContact_Email)),
        "firstname": record.MainInvoicingContact_FirstName,
        "lastname": record.MainInvoicingContact_Name,
        "prefix": record.MainInvoicingContact_Civility,
        "telephone": record.MainInvoicingContact_Phone or record.MainInvoicingContact_CellPhone,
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
                "value": record.MainInvoicingContact_Email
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
        "super_user_id": MagentoAPIClient.get_customer_id_by_email(record.MainDeliveryContact_Email),
        "company_email": record.MainInvoicingContact_Email,
        "telephone": record.MainInvoicingContact_Phone or record.MainInvoicingContact_CellPhone,
        "vat_id": record.IntracommunityVATNumber,
        "customer_group_id": MagentoAPIClient.get_customerGroup_id_by_name(
            ERPDatabaseClient.get_customersubfamily_caption(record.SubFamilyId)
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
    status = MagentoAPIClient.check_payload_status('customer', payload)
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
    status = MagentoAPIClient.check_payload_status(typ, payload)
    if status == -1:
        logger.info(f"Creating {typ}...")
        MagentoAPIClient.create_customer_address(payload)
        logger.info(f"{typ} created successfully")
    elif status == 1:
        logger.info(f"Updating {typ}...")
        MagentoAPIClient.update_customer_address(payload)
        logger.info(f"{typ} updated successfully")

def send_company_payload(payload):
    status = MagentoAPIClient.check_payload_status('company', payload)
    if status == -1:
        logger.info("Creating company...")
        MagentoAPIClient.create_company(payload)
        logger.info("Company created successfully")
    elif status == 1:
        logger.info("Updating company...")
        MagentoAPIClient.update_company(payload)
        logger.info("Company updated successfully")



# --- Main Task Function for DAG ---
def sync_customer_to_magento(**kwargs):
    
    try:
        logger.info("DB connected successfully")
        
        # Get the last successful DAG run time
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_to_magento")

        # Fetch customers
        logger.info("Fetching customers...")
        rows = ERPDatabaseClient.get_customers(last_run_date)
            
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

                # Process billing address
                logger.info(f"Processing billing address for customer {i}")
                address_payload_1 = generate_billing_address_payload(record)
                if record.get('UseInvoicingAddressAsDeliveryAddress'):
                    address_payload_1['default_shipping'] = True
                send_address_payload(address_payload_1)
                logger.info(f"Billing address for customer {i} processed successfully")

                # Process shipping address
                if not record.get('UseInvoicingAddressAsDeliveryAddress'):
                    logger.info(f"Processing shipping address for customer {i}")
                    address_payload_2 = generate_shipping_address_payload(record)
                    send_address_payload(address_payload_2)
                    logger.info(f"Shipping address for customer {i} processed successfully")
                
                # Process company
                logger.info(f"Processing company for {record.MainDeliveryContact_Email}")
                send_company_payload(generate_company_payload(record))
                logger.info(f"Company for {record.MainDeliveryContact_Email} processed successfully")
                
            except Exception as e:
                logger.error(f"Failed to process customer row: {str(e)}", exc_info=True)
                continue  # Continue with next customer even if one fails
                
    except Exception as e:
        logger.error(f"Error in sync_customer_to_magento: {str(e)}", exc_info=True)
        raise  # Re-raise to mark task as failed in Airflow
    finally:
        logger.info("DB disconnected")