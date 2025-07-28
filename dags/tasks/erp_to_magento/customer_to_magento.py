from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

# --- Payload Generators ---
def generate_customer_payload(record):
    return {
        "id_customer_edp": ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")["Id"],
        "email": record["MainDeliveryContact_Email"],
        "firstname": record["MainDeliveryContact_FirstName"],
        "lastname": record["MainDeliveryContact_Name"],
        "prefix": record["MainDeliveryContact_Civility"],
        "gender": infer_gender(record["MainDeliveryContact_Civility"]),
        "custom_attributes": [
            {"attribute_code": "modalite_paiement", "value": str(record["SettlementModeId"])},
            {"attribute_code": "franco_port", "value": str(int(record["xx_Seuil_frais_de_port_gratuit_web"]))},
            {"attribute_code": "id_contact_ebp", "value": str(ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery"))["Id"]},
        ]
    }

def generate_shipping_address_payload(record):  
    return {
        "customer_id": MagentoAPIClient.Customer.get_by_id_contact_edp(
                ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")['Id']
            )['Id'],
        "firstname": record["MainDeliveryContact_FirstName"],
        "lastname": record["MainDeliveryContact_Name"],
        "prefix": record["MainDeliveryContact_Civility"],
        "telephone": record["MainDeliveryContact_Phone"] or record["MainDeliveryContact_CellPhone"],
        "street": [
            record["MainDeliveryAddress_Address1"],
            record["MainDeliveryAddress_Address2"],
            record["MainDeliveryAddress_Address3"],
            record["MainDeliveryAddress_Address4"],
        ],
        "postcode": record["MainDeliveryAddress_ZipCode"],
        "city": record["MainDeliveryAddress_City"],
        "region": {
            "region": record["MainDeliveryAddress_State"]
        },
        "country_id": record["MainDeliveryAddress_CountryIsoCode"],
        "custom_attributes": [
            {
                "attribute_code": "email_contact",
                "value": record["MainDeliveryContact_Email"]
            }
        ],
        "company": record["Name"],
        "vat_id": record["IntracommunityVATNumber"],
        "default_shipping": True
    }

def generate_billing_address_payload(record):
    return {
        "customer_id": MagentoAPIClient.Customer.get_by_id_contact_edp(
                ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")['Id']
            )['Id'],
        "firstname": record["MainInvoicingContact_FirstName"],
        "lastname": record["MainInvoicingContact_Name"],
        "prefix": record["MainInvoicingContact_Civility"],
        "telephone": record["MainInvoicingContact_Phone"] or record["MainInvoicingContact_CellPhone"],
        "street": [
            record["MainInvoicingAddress_Address1"],
            record["MainInvoicingAddress_Address2"],
            record["MainInvoicingAddress_Address3"],
            record["MainInvoicingAddress_Address4"],
        ],
        "postcode": record["MainInvoicingAddress_ZipCode"],
        "city": record["MainInvoicingAddress_City"],
        "region": {
            "region": record["MainInvoicingAddress_State"]
        },
        "country_id": record["MainInvoicingAddress_CountryIsoCode"],
        "custom_attributes": [
            {
                "attribute_code": "email_contact",
                "value": record["MainInvoicingContact_Email"]
            }
        ],
        "company": record["Name"],
        "vat_id": record["IntracommunityVATNumber"],
        "default_billing": True
    }

def generate_company_payload(record):
    return {
        "id_customer_edp": record["Id"],
        "company_name": record["Name"],
        "legal_name": record["Name"],
        "super_user_id": MagentoAPIClient.Customer.get_by_id_contact_edp(
                ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")['Id']
            )['Id'],
        "company_email": record["MainInvoicingContact_Email"],
        "telephone": record["MainInvoicingContact_Phone"] or record["MainInvoicingContact_CellPhone"],
        "vat_id": record["IntracommunityVATNumber"],
        "customer_group_id": MagentoAPIClient.CustomerGroup.get_by_name(
            ERPDatabaseClient.CustomerSubFamily.get_caption_by_id(record["SubFamilyId"])
        )
        "street": [
            record["MainInvoicingAddress_Address1"],
            record["MainInvoicingAddress_Address2"],
            record["MainInvoicingAddress_Address3"],
            record["MainInvoicingAddress_Address4"],
        ],
        "postcode": record["MainInvoicingAddress_ZipCode"],
        "city": record["MainInvoicingAddress_City"],
        "country_id": record["MainInvoicingAddress_CountryIsoCode"],
        "extension_attributes": {
            "amcompany_custom_attributes": {
                "_1747233074347_347": record["SIREN"]
            }
        }
    }

# --- Send Functions ---
def send_customer_payload(payload):
    status = MagentoAPIClient.check_payload_status('customer', payload)
    if status == -1:
        logger.info("Creating customer...")
        MagentoAPIClient.Customer.create(payload)
        logger.info("Customer created successfully")
    elif status == 1:
        logger.info("Updating customer...")
        MagentoAPIClient.Customer.update(payload)
        logger.info("Customer updated successfully")

def send_address_payload(payload):
    typ = 'shipping_address' if payload.get('default_shipping') else 'billing_address'
    status = MagentoAPIClient.check_payload_status(typ, payload)
    if status == -1:
        logger.info(f"Creating {typ}...")
        MagentoAPIClient.Address.create(payload)
        logger.info(f"{typ} created successfully")
    elif status == 1:
        logger.info(f"Updating {typ}...")
        MagentoAPIClient.Address.update(payload)
        logger.info(f"{typ} updated successfully")

def send_company_payload(payload):
    status = MagentoAPIClient.check_payload_status('company', payload)
    if status == -1:
        logger.info("Creating company...")
        MagentoAPIClient.Company.create(payload)
        logger.info("Company created successfully")
    elif status == 1:
        logger.info("Updating company...")
        MagentoAPIClient.Company.update(payload)
        logger.info("Company updated successfully")

# --- Main Task Function for DAG ---
def sync_customer_to_magento(**kwargs):
    try:
        logger.info("DB connected successfully")

        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_to_magento")

        logger.info("Fetching customers...")
        rows = ERPDatabaseClient.Customer.get_all(last_run_date)

        if not rows:
            logger.warning("No customers found")
            return

        logger.info(f"Found {len(rows)} customers to process")
        for i, record in enumerate(rows, start=1):
            try:
                logger.info(f"Processing customer {i}")
                send_customer_payload(generate_customer_payload(record))
                logger.info(f"Customer {i} processed successfully")

                logger.info(f"Processing billing address for customer {i}")
                address_payload_1 = generate_billing_address_payload(record)
                if record["UseInvoicingAddressAsDeliveryAddress"]:
                    address_payload_1['default_shipping'] = True
                send_address_payload(address_payload_1)
                logger.info(f"Billing address for customer {i} processed successfully")

                if not record["UseInvoicingAddressAsDeliveryAddress"]:
                    logger.info(f"Processing shipping address for customer {i}")
                    address_payload_2 = generate_shipping_address_payload(record)
                    send_address_payload(address_payload_2)
                    logger.info(f"Shipping address for customer {i} processed successfully")

                logger.info(f"Processing company for {record['MainDeliveryContact_Email']}")
                send_company_payload(generate_company_payload(record))
                logger.info(f"Company for {record['MainDeliveryContact_Email']} processed successfully")

            except Exception as e:
                logger.error(f"Failed to process customer row: {str(e)}", exc_info=True)
                continue

    except Exception as e:
        logger.error(f"Error in sync_customer_to_magento: {str(e)}", exc_info=True)
        raise
    finally:
        logger.info("DB disconnected")