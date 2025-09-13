from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.core.smb_client import SMBClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from app.core.core_utils.field_extractors import extract_default_shipping_address, extract_amcompany_custom_attribute_value_from_customer, extract_custom_attribute_value, extract_default_billing_address
def generate_shipping_address_entry(address_data, customer_id):
    """Generate address entry for separate address sync"""
    
    # Extract id_adresse_ebp from address custom attributes
    id_adresse_ebp = extract_custom_attribute_value(address_data.get("custom_attributes", []), "id_adresse_ebp")
    
    address_entry = {
        "Id": id_adresse_ebp,
        "AddressFields_Address1": (address_data.get("street", []) + [None]*4)[0],
        "AddressFields_Address2": (address_data.get("street", []) + [None]*4)[1],
        "AddressFields_Address3": (address_data.get("street", []) + [None]*4)[2],
        "AddressFields_Address4": (address_data.get("street", []) + [None]*4)[3],
        "AddressFields_ZipCode": address_data.get("postcode", None),
        "AddressFields_City": address_data.get("city", None),
        "AddressFields_State": address_data.get("region", {}).get("region"),
        "AddressFields_CountryIsoCode": address_data.get("country_id", None),
        "IsMainDelivery": True,
    }
    
    return address_entry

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

    # Check if shipping address has id_adresse_ebp
    id_adresse_ebp = False
    if shipping:
        id_adresse_ebp = extract_custom_attribute_value(shipping.get("custom_attributes", []), "id_adresse_ebp")

    # Only sync shipping address to contact if:
    # 1. We should sync shipping (not same as billing)
    # 2. Shipping address doesn't have id_adresse_ebp (otherwise it will be synced separately)
    if sync_shipping and shipping and not id_adresse_ebp:
        contact_entry.update({
            "AddressFields_Address1": (shipping.get("street", []) + [None]*4)[0],
            "AddressFields_Address2": (shipping.get("street", []) + [None]*4)[1],
            "AddressFields_Address3": (shipping.get("street", []) + [None]*4)[2],
            "AddressFields_Address4": (shipping.get("street", []) + [None]*4)[3],
            "AddressFields_ZipCode": shipping.get("postcode", None),
            "AddressFields_City": shipping.get("city", None),
            "AddressFields_State": shipping.get("region", {}).get("region"),
            "AddressFields_CountryIsoCode": shipping.get("country_id", None),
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
            "ContactFields_CellPhone": None,
            "ContactFields_Phone": None,
        })

    return contact_entry

def sync_customer_to_erp(**kwargs):
    try:
        logger.info("#################################################################################################")
        logger.info("--------------------------------Starting customer sync to SMB------------------------------------")
        logger.info("#################################################################################################")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)

        logger.info(f"Last successful run date: {last_run_date} in sync_customer_to_erp")
        customers = MagentoAPIClient.Customer.get_all(last_run_date)

        for customer in customers:
            try:
                logger.info(f"=================================================================================================")
                logger.info(f"🚀 Processing customer {customer['id']}")
                customer_id = customer["id"]
                
                # Sync contact
                contact_result = SMBClient.Contact.sync(generate_contact_entry(customer))
                logger.info(f"✅ Successfully {contact_result} contact for customer {customer_id}")
                
                # Sync shipping address if it has id_adresse_ebp
                shipping = extract_default_shipping_address(customer["addresses"])
                billing = extract_default_billing_address(customer["addresses"])

                sync_shipping = False
                if (
                    not shipping
                    or (billing and shipping.get("id") == billing.get("id"))
                    or not extract_custom_attribute_value(shipping.get("custom_attributes", []), "id_adresse_ebp")
                ):
                    sync_shipping = False

                # Sync shipping address
                if sync_shipping:
                    address_entry = generate_shipping_address_entry(shipping, customer_id)
                    try:
                        address_result = SMBClient.Address.sync(address_entry)
                        logger.info(f"✅ Successfully {address_result} shipping address for customer {customer_id}")
                    except Exception as e:
                        logger.info(f"ℹ️  No separate address sync needed for customer {customer_id} (no id_adresse_ebp)")
                        raise Exception()
                                
                logger.info(f"=================================================================================================")
            except Exception as e:
                logger.error(f"❌ Error processing customer {customer['id']}: {str(e)}", exc_info=True)
                raise

    except Exception as e:
        logger.error(f"❌ Customer sync failed: {str(e)}", exc_info=True)
        raise

    logger.info("#################################################################################################")
    logger.info("-------------------------------Finished customer sync to SMB-------------------------------------")
    logger.info("#################################################################################################")