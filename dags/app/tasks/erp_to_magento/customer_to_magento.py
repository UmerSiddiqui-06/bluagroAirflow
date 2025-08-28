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
    try:
        logger.info(f"🚀 Processing customer {record['Id']}")
        if record["xx_company_magento"] == 0 or record["ActiveState"] != 0:
            logger.info(f"Skipping customer {record['Id']} as its syncing is disabled")
            return "skipped"
        # Process the Subfamily
        try:
            customer_group_payload  = ERPDatabaseClient.CustomerSubFamily.get_by_id(record["SubFamilyId"])
            if not customer_group_payload:
                logger.Warning(f"Subfamily not found for customer {record['Id']}, Constructing subfamily from customer")
                customer_group_payload = {
                    "Id" : record["Id"],
                    "Caption" : record["Name"],
                }   

            process_customer_subfamily(customer_group_payload)
            logger.info(f"✅ Subfamily for customer {record['Id']} processed successfully")
        except Exception as e:
            logger.error(f"❌ Failed to process subfamily for customer {record['Id']}: {str(e)}", exc_info=True)
        # Process all Contacts
        
        contacts=ERPDatabaseClient.Contact.get_by_customer(record["Id"])
        for contact in contacts:
            try:
                result = process_contact(contact)
                if result == "skipped":
                    logger.info(f"Skipping contact for customer {record['Id']} as its syncing is disabled")
                elif result == "success":
                    logger.info(f"✅ Contact for customer {record['Id']} processed successfully")
            except Exception as e:
                logger.error(f"❌ Failed to process contact {contact['Id']}: {str(e)}", exc_info=True)

        # Process the Company
        payload = generate_company_payload(record)
        MagentoAPIClient.Company.sync(payload)
        logger.info(f"✅ Company for customer {record['Id']} processed successfully")
        return "success"

    except Exception as e:
        logger.error(f"❌ Failed to process customer {record['Id']}: {str(e)}", exc_info=True)
        return "failed"

# --- Main Task Function for DAG ---
def sync_customer_to_magento(**kwargs):
    try:
        logger.info("#################################################################################################")
        logger.info("------------------------------Starting customer sync to Magento----------------------------------")
        logger.info("#################################################################################################")

        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_to_magento")

        logger.info("Fetching customers...")
        rows = ERPDatabaseClient.Customer.get_all(last_run_date)

        if not rows:
            logger.warning("No customers found")
            logger.info("✅ Customer Sync Summary: Success = 0, Failures = 0")
            return

        logger.info(f"Found {len(rows)} customers to process")

        success_count = 0
        failure_count = 0
        skipped_count = 0

        for record in rows:
            result = process_customer(record)
            if result == "success":
                success_count += 1
            elif result == "failed":
                failure_count += 1
            elif result == "skipped":
                skipped_count += 1

        logger.info(
            f"✅ sync_customer_to_magento finished: "
            f"{success_count} success, {failure_count} failed, {skipped_count} skipped"
        )

    except Exception as e:
        logger.error(f"Error in sync_customer_to_magento: {str(e)}", exc_info=True)
        raise

    logger.info("#################################################################################################")
    logger.info("------------------------------Finished customer sync to Magento-----------------------------------")
    logger.info("#################################################################################################")
