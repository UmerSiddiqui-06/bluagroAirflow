from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from app.utils.obfuscate_email import obfuscate_email
from airflow.configuration import conf

from app.tasks.erp_to_magento.customersubfamily_to_magento import process_customer_subfamily
from app.tasks.erp_to_magento.contact_to_magento import process_contact
from app.tasks.erp_to_magento.cleanup_company import cleanup_company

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
def require(value, field_name, error_log, custom_message=None):
    """Check if value exists and log detailed error if not"""
    if not value:
        if custom_message:
            error_log.append(custom_message)
        else:
            error_log.append(f"Missing required field: {field_name}")
    return value

def generate_company_payload(record):
    error_log = []
    
    # Get super_user_id
    super_user_id = None
    if record["UseInvoicingContactAsDeliveryContact"]:
        super_user_contact = ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "invoicing")
    else:
        super_user_contact = ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")
    
    if not super_user_contact:
        error_log.append(f"No main delivery contact found for customer {record['Id']}")
    else:
        # Fetch the super user from Magento
        try:
            super_user = MagentoAPIClient.Customer.get_by_id_contact_ebp(super_user_contact['Id'])
            super_user_id = super_user.get('id') if super_user else None
            if not super_user_id:
                error_log.append(f"No id field in Magento customer for contact {super_user_contact['Id']}")
        except ValueError as e:
            error_log.append(f"Failed to fetch super user for contact {super_user_contact['Id']}: {e}")

    # Get customer_ids
    customer_ids = []
    contacts = ERPDatabaseClient.Contact.get_by_customer(record["Id"])
    for contact in contacts:
        try:
            customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(contact["Id"])
            if customer and "id" in customer:
                customer_ids.append(customer["id"])
        except ValueError:
            logger.info(f"No Magento customer found for contact id {contact['Id']}")
            # skip missing customers

    # Remove super_user_id from customer_ids if present
    if super_user_id in customer_ids:
        customer_ids.remove(super_user_id)

    # Build custom attributes dict, skipping keys with None values
    custom_attrs = {
        "_1747233074347_347": require(record.get("Siren"), "custom_attributes/_1747233074347_347 (Siren)", error_log),
        "_1754292691875_875": record.get("Id"),
    }
    custom_attrs = {k: v for k, v in custom_attrs.items() if v is not None}

    company_email = record["MainInvoicingContact_Email"]
    if os.getenv('OBFUSCATE_EMAIL', 'False').lower() == 'true':
        company_email = obfuscate_email(company_email) if company_email else None

    thirdlanguage_map = {
        "FR": 1,
        "IT": 3,
    }
    admin_email_store = thirdlanguage_map.get(record["ThirdLanguage"], None)
    if admin_email_store is None:
        error_log.append(f"Unable to map third language {record['ThirdLanguage']} to admin email store")
    
    # Check all required fields with detailed error messages
    require(record["Name"], "company_name", error_log)
    require(admin_email_store, "admin_email_store", error_log)
    require(company_email, "company_email", error_log)
    
    # Check telephone
    telephone = record.get("MainInvoicingContact_CellPhone") or record.get("MainInvoicingContact_Phone")
    require(telephone, "telephone", error_log)
    
    # Check address fields
    street = "\n".join(
        filter(None, [
            record["MainInvoicingAddress_Address1"],
            record["MainInvoicingAddress_Address2"],
            record["MainInvoicingAddress_Address3"],
            record["MainInvoicingAddress_Address4"],
        ])
    )
    require(street, "street", error_log)
    
    require(record["MainInvoicingAddress_ZipCode"], "postcode", error_log)
    require(record["MainInvoicingAddress_City"], "city", error_log)
    require(record["MainInvoicingAddress_CountryIsoCode"], "country_id", error_log)
    require(super_user_id, "super_user_id", error_log)

    # If there are any errors, log them all and raisexception
    if error_log:
        error_message = f"Validation errors for customer {record['Id']}:\n" + "\n".join(error_log)
        logger.error(error_message)
        raise Exception()

    # Build the payload if all required fields are present
    return {
        "company_name": record["Name"],
        "legal_name": record["Name"],
        "status": 1,  # 1 -> Active
        "admin_email_store": admin_email_store,
        "company_email": company_email,
        "telephone": telephone,
        "vat_tax_id": record["IntracommunityVATNumber"],
        "customer_group_id": MagentoAPIClient.CustomerGroup.get_by_id_subfamily_ebp(record["SubFamilyId"] or str(record["Id"]).split('-')[-1])["id"],
        "street": street,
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
    try:
        """Handles one customer's company sync."""
        if record["xx_company_magento"] == 0 or record["ActiveState"] != 0:
            try:
                result = cleanup_company(record)
                return "success"
            except Exception as e:
                logger.error(f"❌ Error processing customer Id: {record['Id']}, Name: {record['Name']} for cleanup: {str(e)}")
                raise
        # Process the Subfamily
        try:
            logger.info(f"-------------------------------------------------------------------------------------------------")   
            customer_subfamily  = ERPDatabaseClient.CustomerSubFamily.get_by_id(record["SubFamilyId"])
            if not customer_subfamily:
                customer_subfamily = {
                    "Id" : str(record["Id"]).split('-')[-1],
                    "Caption" : record["Name"],
                }   
            process_customer_subfamily(customer_subfamily)
            logger.info(f"-------------------------------------------------------------------------------------------------")
        except Exception as e:
            raise
        # Process all Contacts
        contacts=ERPDatabaseClient.Contact.get_by_customer(record["Id"])
        logger.info(f"Found {len(contacts)} contacts for customer Id: {record['Id']}, Name: {record['Name']}")
        for contact in contacts:
            try:
                logger.info(f"-------------------------------------------------------------------------------------------------")
                process_contact(contact)
                logger.info(f"-------------------------------------------------------------------------------------------------")
            except Exception as e:
                raise
        logger.info(f"-------------------------------------------------------------------------------------------------")
        # Process the Company
        payload = generate_company_payload(record)
        result = MagentoAPIClient.Company.sync(payload)
        logger.info(f"✅ Company for customer Id: {record['Id']}, Name: {record['Name']} {result} successfully")
        return 
    except Exception as e:
        logger.error(f"❌ Error processing customer Id: {record['Id']}, Name: {record['Name']}: {str(e)}", exc_info=True)
        raise



