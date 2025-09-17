from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from app.utils.obfuscate_email import obfuscate_email
from app.core.core_utils.infer_gender import infer_gender
from app.utils.list_utils import remove_none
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
    # ------------------- Super User Logic -------------------
    super_user_id = None
    if record["UseInvoicingContactAsDeliveryContact"]:
        super_user_contact = ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "invoicing")
    else:
        super_user_contact = ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")
    if super_user_contact:
        try:
            super_user = MagentoAPIClient.Customer.get_by_id_contact_ebp(super_user_contact['Id'])
        except ValueError:
            pass
        super_user_id = super_user.get('id') if super_user else None
    require(super_user_id, "super_user_id", error_log)
    # ------------------- Customer IDs -------------------
    customer_ids = []
    contacts = ERPDatabaseClient.Contact.get_by_customer(record["Id"])
    for contact in contacts:
        try:
            customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(contact["Id"])
            if customer and "id" in customer:
                customer_ids.append(customer["id"])
        except ValueError:
            pass

    if super_user_id in customer_ids:
        customer_ids.remove(super_user_id)

    # ------------------- Custom Attributes -------------------
    custom_attrs = {
        "_1747233074347_347": require(record.get("Siren"), "custom_attributes/_1747233074347_347 (Siren)", error_log),
        "_1754292691875_875": record.get("Id"),
    }
    custom_attrs = {k: v for k, v in custom_attrs.items() if v is not None}

    # ------------------- Company Email -------------------
    company_email = record["MainInvoicingContact_Email"]
    if os.getenv('OBFUSCATE_EMAIL', 'False').lower() == 'true':
        company_email = obfuscate_email(company_email) if company_email else None
    require(company_email, "company_email", error_log)

    # ------------------- Admin Email Store Mapping -------------------
    thirdlanguage_map = {
        "FR": 1, 
        "IT": 3
    }
    admin_email_store = thirdlanguage_map.get(record["ThirdLanguage"], None)
    require(admin_email_store, "admin_email_store", error_log)

    # ------------------- Company Name -------------------
    require(record["Name"], "company_name", error_log)
    
    # ------------------- Telephone -------------------
    telephone = record.get("MainInvoicingContact_CellPhone") or record.get("MainInvoicingContact_Phone")
    require(telephone, "telephone", error_log)

    # ------------------- Address (Primary Source: Customer record) -------------------
    street_parts = [
        record.get("MainInvoicingAddress_Address1"),
        record.get("MainInvoicingAddress_Address2"),
        record.get("MainInvoicingAddress_Address3"),
        record.get("MainInvoicingAddress_Address4"),
    ]
    street = "\n".join(filter(None, street_parts))

    postcode = record.get("MainInvoicingAddress_ZipCode")
    city = record.get("MainInvoicingAddress_City")
    state = record.get("MainInvoicingAddress_State")
    country = record.get("MainInvoicingAddress_CountryIsoCode")

    # ------------------- Address Fallback -------------------
    if not (street and postcode and city and country):
        if record["UseInvoicingContactAsDeliveryContact"]:
            fallback_addr = ERPDatabaseClient.Address.get_main_by_customer(record["Id"], "invoicing")
        else:
            fallback_addr = ERPDatabaseClient.Address.get_main_by_customer(record["Id"], "delivery")

        if fallback_addr:
            street_parts = [
                fallback_addr.get("AddressFields_Address1"),
                fallback_addr.get("AddressFields_Address2"),
                fallback_addr.get("AddressFields_Address3"),
                fallback_addr.get("AddressFields_Address4"),
            ]
            street = "\n".join(filter(None, street_parts))
            postcode = fallback_addr.get("AddressFields_ZipCode")
            city = fallback_addr.get("AddressFields_City")
            state = fallback_addr.get("AddressFields_State")
            country = fallback_addr.get("AddressFields_CountryIsoCode")

    # Validate after fallback
    require(street, "street", error_log)
    require(postcode, "postcode", error_log)
    require(city, "city", error_log)
    require(country, "country_id", error_log)

    if error_log:
        error_message = f"Validation errors for customer {record['Id']}:\n" + "\n".join(error_log)
        logger.error(error_message)
        raise Exception(error_message)

    # ------------------- Payload -------------------
    return {
        "company_name": record["Name"],
        "legal_name": record["Name"],
        "status": 1,
        "admin_email_store": admin_email_store,
        "company_email": company_email,
        "telephone": telephone,
        "vat_tax_id": record["IntracommunityVATNumber"],
        "customer_group_id": MagentoAPIClient.CustomerGroup.get_by_id_subfamily_ebp(
            record["SubFamilyId"] or str(record["Id"]).split('-')[-1]
        )["id"],
        "street": street,
        "postcode": postcode,
        "city": city,
        "region": state,
        "country_id": country,
        "extension_attributes": {
            "amcompany_custom_attributes": (
                json.dumps(custom_attrs, cls=UUIDEncoder) if custom_attrs else None
            ),
        },
        "super_user_id": super_user_id,
        "customer_ids": customer_ids,
    }

# --- Customer-as-Contact Payload Generators ---
def generate_customer_as_contact_payload(record):
    """Generate contact payload for a customer record"""
    error_log = []
    custom_attributes = []

    # Add modalite_paiement from the customer record itself
    modalite_paiement = record.get("SettlementModeId")
    if not modalite_paiement:
        logger.warning(f"Modalite de paiement not found for customer {record['Id']}")
    else:
        _, label_to_value = MagentoAPIClient.CustomerAttributes.get_all_modalite_paiement()
        modalite_paiement_value = label_to_value.get(modalite_paiement)
        if modalite_paiement_value is None:
            logger.warning(f"Modalite de paiement '{modalite_paiement}' not found in Magento attributes")
        else:
            custom_attributes.append({
                "attribute_code": "modalite_paiement",
                "value": modalite_paiement_value
            })

    # Add franco_port from the customer record
    franco_port = record.get("xx_Seuil_frais_de_port_gratuit_web")
    if not franco_port:
        logger.warning(f"Franco port not found for customer {record['Id']}")
    else:
        custom_attributes.append({
            "attribute_code": "franco_port",
            "value": str(franco_port)
        })

    # Use Id as the contact ID
    custom_attributes.append({
        "attribute_code": "id_contact_ebp",
        "value": str(record["Id"])
    })

    # Parse "Name" field into prefix, firstname, lastname
    prefix, firstname, lastname = None, None, None
    if record.get("Name"):
        try:
            parts = record["Name"].split("|")
            if len(parts) >= 3:
                prefix, firstname, lastname = parts[0], parts[1], parts[2]
            else:
                logger.warning(f"Unexpected Name format for customer {record['Id']}: {record['Name']}")
        except Exception as e:
            logger.error(f"Failed to parse Name field for customer {record['Id']}: {e}")

    # Email handling (from invoicing contact)
    email = record.get("MainInvoicingContact_Email")
    if os.getenv("OBFUSCATE_EMAIL", "False").lower() == 'true':
        email = obfuscate_email(email) if email else None

    # Check all required fields (prefer parsed Name values)
    require(email, "email", error_log)
    require(firstname, "firstname", error_log)
    require(lastname, "lastname", error_log)
    require(prefix, "prefix", error_log)

    # If there are any errors, log them all and raise exception
    if error_log:
        error_message = (
            f"Validation errors for customer-as-contact {record['Name']}:\n"
            + "\n".join(error_log)
        )
        logger.error(error_message)
        raise Exception(error_message)

    return {
        "id": record["xx_id_customer_magento"],
        "email": email,
        "firstname": firstname,
        "lastname": lastname,
        "prefix": prefix,
        "gender": infer_gender(prefix),
        "custom_attributes": custom_attributes,
    }


def generate_customer_as_shipping_address_payload(record):
    """Generate shipping address payload for a customer record"""
    error_log = []
    
    # ------------------- Street & Address (Primary Source: Customer record) -------------------
    street_parts = [
        record.get("MainDeliveryAddress_Address1"),
        record.get("MainDeliveryAddress_Address2"),
        record.get("MainDeliveryAddress_Address3"),
        record.get("MainDeliveryAddress_Address4"), 
    ]
    street = remove_none(street_parts)
    postcode = record.get("MainDeliveryAddress_ZipCode") 
    city = record.get("MainDeliveryAddress_City")
    state = record.get("MainDeliveryAddress_State")
    country = record.get("MainDeliveryAddress_CountryIsoCode")

    require(street, "street", error_log)
    require(postcode, "postcode", error_log)
    require(city, "city", error_log)
    require(country, "country_id", error_log)
    
    # ------------------- Magento Customer -------------------
    magento_customer = None
    try:
        magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["xx_id_customer_magento"])
    except ValueError:
        pass
    require(magento_customer, "customer_id", error_log)

    # ------------------- Custom Attributes -------------------
    custom_attributes = []
    email_contact = record.get("MainDeliveryContact_Email")
    if os.getenv('OBFUSCATE_EMAIL', 'False').lower() == 'true':
        email_contact = obfuscate_email(email_contact) if email_contact else None
    if email_contact:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })
    
    if record.get("MainDeliveryContact_CellPhone"):
        custom_attributes.append({
            "attribute_code": "telephone_mobile",
            "value": record.get("MainDeliveryContact_CellPhone")
        })

    # -------------------- Check Required Fields -------------------
    require(record.get("MainDeliveryContact_FirstName"), "firstname", error_log)
    require(record.get("MainDeliveryContact_Name"), "lastname", error_log)
    require(record.get("MainDeliveryContact_Civility"), "prefix", error_log)
    require(record.get("MainDeliveryContact_Phone") or record.get("MainDeliveryContact_CellPhone"), "telephone", error_log)
    require(record.get("MainDeliveryContact_Email"), "email", error_log)

    if error_log:
        error_message = f"Validation errors for shipping address of customer {record['Name']}:\n" + "\n".join(error_log)
        logger.error(error_message)
        raise Exception(error_message)

    # ------------------- Payload -------------------
    payload = {
        "customer_id": magento_customer['id'],
        "firstname": record.get("MainDeliveryContact_FirstName"),
        "lastname": record.get("MainDeliveryContact_Name"),
        "prefix": record.get("MainDeliveryContact_Civility"),
        "telephone": (record.get("MainDeliveryContact_Phone") or record.get("MainDeliveryContact_CellPhone")),
        "street": street,
        "postcode": postcode,
        "city": city,
        "region": {"region": state},
        "country_id": country,
        "custom_attributes": custom_attributes,
        "company": record.get("Name"),
        "vat_id": record.get("IntracommunityVATNumber"),
        "default_shipping": True
    }
    return payload

def generate_customer_as_billing_address_payload(record):
    """Generate billing address payload for a customer record"""
    error_log = []
    
    # ------------------- Street & Address (Primary Source: Customer record) -------------------
    street_parts = [
        record.get("MainInvoicingAddress_Address1"),
        record.get("MainInvoicingAddress_Address2"),
        record.get("MainInvoicingAddress_Address3"),
        record.get("MainInvoicingAddress_Address4"), 
    ]
    street = remove_none(street_parts)
    postcode = record.get("MainInvoicingAddress_ZipCode") 
    city = record.get("MainInvoicingAddress_City")
    state = record.get("MainInvoicingAddress_State")
    country = record.get("MainInvoicingAddress_CountryIsoCode")

    require(street, "street", error_log)
    require(postcode, "postcode", error_log)
    require(city, "city", error_log)
    require(country, "country_id", error_log)
    
    # ------------------- Magento Customer -------------------
    magento_customer = None
    try:
        magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["xx_id_customer_magento"])
    except ValueError:
        pass
    require(magento_customer, "customer_id", error_log)

    # ------------------- Custom Attributes -------------------
    custom_attributes = []
    email_contact = record.get("MainInvoicingContact_Email")
    if os.getenv('OBFUSCATE_EMAIL', 'False').lower() == 'true':
        email_contact = obfuscate_email(email_contact) if email_contact else None
    if email_contact:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })
    
    if record.get("MainInvoicingContact_CellPhone"):
        custom_attributes.append({
            "attribute_code": "telephone_mobile",
            "value": record.get("MainInvoicingContact_CellPhone")
        })

    # -------------------- Check Required Fields -------------------
    require(record.get("MainInvoicingContact_FirstName"), "firstname", error_log)
    require(record.get("MainInvoicingContact_Name"), "lastname", error_log)
    require(record.get("MainInvoicingContact_Civility"), "prefix", error_log)
    require(record.get("MainInvoicingContact_Phone") or record.get("MainInvoicingContact_CellPhone"), "telephone", error_log)
    require(record.get("MainInvoicingContact_Email"), "email", error_log)

    if error_log:
        error_message = f"Validation errors for billing address of customer {record['Name']}:\n" + "\n".join(error_log)
        logger.error(error_message)
        raise Exception(error_message)

    # ------------------- Payload -------------------
    payload = {
        "customer_id": magento_customer['id'],
        "firstname": record.get("MainInvoicingContact_FirstName"),
        "lastname": record.get("MainInvoicingContact_Name"),
        "prefix": record.get("MainInvoicingContact_Civility"),
        "telephone": (record.get("MainInvoicingContact_Phone") or record.get("MainInvoicingContact_CellPhone")),
        "street": street,
        "postcode": postcode,
        "city": city,
        "region": {"region": state},
        "country_id": country,
        "custom_attributes": custom_attributes,
        "company": record.get("Name"),
        "vat_id": record.get("IntracommunityVATNumber"),
        "default_billing": True
    }
    return payload

def process_customer_as_contact(record):
    """Process a customer record as a contact with shipping and billing addresses"""
    try:
        # Process Customer-as-Contact
        result = MagentoAPIClient.Customer.sync(generate_customer_as_contact_payload(record))
        logger.info(f"✅ Customer-as-contact: {record['Name']} {result} successfully")

        # Process Addresses
        UseInvoicingContactAsDeliveryContact = record.get("UseInvoicingContactAsDeliveryContact", False)
        if UseInvoicingContactAsDeliveryContact:
            billing_address_payload = generate_customer_as_billing_address_payload(record)
            billing_address_payload['default_shipping'] = True
            try:
                result = MagentoAPIClient.Address.sync(billing_address_payload)
                logger.info(f"✅ Billing + shipping address for customer-as-contact: {record['Name']} {result} successfully")
            except Exception:
                logger.error(f"❌ Error processing customer-as-contact: {record['Name']} for billing + shipping address")
                raise
        else:
            try:     
                result = MagentoAPIClient.Address.sync(generate_customer_as_billing_address_payload(record))
                logger.info(f"✅ Billing address for customer-as-contact: {record['Name']} {result} successfully")
            except Exception:
                logger.error(f"❌ Error processing customer-as-contact: {record['Name']} for billing address")
                raise

            try:
                result = MagentoAPIClient.Address.sync(generate_customer_as_shipping_address_payload(record))
                logger.info(f"✅ Shipping address for customer-as-contact: {record['Name']} {result} successfully")
            except Exception:
                logger.error(f"❌ Error processing customer-as-contact: {record['Name']} for shipping address")
                raise
                
    except Exception as e:
        logger.error(f"❌ Error processing customer-as-contact: {record['Name']}")
        raise


# --- Worker Function ---
def process_customer(record):
    try:
        """Handles one customer's company sync."""      
        # EXISTING LOGIC: Process as company if xx_id_customer_magento is null
        if record["xx_company_magento"] == 0 or record["ActiveState"] != 0:
            try:
                if record.get("xx_id_customer_magento") is not None:
                    MagentoAPIClient.Customer.delete(record["xx_id_customer_magento"])
                    logger.info(f"✅ Deleted customer-as-contact for disabled customer Id: {record['Id']}, Name: {record['Name']}")
                else:
                    cleanup_company(record)
                return "success"
            except Exception as e:
                logger.error(f"❌ Error processing customer Id: {record['Id']}, Name: {record['Name']} for cleanup")
                raise
        # NEW LOGIC: Check if xx_id_customer_magento is not null
        if record.get("xx_id_customer_magento") is not None:
            logger.info(f"Processing customer {record['Name']} as contact (xx_id_customer_magento: {record['xx_id_customer_magento']})")
            process_customer_as_contact(record)
            return "success"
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
        logger.error(f"❌ Error processing customer Id: {record['Id']}, Name: {record['Name']}")
        raise