from core.magento_api_client import MagentoAPIClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger

def generate_customer_entry(record):
    return {
        # Contact Info (MainDeliveryContact_*)
        "MainDeliveryContact_Civility": "",         # will be set later from record['prefix']
        "MainDeliveryContact_Name": "",             # will be set later from record['lastname']
        "MainDeliveryContact_FirstName": "",        # will be set later from record['firstname']
        "MainDeliveryContact_Fax": "",              # will be set later from record['fax']
        "MainDeliveryContact_Email": "",            # will be set later from record['email']
        "MainDeliveryContact_Phone": "",            # will be set later from record['telephone']
        "MainDeliveryContact_CellPhone": "",        # will be set later from record['telephone']

        # Payment / Logistics
        "SettlementModeId": "",                     # will be set later from record['modalite_paiement']
        "xx_Seuil_frais_de_port_gratuit_web": "",   # will be set later from record['franco_port']

        # Main Delivery Address
        "MainDeliveryAddress_Address1": "",         # will be set later from record['isMainDelivery']['street[0]']
        "MainDeliveryAddress_Address2": "",         # will be set later from record['isMainDelivery']['street[1]']
        "MainDeliveryAddress_Address3": "",         # will be set later from record['isMainDelivery']['street[2]']
        "MainDeliveryAddress_Address4": "",         # will be set later from record['isMainDelivery']['street[3]']
        "MainDeliveryAddress_ZipCode": "",          # will be set later from record['isMainDelivery']['postcode']
        "MainDeliveryAddress_City": "",             # will be set later from record['isMainDelivery']['city']
        "MainDeliveryAddress_State": "",            # will be set later from record['isMainDelivery']['region']
        "MainDeliveryAddress_CountryIsoCode": "",   # will be set later from record['isMainDelivery']['country_id']

        # Main Invoicing Address
        "MainInvoicingAddress_Address1": "",        # will be set later from record['isMainInvoicing']['street[0]']
        "MainInvoicingAddress_Address2": "",        # will be set later from record['isMainInvoicing']['street[1]']
        "MainInvoicingAddress_Address3": "",        # will be set later from record['isMainInvoicing']['street[2]']
        "MainInvoicingAddress_Address4": "",        # will be set later from record['isMainInvoicing']['street[3]']
        "MainInvoicingAddress_ZipCode": "",         # will be set later from record['isMainInvoicing']['postcode']
        "MainInvoicingAddress_City": "",            # will be set later from record['isMainInvoicing']['city']
        "MainInvoicingAddress_State": "",           # will be set later from record['isMainInvoicing']['region']
        "MainInvoicingAddress_CountryIsoCode": "",  # will be set later from record['isMainInvoicing']['country_id']

        # Invoicing Contact
        "MainInvoicingContact_Civility": "",        # will be set later from record['prefix']
        "MainInvoicingContact_Name": "",            # will be set later from record['lastname']
        "MainInvoicingContact_FirstName": "",       # will be set later from record['firstname']
        "MainInvoicingContact_Email": "",           # will be set later from record['email']
        "MainInvoicingContact_Phone": "",           # will be set later from record['isMainInvoicing']['telephone']
        "MainInvoicingContact_CellPhone": "",       # will be fallback if phone is missing

        # Optional - to be set using lookup or logic
        "SubFamilyId": "",                          # will be set later via customer group mapping
        "IntracommunityVATNumber": "",              # will be set later if available
        "SIREN": ""                                  # will be set later from company payload
    }


def generate_contact_entry(record):
    return {
        "ContactFields_Civility": "",     # it will be set later
        "ContactFields_Name": "",         # it will be set later
        "ContactFields_FirstName": "",    # it will be set later
        "ContactFields_Fax": "",          # it will be set later
        "ContactFields_Email": "",        # it will be set later
        "IsMainDelivery": "true"          # it will be set later
    }

def generate_shipping_address_entry(record):
    return {
        "AssociatedCustomerId": "",           # it will be set later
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
        "AssociatedCustomerId": "",           # will be set later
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
        store_successful_run_time(execution_date=datetime.utcnow(), **kwargs)
        logger.info("Completed sync for customers to SMB")

