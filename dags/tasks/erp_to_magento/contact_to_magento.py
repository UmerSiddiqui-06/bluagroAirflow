from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

def generate_customer_payload(record):
    return {
        "email": record["ContactFields_Email"],
        "firstname": record["ContactFields_FirstName"],
        "lastname": record["ContactFields_Name"],
        "prefix": record["ContactFields_Civility"],
        "gender": infer_gender(record["ContactFields_Civility"]),
        "custom_attributes": [
            {"attribute_code": "modalite_paiement", "value": str(ERPDatabaseClient.Customer.get(record["AssociatedCustomerId"])["modalite_paiement"])},
            {"attribute_code": "franco_port", "value": str(ERPDatabaseClient.Customer.get(record["AssociatedCustomerId"])["xx_Seuil_frais_de_port_gratuit_web"])},
            {"attribute_code": "id_contact_ebp", "value": str(record["Id"])},
        ]
    }

def generate_shipping_address_payload(record):  
    return {
        "customer_id": MagentoAPIClient.Customer.get_by_id_contact_edp(record["Id"])['Id'],
        "firstname": record["ContactFields_FirstName"],
        "lastname": record["ContactFields_Name"],
        "prefix": record["ContactFields_Civility"],
        "telephone": record["ContactFields_Phone"] or record["ContactFields_CellPhone"],
        "street": [
            record["AddressFields_Address1"],
            record["AddressFields_Address2"],
            record["AddressFields_Address3"],
            record["AddressFields_Address4"],
        ],
        "postcode": record["AddressFields_ZipCode"],
        "city": record["AddressFields_City"],
        "region": {
            "region": record["AddressFields_State"]
        },
        "country_id": record["AddressFields_CountryIsoCode"],
        "custom_attributes": [
            {
                "attribute_code": "email_contact",
                "value": record["ContactFields_Email"]
            }
        ],
        "company": ERPDatabaseClient.Customer.get(record["AssociatedCustomerId"])["Name"],  
        "vat_id": ERPDatabaseClient.Customer.get(record["AssociatedCustomerId"])["IntracommunityVATNumber"],
        "default_shipping": True
    }

def generate_billing_address_payload(record):
    return {
        "customer_id": ERPDatabaseClient.Customer.get_by_id_contact_edp(record["Id"])['Id'],
        "firstname": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingContact_FirstName"],
        "lastname": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingContact_Name"],
        "prefix": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingContact_Civility"],
        "telephone": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingContact_Phone"] or ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingContact_CellPhone"],
        "street": [
            ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingAddress_Address1"],
            ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingAddress_Address2"],
            ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingAddress_Address3"],
            ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingAddress_Address4"],
        ],
        "postcode": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingAddress_ZipCode"],
        "city": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingAddress_City"],
        "region": {
            "region": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingAddress_State"]
        },
        "country_id": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingAddress_CountryIsoCode"],
        "custom_attributes": [
            {
                "attribute_code": "email_contact",
                "value": ERPDatabaseBase.get(record["AssociatedCustomerId"])["MainInvoicingContact_Email"]
            }
        ],
        "company": ERPDatabaseBase.get(record["AssociatedCustomerId"])["Name"],
        "vat_id": ERPDatabaseBase.get(record["AssociatedCustomerId"])["IntracommunityVATNumber"],
        "default_billing": True
    }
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
def sync_contact_to_magento(record):
    try:
        logger.info("DB connected successfully")

        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_contact_to_magento")

        logger.info("Fetching contacts...")
        rows = ERPDatabaseClient.Contact.get_all(last_run_date, 1)

        if not rows:
            logger.info("No new contacts to sync")
            return

        logger.info(f"Found {len(rows)} contacts to process")
        for i, record in enumerate(rows, start=1):
            try:
                if record["IsWebContact"] == 0:
                    logger.info(f"Skipping contact {i} as its syncing is disabled")
                    continue
                
                logger.info(f"Processing contact {i}")
                send_customer_payload(generate_customer_payload(record))
                logger.info(f"Contact {i} processed successfully")

                logger.info(f"Processing billing address for contact {i}")
                billing_address_payload = generate_billing_address_payload(record)
                if ERPDatabaseClient.Customer.get(record["AssociatedCustomerId"])["UseInvoicingAddressAsDeliveryAddress"]:
                    billing_address_payload['default_shipping'] = True
                    send_address_payload(billing_address_payload)
                    logger.info(f"Billing address for contact {i} processed successfully and shipping address set to billing address")
                    continue
                send_address_payload(billing_address_payload)
                logger.info(f"Billing address for contact {i} processed successfully")

                logger.info(f"Processing shipping address for contact {i}")
                send_address_payload(generate_shipping_address_payload(record))
                logger.info(f"Shipping address for contact {i} processed successfully")

            except Exception as e:
                logger.error(f"Failed to process contact: {str(e)}", exc_info=True)
                continue

    except Exception as e:
        logger.error(f"Error during contact sync: {str(e)}", exc_info=True)
        raise
    logger.info("Contact sync completed successfully")