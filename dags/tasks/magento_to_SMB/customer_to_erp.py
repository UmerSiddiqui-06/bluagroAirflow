from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from core.smb_client import SMBClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger
from core.core_utils.field_extractors import extract_default_shipping_address, extract_amcompany_custom_attribute_value, extract_custom_attribute_value
def generate_contact_entry(record):
    logger.debug(f"_____________Generating contact entry for record: {record}")
    company_id_of_customer = extract_amcompany_custom_attribute_value(record["extension_attributes"], "company_id")
    super_user_of_company=None
    if company_id_of_customer:
        try:
            super_user_of_company = MagentoAPIClient.Company.get_by_id(company_id_of_customer)["super_user_id"]
        except Exception as e:
            logger.error(f"Error fetching company by ID {company_id_of_customer}: {e}")
    logger.debug(f"company_id_of_customer: {company_id_of_customer}")
    logger.debug(f"super_user_of_company: {super_user_of_company}")
    id_contact_ebp = extract_custom_attribute_value(record["custom_attributes"], "id_contact_ebp")

    shipping = extract_default_shipping_address(record["addresses"])
    logger.debug(f"shipping: {shipping}")
    return {
        "Id": id_contact_ebp if id_contact_ebp else None,
        "ContactFields_Civility": record.get("prefix", None),
        "ContactFields_Name": record.get("lastname", None),
        "ContactFields_FirstName": record.get("firstname", None),
        "ContactFields_Fax": shipping.get("fax", None) if shipping else None,
        "ContactFields_Email": record.get("email", None),
        "ContactFields_Phone": shipping.get("telephone", None) if shipping else None,
        "ContactFields_CellPhone": shipping.get("telephone", None) if shipping else None,

        # Address fields
        "AddressFields_Address1": (shipping.get("street", []) + [None]*4)[0] if shipping else None,
        "AddressFields_Address2": (shipping.get("street", []) + [None]*4)[1] if shipping else None,
        "AddressFields_Address3": (shipping.get("street", []) + [None]*4)[2] if shipping else None,
        "AddressFields_Address4": (shipping.get("street", []) + [None]*4)[3] if shipping else None,
        "AddressFields_ZipCode": shipping.get("postcode", None) if shipping else None,
        "AddressFields_City": shipping.get("city", None) if shipping else None,
        "AddressFields_State": shipping.get("region", {}).get("region") if shipping else None,
        "AddressFields_CountryIsoCode": shipping.get("country_id", None) if shipping else None,
        "IsMainDelivery": record['id'] == super_user_of_company
    }

def sync_customer_to_erp(**kwargs):
    success_count = 0
    failure_count = 0

    try:
        dag_id = kwargs.get('dag').dag_id
        logger.info("Starting customer sync to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run: {last_run_date}")

        customers = MagentoAPIClient.Customer.get_all(last_run_date)

        if not customers:
            logger.warning("No customers found")
            return

        logger.info(f"Processing {len(customers)} customers")

        for customer in customers:
            try:
                customer_id = customer["id"]
                logger.info(f"Processing customer ID: {customer_id}")

                SMBClient.Contact.sync(generate_contact_entry(customer))

                logger.info(f"Successfully synced customer {customer_id}")
                success_count += 1

            except KeyError as e:
                logger.error(f"Missing required field in customer {customer.get('id', 'UNKNOWN')}: {e}")
                failure_count += 1
            except Exception as e:
                logger.error(f"Error processing customer {customer.get('id', 'UNKNOWN')}: {str(e)}", exc_info=True)
                failure_count += 1

    except Exception as e:
        logger.error(f"Customer sync failed: {str(e)}", exc_info=True)
        raise

    finally:
        logger.info(f"Customer Sync Summary: Success = {success_count}, Failures = {failure_count}")
        logger.info("Customer sync completed")