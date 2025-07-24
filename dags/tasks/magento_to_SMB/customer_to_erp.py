from core.magento_api_client import MagentoAPIClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger

def generate_customer_entry(record):
    return {
        "SIREN": # it will be set later
        # Payment / Logistics
        "SettlementModeId": record.get("modalite_paiement"),
        "xx_Seuil_frais_de_port_gratuit_web": record.get("franco_port"),

        # Contact Info (MainDeliveryContact_*)
        "MainDeliveryContact_Civility": record.get('DefaultShipping').get('prefix'),
        "MainDeliveryContact_Name": record.get('DefaultShipping').get('lastname'),
        "MainDeliveryContact_FirstName": record.get('DefaultShipping').get('firstname'),
        "MainDeliveryContact_Fax": record.get("fax"),
        "MainDeliveryContact_Email": record.get('DefaultShipping').get('email'),       
        "MainDeliveryContact_Phone": record.get('DefaultShipping').get('telephone'),     
        "MainDeliveryContact_CellPhone": record.get('DefaultShipping').get('telephone'),

        
        # Main Delivery Address
        "MainDeliveryAddress_Address1": record.get('DefaultShipping').get('street')[0],
        "MainDeliveryAddress_Address2": record.get('DefaultShipping').get('street')[1],
        "MainDeliveryAddress_Address3": record.get('DefaultShipping').get('street')[2],
        "MainDeliveryAddress_Address4": record.get('DefaultShipping').get('street')[3],
        "MainDeliveryAddress_ZipCode": record.get('DefaultShipping').get('postcode'),
        "MainDeliveryAddress_City": record.get('DefaultShipping').get('city'),
        "MainDeliveryAddress_State": record.get('DefaultShipping').get('region'),
        "MainDeliveryAddress_CountryIsoCode": record.get('DefaultShipping').get('country_id'),

        # Main Invoicing Address
        "MainInvoicingAddress_Address1": record.get("DefaultBilling").get('street')[0],
        "MainInvoicingAddress_Address2": record.get("DefaultBilling").get('street')[1],
        "MainInvoicingAddress_Address3": record.get("DefaultBilling").get('street')[2],
        "MainInvoicingAddress_Address4": record.get("DefaultBilling").get('street')[3],
        "MainInvoicingAddress_ZipCode": record.get("DefaultBilling").get('postcode'),
        "MainInvoicingAddress_City": record.get("DefaultBilling").get('city'),
        "MainInvoicingAddress_State": record.get("DefaultBilling").get('region'),
        "MainInvoicingAddress_CountryIsoCode": record.get("DefaultBilling").get('country_id'),

        # Invoicing Contact
        "MainInvoicingContact_Civility": record.get('DefaultBilling').get('prefix'),
        "MainInvoicingContact_Name": record.get('DefaultBilling').get('lastname'),
        "MainInvoicingContact_FirstName": record.get('DefaultBilling').get('firstname'),
        "MainInvoicingContact_Email": record.get('DefaultBilling').get('email'),
        "MainInvoicingContact_Phone": record.get('DefaultBilling').get('telephone'),
        "MainInvoicingContact_CellPhone": record.get('DefaultBilling').get('telephone'),
    }


def generate_delivery_contact_entry(record):
    return {
        "ContactFields_Civility": record.get('DefaultShipping').get('prefix'),
        "ContactFields_Name": record.get('DefaultShipping').get('lastname'),
        "ContactFields_FirstName": record.get('DefaultShipping').get('firstname'),
        "ContactFields_Fax": record.get("fax"),
        "ContactFields_Email": record.get('DefaultShipping').get('email'),
        "ContactFields_Phone": record.get('DefaultShipping').get('telephone'),
        "ContactFields_CellPhone": record.get('DefaultShipping').get('telephone'),
        "IsMainDelivery": "true"
    }

def generate_invoicing_contact_entry(record):
    return {
        "ContactFields_Civility": record.get('DefaultBilling').get('prefix'),
        "ContactFields_Name": record.get('DefaultBilling').get('lastname'),
        "ContactFields_FirstName": record.get('DefaultBilling').get('firstname'),
        "ContactFields_Email": record.get('DefaultBilling').get('email'),
        "ContactFields_Phone": record.get('DefaultBilling').get('telephone'),
        "ContactFields_CellPhone": record.get('DefaultBilling').get('telephone'),
        "IsMainInvoicing": "true"
    }

def generate_shipping_address_entry(record):
    db = DatabaseHelper(
        host=settings.MAGENTO_DB_HOST,
        port=settings.MAGENTO_DB_PORT,
        user=settings.MAGENTO_DB_USER,
        password=settings.MAGENTO_DB_PASSWORD,
        database=settings.MAGENTO_DB_NAME
    )
    db.connect()
    return {
        "AssociatedCustomerId": 
        "AddressFields_Address1": "",         # it will be set later
        "AddressFields_Address2": "",         # it will be set later
        "AddressFields_Address3": "",         # it will be set later
        "AddressFields_Address4": "",         # it will be set later
        "AddressFields_ZipCode": "",          # it will be set later
        "AddressFields_City": "",             # it will be set later
        "AddressFields_State": "",            # it will be set later
        "AddressFields_CountryIsoCode": "",   # it will be set later
        "IsMainDelivery": "true"              # it will be set later
    }

def generate_billing_address_entry(record):
    return {
        "AssociatedCustomerId": 
        "AddressFields_Address1": "",         # it will be set later
        "AddressFields_Address2": "",         # it will be set later
        "AddressFields_Address3": "",         # it will be set later
        "AddressFields_Address4": "",         # it will be set later
        "AddressFields_ZipCode": "",          # it will be set later
        "AddressFields_City": "",             # it will be set later
        "AddressFields_State": "",            # it will be set later
        "AddressFields_CountryIsoCode": "",   # it will be set later
        "IsMainInvoicing": "true"             # it will be set later
    }

def sync_customer_to_erp(**kwargs):
    from utils.dag_run_time import store_successful_run_time
    from datetime import datetime

    try:
        logger.info("Starting sync for customers to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_to_erp")

        if last_run_date:
            logger.info(f"Fetching customers modified since last successful run: {last_run_date}")
            customers = MagentoAPIClient.get_modified_customers_since(last_run_date)
            if not customers:
                logger.info("No customers modified since last successful run. Fetching all customers.")
                customers = MagentoAPIClient.get_all_customers()
        else:
            logger.info("No previous successful run found. Fetching all customers.")
            customers = MagentoAPIClient.get_all_customers()

        if not customers:
            logger.warning("No customers found")
            return

        logger.info(f"Found {len(customers)} customers to process")

        for customer in customers:
            try:
                logger.info(f"Processing customer with ID: {customer.get('id')}")

                customer_payload = generate_customer_entry(customer)
                contact_payload = generate_contact_entry(customer)
                shipping_payload = generate_shipping_address_entry(customer)
                billing_payload = generate_billing_address_entry(customer)

                SMB.sync_customer(customer_payload)
                logger.info(f"Customer {customer.get('id')} synced to SMB successfully")

                SMB.sync_contact(contact_payload)
                logger.info(f"Contact for customer {customer.get('id')} synced to SMB successfully")

                SMB.sync_address(shipping_payload)
                logger.info(f"Shipping address for customer {customer.get('id')} synced to SMB successfully")

                SMB.sync_address(billing_payload)
                logger.info(f"Billing address for customer {customer.get('id')} synced to SMB successfully")

            except Exception as e:
                logger.error(f"Error processing customer {customer.get('id')}: {e}")

    except Exception as e:
        logger.error(f"Error in sync_customer_to_erp: {e}", exc_info=True)
        raise
    finally:
        logger.info("Completed sync for customers to SMB")

