from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from core.smb_client import SMBClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger
from core.core_utils.field_extractors import extract_default_shipping_address, extract_amcompany_custom_attribute_value
def generate_contact_entry(record):
    logger.debug(f"record: {record}")
    company_id_of_customer = extract_amcompany_custom_attribute_value(record["extension_attributes"], "company_id")
    logger.debug(f"company_id_of_customer: {company_id_of_customer}")
    super_user_of_company = MagentoAPIClient.Company.get_by_id(company_id_of_customer)["super_user_id"]
    logger.debug(f"super_user_of_company: {super_user_of_company}")
    shipping = extract_default_shipping_address(record["addresses"])
    logger.debug(f"shipping: {shipping}")
    return {
        "Id": record["id_contact_ebp"],
        "ContactFields_Civility": shipping["prefix"],
        "ContactFields_Name": shipping["lastname"],
        "ContactFields_FirstName": shipping["firstname"],
        "ContactFields_Fax": record["fax"],
        "ContactFields_Email": shipping["email"],
        "ContactFields_Phone": shipping["telephone"],
        "ContactFields_CellPhone": shipping["telephone"],

        # Address fields
        "AddressFields_Address1": shipping["street"][0],
        "AddressFields_Address2": shipping["street"][1],
        "AddressFields_Address3": shipping["street"][2],
        "AddressFields_Address4": shipping["street"][3],
        "AddressFields_ZipCode": shipping["postcode"],
        "AddressFields_City": shipping["city"],
        "AddressFields_State": shipping["region"]["region"],
        "AddressFields_CountryIsoCode": shipping["country_id"],
        "IsMainDelivery": company_id_of_customer == super_user_of_company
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