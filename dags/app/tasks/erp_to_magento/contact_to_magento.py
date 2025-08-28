from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from app.core.core_utils.field_extractors import extract_custom_attribute_value
from app.core.core_utils.infer_gender import infer_gender
from app.utils.list_utils import remove_none
from app.utils.obfuscate_email import obfuscate_email
from airflow.configuration import conf
import os

from app.tasks.erp_to_magento.thirdreference_to_magento import process_third_reference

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
    if conf.get('email', 'OBFUSCATE_EMAIL', fallback='False').lower() == 'true':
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
    if conf.get('email', 'OBFUSCATE_EMAIL', fallback='False').lower() == 'true':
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
        "telephone": record.get("ContactFields_CellPhone") or record.get("ContactFields_Phone"),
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
    if conf.get('email', 'OBFUSCATE_EMAIL', fallback='False').lower() == 'true':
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
        "telephone": erp_customer.get("MainInvoicingContact_CellPhone") or erp_customer.get("MainInvoicingContact_Phone"),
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


    
def process_contact(record):
    try:
        # Process Customer

        if record["xx_customer_magento"] == 0:
            logger.info(f"Skipping contact {record['Id']} as syncing is disabled")
            return True  # skip without failure

        erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
        
        if not erp_customer:
            logger.info(f"Skipping contact {record['Id']} as associated customer {record['AssociatedCustomerId']} not found")
            return True  # skip without failure

        if erp_customer["xx_company_magento"]==0 or erp_customer["ActiveState"] !=0:
            logger.info(f"Skipping contact {record['Id']} as its customer account is disabled")
            return True
            
        try:
            MagentoAPIClient.Customer.sync(generate_customer_payload(record))
            logger.info(f"✅ Customer for contact {record['Id']} processed successfully")
        except Exception as e:
            logger.error(f"❌ Failed to process customer for contact {record['Id']}: {str(e)}")
            return False

        # Process Addresses for Contact

        UseInvoicingContactAsDeliveryContact = erp_customer.get("UseInvoicingContactAsDeliveryContact", False)
        if UseInvoicingContactAsDeliveryContact:
            billing_address_payload = generate_billing_address_payload(record)
            billing_address_payload['default_shipping'] = True
            try:
                MagentoAPIClient.Address.sync(billing_address_payload)
                logger.info(f"✅ Billing + shipping address for contact {record['Id']} processed successfully")
            except Exception as e:
                logger.error(f"❌ Failed to process billing + shipping address for contact {record['Id']}: {str(e)}")
        else:
            try:     
                MagentoAPIClient.Address.sync(generate_billing_address_payload(record))
                logger.info(f"✅ Billing address for contact {record['Id']} processed successfully")
            except Exception as e:
                logger.error(f"❌ Failed to process billing address for contact {record['Id']}: {str(e)}")

            try:
                MagentoAPIClient.Address.sync(generate_shipping_address_payload(record))
                logger.info(f"✅ Shipping address for contact {record['Id']} processed successfully")
            except Exception as e:
                logger.error(f"❌ Failed to process shipping address for contact {record['Id']}: {str(e)}")
        
        # Process Third Reference for Contact

        third_refs = ERPDatabaseClient.ThirdReference.get_by_third_id(record["Id"])
        if not third_refs:
            logger.info(f"No third references found for contact {record['Id']}")
            return True
        for third_ref in third_refs:
            try:
                result=process_third_reference(third_ref)
                if result == "skipped":
                    logger.info(f"Skipping third reference {third_ref['Id']} as its syncing is disabled")
                elif result == "success":
                    logger.info(f"✅ Third reference ({third_ref['Id']}) processed successfully")
            except Exception as e:
                logger.error(f"❌ Failed to process third reference {third_ref['Id']}: {str(e)}", exc_info=True)
                return False


    except Exception as e:
        logger.error(f"❌ Failed to process contact {record['Id']}: {str(e)}", exc_info=True)
        return False

def sync_contact_to_magento(**kwargs):
    try:
        logger.info("#################################################################################################")
        logger.info("------------------------------Starting contact sync to Magento----------------------------------")
        logger.info("#################################################################################################")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_contact_to_magento")

        logger.info("Fetching contacts...")
        rows = ERPDatabaseClient.Contact.get_all(last_run_date)

        if not rows:
            logger.info("No new contacts to sync")
            logger.info("✅ Contact Sync Summary: Success = 0, Failures = 0")
            return
            
        logger.info(f"Found {len(rows)} contacts to process")

        success_count = 0
        failure_count = 0

        for record in rows:
            if process_contact(record):
                success_count += 1
            else:
                failure_count += 1

        logger.info(f"✅ Sync completed: {success_count} successful, {failure_count} failed")

    except Exception as e:
        logger.error(f"Error during contact sync: {str(e)}", exc_info=True)
        raise

    logger.info("#################################################################################################")
    logger.info("----------------------------Finished contact sync to Magento-------------------------------------")
    logger.info("#################################################################################################")
