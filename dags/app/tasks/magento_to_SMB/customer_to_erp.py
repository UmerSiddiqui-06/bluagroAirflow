from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.core.smb_client import SMBClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from app.core.core_utils.field_extractors import extract_default_shipping_address, extract_amcompany_custom_attribute_value_from_customer, extract_custom_attribute_value, extract_default_billing_address
from zoneinfo import ZoneInfo
def generate_contact_entry(record):
    company_id_of_customer = extract_amcompany_custom_attribute_value_from_customer(record, "company_id")
    super_user_of_company = None
    if company_id_of_customer:
        try:
            super_user_of_company = MagentoAPIClient.Company.get_by_id(company_id_of_customer)["super_user_id"]
        except Exception as e:
            logger.error(f"Error fetching company by ID {company_id_of_customer}: {e}")
    id_contact_ebp = extract_custom_attribute_value(record["custom_attributes"], "id_contact_ebp")
    shipping = extract_default_shipping_address(record["addresses"])
    billing = extract_default_billing_address(record["addresses"])

    # Base contact entry without address fields
    contact_entry = {
        "Id": id_contact_ebp if id_contact_ebp else None,
        "ContactFields_Civility": record.get("prefix", None),
        "ContactFields_Name": record.get("lastname", None),
        "ContactFields_FirstName": record.get("firstname", None),
        "ContactFields_Email": record.get("email", None),
        "IsMainDelivery": record['id'] == super_user_of_company,
    }
    sync_shipping = True
    if shipping and billing:
        if billing.get("id") == shipping.get("id"):
            sync_shipping = False

    if sync_shipping and shipping:
        contact_entry.update({
            "AddressFields_Address1": (shipping.get("street", []) + [None]*4)[0],
            "AddressFields_Address2": (shipping.get("street", []) + [None]*4)[1],
            "AddressFields_Address3": (shipping.get("street", []) + [None]*4)[2],
            "AddressFields_Address4": (shipping.get("street", []) + [None]*4)[3],
            "AddressFields_ZipCode": shipping.get("postcode", None),
            "AddressFields_City": shipping.get("city", None),
            "AddressFields_State": shipping.get("region", {}).get("region"),
            "AddressFields_CountryIsoCode": shipping.get("country_id", None),
            "ContactFields_Fax" : shipping.get("fax", None),
            "ContactFields_CellPhone": shipping.get("telephone", None),
            "ContactFields_Phone": shipping.get("telephone", None),
        })
    else:
        # Add all address fields with None values
        contact_entry.update({
            "AddressFields_Address1": None,
            "AddressFields_Address2": None,
            "AddressFields_Address3": None,
            "AddressFields_Address4": None,
            "AddressFields_ZipCode": None,
            "AddressFields_City": None,
            "AddressFields_State": None,
            "AddressFields_CountryIsoCode": None,
            "ContactFields_Fax": None,
            "ContactFields_CellPhone": None,
        })

    return contact_entry

def sync_customer_to_erp(**kwargs):

    try:
        logger.info("#################################################################################################")
        logger.info("--------------------------------Starting customer sync to SMB------------------------------------")
        logger.info("#################################################################################################")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)

        # Convert Airflow UTC → France local time (handles DST automatically)
        if last_run_date:
            # Convert Airflow UTC → France local time
            last_run_date = (
                last_run_date.replace(tzinfo=ZoneInfo("UTC"))
                .astimezone(ZoneInfo("Europe/Paris"))
                .replace(tzinfo=None)  # naive France local time for SQL Server
            )

        logger.info(f"Last successful run date (converted to Europe/Paris): {last_run_date} in sync_customer_to_erp")

        customers = MagentoAPIClient.Customer.get_all(last_run_date)



        for customer in customers:
            try:
                logger.info(f"=================================================================================================")
                logger.info(f"🚀 Processing customer {customer['id']}")
                customer_id = customer["id"]
                result = SMBClient.Contact.sync(generate_contact_entry(customer))
                logger.info(f"✅ Successfully {result} customer {customer_id}")
                logger.info(f"=================================================================================================")
            except Exception as e:
                logger.error(f"❌ Error processing customer {customer['id']}: {str(e)}", exc_info=True)
                raise e

    except Exception as e:
        logger.error(f"❌ Customer sync failed: {str(e)}", exc_info=True)
        raise e

    logger.info("#################################################################################################")
    logger.info("-------------------------------Finished customer sync to SMB-------------------------------------")
    logger.info("#################################################################################################")
