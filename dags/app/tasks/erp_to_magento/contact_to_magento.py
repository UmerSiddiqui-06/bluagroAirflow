from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from app.core.core_utils.field_extractors import extract_custom_attribute_value
from app.core.core_utils.infer_gender import infer_gender
from app.utils.list_utils import remove_none
from app.utils.obfuscate_email import obfuscate_email
import os

def generate_customer_payload(record):
    custom_attributes = []

    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        logger.warning(f"Customer with ID {record['AssociatedCustomerId']} not found while processing contact {record['Id']}")
        erp_customer = {}
    else:
        modalite_paiement = erp_customer.get("SettlementModeId")
        if not modalite_paiement:
            logger.warning(f"Modalite de paiement not found for ERP customer {record['AssociatedCustomerId']}")
        else:
            _, label_to_value = MagentoAPIClient.CustomerAttributes.get_all_modalite_paiement()
            modalite_paiement_value = label_to_value.get(modalite_paiement)
            if modalite_paiement_value is None:
                logger.warning(f"Modalite de paiement '{modalite_paiement}' not found in Magento attributes")
            else:
                custom_attributes.append({"attribute_code": "modalite_paiement","value": modalite_paiement_value})

        franco_port = erp_customer.get("xx_Seuil_frais_de_port_gratuit_web")
        if not franco_port:
            logger.warning(f"Franco port not found for ERP customer {record['AssociatedCustomerId']}")
        else:
            custom_attributes.append({"attribute_code": "franco_port","value": str(franco_port)})

    custom_attributes.append({"attribute_code": "id_contact_ebp","value": str(record["Id"])})

    email = record["ContactFields_Email"]
    if os.environ.get("OBFUSCATE_EMAIL", "False"):
        email = obfuscate_email(record["ContactFields_Email"]) if email else None
    
    return {
        "email": email,
        "firstname": record["ContactFields_FirstName"],
        "lastname": record["ContactFields_Name"],
        "prefix": record.get("ContactFields_Civility"),
        "gender": infer_gender(record.get("ContactFields_Civility")),
        "custom_attributes": custom_attributes,
    }
def generate_shipping_address_payload(record):
    street = remove_none([
        record.get("AddressFields_Address1"),
        record.get("AddressFields_Address2"),
        record.get("AddressFields_Address3"),
        record.get("AddressFields_Address4"),
    ])
    
    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        logger.warning(f"Customer with ID {record['AssociatedCustomerId']} not found while processing shipping address for contact {record['Id']}")
        erp_customer = {}
    custom_attributes = []
    email_contact = record.get("ContactFields_Email")
    if os.environ.get("OBFUSCATE_EMAIL", "False"):
        email_contact = obfuscate_email(email_contact) if email_contact else None
    if email_contact is not None:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })

    payload = {
        "customer_id": MagentoAPIClient.Customer.get_by_id_contact_ebp(record["Id"])['id'],
        "firstname": record.get("ContactFields_FirstName"),
        "lastname": record.get("ContactFields_Name"),
        "prefix": record.get("ContactFields_Civility"),
        "telephone": record.get("ContactFields_CellPhone"),
        "street": street,
        "postcode": record.get("AddressFields_ZipCode"),
        "city": record.get("AddressFields_City"),
        "region": {
            "region": record.get("AddressFields_State")
        },
        "country_id": record.get("AddressFields_CountryIsoCode"),
        "custom_attributes": custom_attributes,
        "company": erp_customer.get("Name"),
        "vat_id": erp_customer.get("IntracommunityVATNumber"),
        "default_shipping": True
    }
    return payload

def generate_billing_address_payload(record):
    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        logger.warning(f"Customer with ID {record['AssociatedCustomerId']} not found while processing billing address for contact {record['Id']}")
        erp_customer = {}

    street = remove_none([
        erp_customer.get("MainInvoicingAddress_Address1"),
        erp_customer.get("MainInvoicingAddress_Address2"),
        erp_customer.get("MainInvoicingAddress_Address3"),
        erp_customer.get("MainInvoicingAddress_Address4"),
    ])

    magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["Id"]) or {}
    customer_id = magento_customer.get('id')

    custom_attributes = []
    email_contact = erp_customer.get("MainInvoicingContact_Email")
    if os.environ.get("OBFUSCATE_EMAIL", "False"):
        email_contact = obfuscate_email(email_contact) if email_contact else None
    if email_contact is not None:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })

    payload = {
        "customer_id": customer_id,
        "firstname": erp_customer.get("MainInvoicingContact_FirstName"),
        "lastname": erp_customer.get("MainInvoicingContact_Name"),
        "prefix": erp_customer.get("MainInvoicingContact_Civility"),
        "telephone": erp_customer.get("MainInvoicingContact_CellPhone"),
        "street": street,
        "postcode": erp_customer.get("MainInvoicingAddress_ZipCode"),
        "city": erp_customer.get("MainInvoicingAddress_City"),
        "region": {
            "region": erp_customer.get("MainInvoicingAddress_State")
        },
        "country_id": erp_customer.get("MainInvoicingAddress_CountryIsoCode"),
        "custom_attributes": custom_attributes,
        "company": erp_customer.get("Name"),
        "vat_id": erp_customer.get("IntracommunityVATNumber"),
        "default_billing": True
    }
    return payload

def send_customer_payload(payload):
    MagentoAPIClient.Customer.sync(payload)

def send_address_payload(payload):
    MagentoAPIClient.Address.sync(payload)
    
def process_contact(record):
    try:
        if record["xx_customer_magento"] == 0 and record["IsMainDelivery"] == 0:
            logger.info(f"Skipping contact {record['Id']} as syncing is disabled")
            return True  # skip without failure

        erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
        
        if not erp_customer:
            logger.info(f"Skipping contact {record['Id']} as associated customer {record['AssociatedCustomerId']} not found")
            return True  # skip without failure
        else:
            if not erp_customer.get("xx_customer_magento", True) or not erp_customer.get("ActiveState", True):
                logger.info(f"Skipping contact {record['Id']} as its customer account is disabled")
                return True
            payload = generate_customer_payload(record)
            logger.debug(f"Syncing customer payload: {payload}")
            send_customer_payload(payload)
            logger.info(f"✅ Customer for contact {record['Id']} processed successfully")
            UseInvoicingAddressAsDeliveryAddress = erp_customer.get("UseInvoicingAddressAsDeliveryAddress", False)
            if UseInvoicingAddressAsDeliveryAddress:
                billing_address_payload = generate_billing_address_payload(record)
                billing_address_payload['default_shipping'] = True
                send_address_payload(billing_address_payload)
                logger.info(f"✅ Billing address for contact {record['Id']} processed successfully and set as default shipping address")
                return True
             
        send_address_payload(generate_billing_address_payload(record))
        logger.info(f"✅ Billing address for contact {record['Id']} processed successfully")
        send_address_payload(generate_shipping_address_payload(record))
        logger.info(f"✅ Shipping address for contact {record['Id']} processed successfully")

        return True
    except Exception as e:
        logger.error(f"❌ Failed to process contact {record['Id']}: {str(e)}", exc_info=True)
        return False

def cleanup_customer(customer):
    try:
        id_contact_ebp = extract_custom_attribute_value(customer.get("custom_attributes", []), "id_contact_ebp")

        if not id_contact_ebp:
            logger.warning(f"Skipping Magento customer ID {customer['id']} due to missing id_contact_ebp")
            return True

        erp_contact = None
        try:
            erp_contact = ERPDatabaseClient.Contact.get_by_id(id_contact_ebp)
        except Exception as e:
            logger.error(f"❌ Failed to fetch ERP contact {id_contact_ebp}: {str(e)}", exc_info=True)
            return False

        if not erp_contact or not erp_contact["xx_customer_magento"]:
            try:
                MagentoAPIClient.Customer.delete(customer["id"])
                logger.info(f"✅ Deleted Magento customer ID {customer['id']}")
            except Exception as e:
                logger.error(f"❌ Failed to delete Magento customer ID {customer['id']}: {str(e)}", exc_info=True)
            return True
        return True

    except Exception as e:
        logger.error(f"❌ Error while processing Magento customer ID {customer.get('id', 'UNKNOWN')}: {str(e)}", exc_info=True)
        return False

def sync_contact_to_magento(**kwargs):
    try:
        logger.info("Starting contact sync to Magento")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_contact_to_magento")

        logger.info("Fetching contacts...")
        rows = ERPDatabaseClient.Contact.get_all(last_run_date, 1)

        if not rows:
            logger.info("No new contacts to sync")
            logger.info("✅ Contact Sync Summary: Success = 0, Failures = 0")
            return
            
        logger.info(f"Found {len(rows)} contacts to process")

        success_count = 0
        failure_count = 0

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(process_contact, record): record for record in rows}

            for future in as_completed(futures):
                if future.result():
                    success_count += 1
                else:
                    failure_count += 1

        logger.info(f"✅ Sync completed: {success_count} successful, {failure_count} failed")

        # --- Cleanup of stale Magento customers ---
        logger.info("Starting cleanup of stale Magento customers...")
        try:
            magento_customers = MagentoAPIClient.Customer.get_all()
            logger.info(f"Found {len(magento_customers)} Magento customers for cleanup")
        except Exception as e:
            logger.error(f"❌ Failed to fetch Magento customers: {str(e)}", exc_info=True)
            raise

        cleanup_success = 0
        cleanup_failure = 0

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(cleanup_customer, customer): customer for customer in magento_customers}

            for future in as_completed(futures):
                if future.result():
                    cleanup_success += 1
                else:
                    cleanup_failure += 1

        logger.info(f"✅ Cleanup completed: {cleanup_success} successful, {cleanup_failure} failed")

    except Exception as e:
        logger.error(f"Error during contact sync: {str(e)}", exc_info=True)
        raise

    logger.info("Contact sync task fully completed")
