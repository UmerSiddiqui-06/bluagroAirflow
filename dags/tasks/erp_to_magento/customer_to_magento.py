from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger
from utils.list_utils import remove_none
import json

# --- Payload Generators ---

def generate_company_payload(record):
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

    # Get super_user_id
    super_user_contact = ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")
    super_user = MagentoAPIClient.Customer.get_by_id_contact_ebp(super_user_contact['Id'])
    super_user_id = super_user.get('id') if super_user else None

    # Remove super_user_id from customer_ids if present
    if super_user_id in customer_ids:
        customer_ids.remove(super_user_id)

    # Build custom attributes dict, skipping keys with None values
    custom_attrs = {
        "_1747233074347_347": record.get("SIREN"),
        "_1754292691875_875": record.get("Id"),
    }
    custom_attrs = {k: v for k, v in custom_attrs.items() if v is not None}

    return {
        "company_name": record["Name"],
        "legal_name": record["Name"],
        "company_email": record["MainInvoicingContact_Email"],
        "telephone": record["MainInvoicingContact_Phone"] or record["MainInvoicingContact_CellPhone"],
        "vat_tax_id": record["IntracommunityVATNumber"],
        "customer_group_id": (MagentoAPIClient.CustomerGroup.get_by_id_subfamily_ebp(record["SubFamilyId"]) or {}).get("id"),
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
            "amcompany_custom_attributes": json.dumps(custom_attrs) if custom_attrs else None,
        },
        "super_user_id": super_user_id,
        "customer_ids": customer_ids,
    }

# --- Send Functions ---
def send_company_payload(payload):
    logger.info(f"Sending company payload: {payload}")
    status = MagentoAPIClient.check_payload_status('company', payload)
    logger.info(f"Payload status: {status}")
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

        success_count = 0
        failure_count = 0

        if not rows:
            logger.warning("No customers found")
            return

        logger.info(f"Found {len(rows)} customers to process")
        for record in rows:
            try:
                if record["IsCustomerAccount"] == 0:
                    logger.info(f"Skipping customer {record['Id']} as its syncing is disabled")
                    continue

                logger.info(f"Processing customer {record['Id']}")
                send_company_payload(generate_company_payload(record))
                logger.info(f"Company for customer {record['Id']} processed successfully")
                success_count += 1

            except Exception as e:
                failure_count += 1
                logger.error(f"Failed to process customer {record['Id']}: {str(e)}", exc_info=True)
                continue

        logger.info(f"✅ sync_customer_to_magento finished: {success_count} success, {failure_count} failed")

    except Exception as e:
        logger.error(f"Error in sync_customer_to_magento: {str(e)}", exc_info=True)
        raise

    logger.info("sync_customer_to_magento task completed successfully")
