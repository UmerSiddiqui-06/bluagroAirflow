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
# -------------------------------
# Helper function for inline checks
# -------------------------------
def require(value, field_name, error_log):
    """Check if value exists and log error if not"""
    if not value:
        error_log.append(f"Missing required field: {field_name}")
    return value

def generate_customer_payload(record):
    error_log = []
    custom_attributes = []

    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        error_log.append(f"Customer {record['AssociatedCustomerId']} not found in ERP database")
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
    if os.getenv("OBFUSCATE_EMAIL", "False").lower() == 'true':
        email = obfuscate_email(record["ContactFields_Email"]) if email else None
    
    # Check all required fields
    require(email, "email", error_log)
    require(record["ContactFields_FirstName"], "firstname", error_log)
    require(record["ContactFields_Name"], "lastname", error_log)
    require(record["ContactFields_Civility"], "prefix", error_log)

    # If there are any errors, log them all and raisexception
    if error_log:
        error_message = f"Validation errors for contact {record['Id']}:\n" + "\n".join(error_log)
        logger.error(error_message)
        raise 

    return {
        "email": email,
        "firstname": record["ContactFields_FirstName"],
        "lastname": record["ContactFields_Name"],
        "prefix": record["ContactFields_Civility"],
        "gender": infer_gender(record.get("ContactFields_Civility")),
        "custom_attributes": custom_attributes,
    }

def generate_shipping_address_payload(record):
    error_log = []
    
    street = remove_none([
        record.get("AddressFields_Address1"),
        record.get("AddressFields_Address2"),
        record.get("AddressFields_Address3"),
        record.get("AddressFields_Address4"),
    ])
    
    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        error_log.append(f"Customer with ID {record['AssociatedCustomerId']} not found")
    
    custom_attributes = []
    email_contact = record.get("ContactFields_Email")
    if os.getenv("OBFUSCATE_EMAIL", "False").lower() == 'true':
        email_contact = obfuscate_email(email_contact) if email_contact else None
    if email_contact:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })

    
    if record.get("ContactFields_CellPhone"):
        custom_attributes.append({
            "attribute_code": "telephone_mobile",
            "value": record.get("ContactFields_CellPhone")
        })

    # Get customer ID from Magento
    magento_customer = None
    try:
        magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["Id"])
        require(magento_customer, "customer_id", error_log)
    except ValueError:
        error_log.append(f"Failed to fetch Magento customer for contact {record['Id']}")

    # Check all required fields including email
    require(record["ContactFields_FirstName"], "firstname", error_log)
    require(record["ContactFields_Name"], "lastname", error_log)
    require(record["ContactFields_Civility"], "prefix", error_log)
    require(record.get("ContactFields_Phone") or record.get("ContactFields_CellPhone"), "telephone", error_log)
    require(street, "street", error_log)
    require(record.get("AddressFields_ZipCode"), "postcode", error_log)
    require(record.get("AddressFields_City"), "city", error_log)
    require(record.get("AddressFields_CountryIsoCode"), "country_id", error_log)
    require(record.get("ContactFields_Email"), "email", error_log)  # Added email validation

    # If there are any errors, log them all and raisexception
    if error_log:
        error_message = f"Validation errors for shipping address of contact {record['Id']}:\n" + "\n".join(error_log)
        logger.error(error_message)
        raise 
    payload = {
        "customer_id": magento_customer['id'],
        "firstname": record["ContactFields_FirstName"],
        "lastname": record["ContactFields_Name"],
        "prefix": record["ContactFields_Civility"],
        "telephone": record.get("ContactFields_Phone") or record.get("ContactFields_CellPhone"),
        "street": street,
        "postcode": record.get("AddressFields_ZipCode"),
        "city": record.get("AddressFields_City"),
        "region": {
            "region": record.get("AddressFields_State")
        },
        "country_id": record.get("AddressFields_CountryIsoCode"),
        "custom_attributes": custom_attributes,
        "company": erp_customer.get("Name") if erp_customer else None,
        "vat_id": erp_customer.get("IntracommunityVATNumber") if erp_customer else None,
        "default_shipping": True
    }
    return payload

def generate_billing_address_payload(record):
    error_log = []
    
    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        error_log.append(f"Customer with ID {record['AssociatedCustomerId']} not found")

    street = remove_none([
        erp_customer.get("MainInvoicingAddress_Address1") if erp_customer else None,
        erp_customer.get("MainInvoicingAddress_Address2") if erp_customer else None,
        erp_customer.get("MainInvoicingAddress_Address3") if erp_customer else None,
        erp_customer.get("MainInvoicingAddress_Address4") if erp_customer else None,
    ])

    # Get customer ID from Magento
    magento_customer = None
    try:
        magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["Id"])
        require(magento_customer, "customer_id", error_log)
    except ValueError:
        error_log.append(f"Failed to fetch Magento customer for contact {record['Id']}")

    custom_attributes = []
    email_contact = erp_customer.get("MainInvoicingContact_Email") if erp_customer else None
    if os.getenv('OBFUSCATE_EMAIL', 'False').lower() == 'true':
        email_contact = obfuscate_email(email_contact) if email_contact else None
    if email_contact:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })
    
    if erp_customer and erp_customer.get("MainInvoicingContact_CellPhone"):
        custom_attributes.append({
            "attribute_code": "telephone_mobile",
            "value": erp_customer.get("MainInvoicingContact_CellPhone")
        })

    # Check all required fields including email (only if erp_customer exists)
    if erp_customer:
        require(erp_customer.get("MainInvoicingContact_FirstName"), "firstname", error_log)
        require(erp_customer.get("MainInvoicingContact_Name"), "lastname", error_log)
        require(erp_customer.get("MainInvoicingContact_Civility"), "prefix", error_log)
        require(erp_customer.get("MainInvoicingContact_Phone") or erp_customer.get("MainInvoicingContact_CellPhone"), "telephone", error_log)
        require(street, "street", error_log)
        require(erp_customer.get("MainInvoicingAddress_ZipCode"), "postcode", error_log)
        require(erp_customer.get("MainInvoicingAddress_City"), "city", error_log)
        require(erp_customer.get("MainInvoicingAddress_CountryIsoCode"), "country_id", error_log)
        require(erp_customer.get("MainInvoicingContact_Email"), "email", error_log)  # Added email validation
    else:
        # Add placeholder errors since erp_customer is missing
        error_log.append("ERP customer data not available for validation")

    # If there are any errors, log them all and raisexception
    if error_log:
        error_message = f"Validation errors for billing address of contact {record['Id']}:\n" + "\n".join(error_log)
        logger.error(error_message)
        raise 

    payload = {
        "customer_id": magento_customer['id'] if magento_customer else None,
        "firstname": erp_customer.get("MainInvoicingContact_FirstName") if erp_customer else None,
        "lastname": erp_customer.get("MainInvoicingContact_Name") if erp_customer else None,
        "prefix": erp_customer.get("MainInvoicingContact_Civility") if erp_customer else None,
        "telephone": (erp_customer.get("MainInvoicingContact_Phone") or erp_customer.get("MainInvoicingContact_CellPhone")) if erp_customer else None,
        "street": street,
        "postcode": erp_customer.get("MainInvoicingAddress_ZipCode") if erp_customer else None,
        "city": erp_customer.get("MainInvoicingAddress_City") if erp_customer else None,
        "region": {
            "region": erp_customer.get("MainInvoicingAddress_State") if erp_customer else None
        },
        "country_id": erp_customer.get("MainInvoicingAddress_CountryIsoCode") if erp_customer else None,
        "custom_attributes": custom_attributes,
        "company": erp_customer.get("Name") if erp_customer else None,
        "vat_id": erp_customer.get("IntracommunityVATNumber") if erp_customer else None,
        "default_billing": True
    }
    return payload


    
def process_contact(record):
    try:
        # Process Customer
        if record["xx_customer_magento"] == 0:
            logger.info(f"Skipping contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']} as its syncing is disabled")
            return 
            
        result = MagentoAPIClient.Customer.sync(generate_customer_payload(record))
        logger.info(f"✅ contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']} {result} successfully")

        # Process Addresses for Contact
        erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
        UseInvoicingContactAsDeliveryContact = erp_customer.get("UseInvoicingContactAsDeliveryContact", False)
        if UseInvoicingContactAsDeliveryContact:
            billing_address_payload = generate_billing_address_payload(record)
            billing_address_payload['default_shipping'] = True
            try:
                result = MagentoAPIClient.Address.sync(billing_address_payload)
                logger.info(f"✅ Billing + shipping address for contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']} {result} successfully")
            except Exception as e:
                logger.error(f"❌ Error processing contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']} for billing + shipping address: {str(e)}")
                raise
        else:
            try:     
                result = MagentoAPIClient.Address.sync(generate_billing_address_payload(record))
                logger.info(f"✅ Billing address for contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']} {result} successfully")
            except Exception as e:
                logger.error(f"❌ Error processing contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']} for billing address: {str(e)}")
                raise

            try:
                result = MagentoAPIClient.Address.sync(generate_shipping_address_payload(record))
                logger.info(f"✅ Shipping address for contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']} {result} successfully")
            except Exception as e:
                logger.error(f"❌ Error processing contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']} for shipping address: {str(e)}")
                raise
        
        # Process Third Reference for Contact
        logger.info(f"·································································································")
        third_refs = ERPDatabaseClient.ThirdReference.get_by_third_id(record["Id"])
        logger.info(f"Found {len(third_refs)} third references for contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']}")
        for third_ref in third_refs:
            try:
                process_third_reference(third_ref)
            except Exception as e:
                raise
        logger.info(f"·································································································")
    except Exception as e:
        logger.error(f"❌ Error processing contact Id: {record['Id']}, ContactFields_Name: {record['ContactFields_Name']}: {str(e)}", exc_info=True)
        raise

