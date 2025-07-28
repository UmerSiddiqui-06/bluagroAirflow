from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

def generate_customer_entry(record):
    default_shipping = record["DefaultShipping"]
    default_billing = record["DefaultBilling"]
    
    return {
        "Id": None,  # Will be set later
        # Payment/Logistics
        "SettlementModeId": record["modalite_paiement"],
        "xx_Seuil_frais_de_port_gratuit_web": record["franco_port"],

        # Contact Info (MainDeliveryContact_*)
        "MainDeliveryContact_Civility": default_shipping["prefix"],
        "MainDeliveryContact_Name": default_shipping["lastname"],
        "MainDeliveryContact_FirstName": default_shipping["firstname"],
        "MainDeliveryContact_Fax": record["fax"],
        "MainDeliveryContact_Email": default_shipping["email"],       
        "MainDeliveryContact_Phone": default_shipping["telephone"],     
        "MainDeliveryContact_CellPhone": default_shipping["telephone"],

        # Main Delivery Address
        "MainDeliveryAddress_Address1": default_shipping["street"][0],
        "MainDeliveryAddress_Address2": default_shipping["street"][1],
        "MainDeliveryAddress_Address3": default_shipping["street"][2],
        "MainDeliveryAddress_Address4": default_shipping["street"][3],
        "MainDeliveryAddress_ZipCode": default_shipping["postcode"],
        "MainDeliveryAddress_City": default_shipping["city"],
        "MainDeliveryAddress_State": default_shipping["region"],
        "MainDeliveryAddress_CountryIsoCode": default_shipping["country_id"],

        # Main Invoicing Address
        "MainInvoicingAddress_Address1": default_billing["street"][0],
        "MainInvoicingAddress_Address2": default_billing["street"][1],
        "MainInvoicingAddress_Address3": default_billing["street"][2],
        "MainInvoicingAddress_Address4": default_billing["street"][3],
        "MainInvoicingAddress_ZipCode": default_billing["postcode"],
        "MainInvoicingAddress_City": default_billing["city"],
        "MainInvoicingAddress_State": default_billing["region"],
        "MainInvoicingAddress_CountryIsoCode": default_billing["country_id"],

        # Invoicing Contact
        "MainInvoicingContact_Civility": default_billing["prefix"],
        "MainInvoicingContact_Name": default_billing["lastname"],
        "MainInvoicingContact_FirstName": default_billing["firstname"],
        "MainInvoicingContact_Email": default_billing["email"],
        "MainInvoicingContact_Phone": default_billing["telephone"],
        "MainInvoicingContact_CellPhone": default_billing["telephone"],
    }

def generate_delivery_contact_entry(record):
    shipping = record["DefaultShipping"]
    return {
        "Id": record["id_contact_ebp"],
        "ContactFields_Civility": shipping["prefix"],
        "ContactFields_Name": shipping["lastname"],
        "ContactFields_FirstName": shipping["firstname"],
        "ContactFields_Fax": record["fax"],
        "ContactFields_Email": shipping["email"],
        "ContactFields_Phone": shipping["telephone"],
        "ContactFields_CellPhone": shipping["telephone"],
        "IsMainDelivery": "true"
    }

def generate_invoicing_contact_entry(record):
    billing = record["DefaultBilling"]
    return {
        "Id": record["id_contact_ebp"],
        "ContactFields_Civility": billing["prefix"],
        "ContactFields_Name": billing["lastname"],
        "ContactFields_FirstName": billing["firstname"],
        "ContactFields_Email": billing["email"],
        "ContactFields_Phone": billing["telephone"],
        "ContactFields_CellPhone": billing["telephone"],
        "IsMainInvoicing": "true"
    }

def generate_delivery_address_entry(record):
    shipping = record["DefaultShipping"]
    return {
        "AssociatedCustomerId": ERPDatabaseClient.Contact.get_by_id(record["id_contact_ebp"])["AssociatedCustomerId"],
        "AddressFields_Address1": shipping["street"][0],
        "AddressFields_Address2": shipping["street"][1] if len(shipping["street"]) > 1 else "",
        "AddressFields_Address3": shipping["street"][2] if len(shipping["street"]) > 2 else "",
        "AddressFields_Address4": shipping["street"][3] if len(shipping["street"]) > 3 else "",
        "AddressFields_ZipCode": shipping["postcode"],
        "AddressFields_City": shipping["city"],
        "AddressFields_State": shipping["region"],
        "AddressFields_CountryIsoCode": shipping["country_id"],
        "IsMainDelivery": "true"
    }

def generate_invoicing_address_entry(record):
    billing = record["DefaultBilling"]
    return {
        "AssociatedCustomerId": ERPDatabaseClient.Contact.get_by_id(record["id_contact_ebp"])["AssociatedCustomerId"],
        "AddressFields_Address1": billing["street"][0],
        "AddressFields_Address2": billing["street"][1] if len(billing["street"]) > 1 else "",
        "AddressFields_Address3": billing["street"][2] if len(billing["street"]) > 2 else "",
        "AddressFields_Address4": billing["street"][3] if len(billing["street"]) > 3 else "",
        "AddressFields_ZipCode": billing["postcode"],
        "AddressFields_City": billing["city"],
        "AddressFields_State": billing["region"],
        "AddressFields_CountryIsoCode": billing["country_id"],
        "IsMainInvoicing": "true"
    }

def sync_customer_to_erp(**kwargs):
    from datetime import datetime

    try:
        dag_id = kwargs.get('dag_id', __name__)
        logger.info("Starting customer sync to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run: {last_run_date}")

        logger.info(f"Fetching customers modified since: {last_run_date}")
        customers = MagentoAPIClient.Customer.get_all(last_run_date)

        if not customers:
            logger.warning("No customers found")
            return

        logger.info(f"Processing {len(customers)} customers")
        for customer in customers:
            try:
                customer_id = customer["id"]
                logger.info(f"Processing customer ID: {customer_id}")

                # Generate all payloads
                customer_payload = generate_customer_entry(customer)
                delivery_contact = generate_delivery_contact_entry(customer)
                invoicing_contact = generate_invoicing_contact_entry(customer)
                delivery_address = generate_delivery_address_entry(customer)
                invoicing_address = generate_invoicing_address_entry(customer)

                # Sync all components
                SMB.sync_customer(customer_payload)
                SMB.sync_contact(delivery_contact)
                SMB.sync_contact(invoicing_contact)
                SMB.sync_address(delivery_address)
                SMB.sync_address(invoicing_address)

                logger.success(f"Successfully synced customer {customer_id}")

            except KeyError as e:
                logger.error(f"Missing required field in customer {customer_id}: {e}")
            except Exception as e:
                logger.error(f"Error processing customer {customer_id}: {str(e)}")

    except Exception as e:
        logger.critical(f"Customer sync failed: {str(e)}", exc_info=True)
        raise
    finally:
        logger.info("Customer sync completed")
