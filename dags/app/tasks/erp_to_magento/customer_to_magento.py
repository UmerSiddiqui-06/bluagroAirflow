from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from app.utils.obfuscate_email import obfuscate_email
from airflow.configuration import conf

from app.tasks.erp_to_magento.customersubfamily_to_magento import process_customer_subfamily
from app.tasks.erp_to_magento.contact_to_magento import process_contact

import json
import uuid
import os

# --- Custom JSON Encoder for UUIDs ---
class UUIDEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, uuid.UUID):
            return str(obj)
        return super().default(obj)

# --- Payload Generators ---
def generate_company_payload(record):
    # Get super_user_id
    super_user_id = None
    if record["UseInvoicingContactAsDeliveryContact"]:
        super_user_contact = ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "invoicing")
    else:
        super_user_contact = ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")
    if not super_user_contact:
        raise ValueError(f"No main delivery contact found for customer {record['Id']}")
    else:
        # Fetch the super user from Magento
        try:
            super_user = MagentoAPIClient.Customer.get_by_id_contact_ebp(super_user_contact['Id'])
            super_user_id = super_user.get('id') if super_user else None
        except ValueError as e:
            raise ValueError(f"Failed to fetch super user for contact {super_user_contact['Id']}: {e}")

    # Get customer_ids
    customer_ids = []
    contacts = ERPDatabaseClient.Contact.get_by_customer(record["Id"])
    for contact in contacts:
        try:
            customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(contact["Id"])
            if customer and "id" in customer:
                customer_ids.append(customer["id"])
        except ValueError:
            logger.warning(f"No Magento customer found for contact id {contact['Id']}")
            # skip missing customers

    # Remove super_user_id from customer_ids if present
    if super_user_id in customer_ids:
        customer_ids.remove(super_user_id)

    # Build custom attributes dict, skipping keys with None values
    custom_attrs = {
        "_1747233074347_347": record.get("Siren"),
        "_1754292691875_875": record.get("Id"),
    }
    custom_attrs = {k: v for k, v in custom_attrs.items() if v is not None}

    company_email = record["MainInvoicingContact_Email"]
    if conf.get('email', 'OBFUSCATE_EMAIL', fallback='False').lower() == 'true':
        company_email = obfuscate_email(company_email) if company_email else None
    return {
        "company_name": record["Name"],
        "legal_name": record["Name"],
        "status": conf.get("company", "COMPANY_STATUS", fallback=1),
        "admin_email_store": conf.get("company", "ADMIN_EMAIL_STORE", fallback=1),
        "company_email": company_email,
        "telephone": record.get("MainInvoicingContact_CellPhone") or record.get("MainInvoicingContact_Phone"),
        "vat_tax_id": record["IntracommunityVATNumber"],
        "customer_group_id": MagentoAPIClient.CustomerGroup.get_by_id_subfamily_ebp(record["SubFamilyId"] or record["Id"])["id"],
        "street": "\n".join(
            filter(None, [
                record["MainInvoicingAddress_Address1"],
                record["MainInvoicingAddress_Address2"],
                record["MainInvoicingAddress_Address3"],
                record["MainInvoicingAddress_Address4"],
            ])
        ),
        "postcode": record["MainInvoicingAddress_ZipCode"],
        "city": record["MainInvoicingAddress_City"],
        "region": record["MainInvoicingAddress_State"],
        "country_id": record["MainInvoicingAddress_CountryIsoCode"],
        "extension_attributes": {
            "amcompany_custom_attributes": (
                json.dumps(custom_attrs, cls=UUIDEncoder) if custom_attrs else None
            ),
        },
        "super_user_id": super_user_id,
        "customer_ids": customer_ids,
    }


# --- Worker Function ---
def process_customer(record):
    """Handles one customer's company sync."""
    if record["xx_company_magento"] == 0 or record["ActiveState"] != 0:
        return "skipped"
    # Process the Subfamily
    try:
        logger.info(f"-------------------------------------------------------------------------------------------------")   
        logger.info(f"🚀 Processing subfamily for customer {record['Id']}")
        customer_subfamily  = ERPDatabaseClient.CustomerSubFamily.get_by_id(record["SubFamilyId"])
        if not customer_subfamily:
            logger.info(f"Subfamily not found, Constructing subfamily from customer")
            customer_subfamily = {
                "Id" : record["Id"],
                "Caption" : record["Name"],
            }   
        else:
            logger.info(f"Subfamily {customer_subfamily['Id']} found")
        process_customer_subfamily(customer_subfamily)
        logger.info(f"✅ Subfamily for customer {record['Id']} processed successfully")
        logger.info(f"-------------------------------------------------------------------------------------------------")
    except Exception as e:
        logger.error(f"❌ Failed to process subfamily for customer {record['Id']}: {str(e)}", exc_info=True)
        raise e
    # Process all Contacts
    contacts=ERPDatabaseClient.Contact.get_by_customer(record["Id"])
    for contact in contacts:
        try:
            logger.info(f"-------------------------------------------------------------------------------------------------")
            logger.info(f"🚀 Processing contact {contact['Id']}")
            result = process_contact(contact)
            if result == "skipped":
                logger.info(f"Skipping contact {contact['Id']} as its syncing is disabled")
            elif result == "success":
                logger.info(f"✅ Contact{contact['Id']} processed successfully")
            logger.info(f"-------------------------------------------------------------------------------------------------")
        except Exception as e:
            logger.error(f"❌ Failed to process contact {contact['Id']}: {str(e)}", exc_info=True)
            raise e
    # Process the Company
    payload = generate_company_payload(record)
    MagentoAPIClient.Company.sync(payload)
    return "success"



