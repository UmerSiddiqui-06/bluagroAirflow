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
def require(value, message):
    if not value:
        raise ValueError(message)
    return value
def generate_customer_payload(record):
    custom_attributes = []

    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        raise ValueError(f"Customer {record['AssociatedCustomerId']} not found in ERP database")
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

    thirdlanguage_map = {
        "IT": "Italien",
        "FR": "Français",
    }
    created_in = thirdlanguage_map.get(erp_customer["ThirdLanguage"], None)
    if created_in is None:
        raise ValueError(f"Unable to map third language {erp_customer['ThirdLanguage']} to created_in")

    email = record["ContactFields_Email"]
    if conf.get('email', 'OBFUSCATE_EMAIL', fallback='False').lower() == 'true':
        email = obfuscate_email(record["ContactFields_Email"]) if email else None
    return {
        "email": require(email, f"ContactFields_Email is not present in contact {record['Id']}"),
        "firstname": require(record["ContactFields_FirstName"], f"ContactFields_FirstName is not present in contact {record['Id']}"),
        "lastname": require(record["ContactFields_Name"], f"ContactFields_Name is not present in contact {record['Id']}"),
        "prefix": require(record["ContactFields_Civility"], f"ContactFields_Civility is not present in contact {record['Id']}"),
        "gender": infer_gender(record.get("ContactFields_Civility")),
        "custom_attributes": custom_attributes,
        "created_in": created_in
    }

def generate_shipping_address_payload(record):
    street = remove_none([
        record.get("AddressFields_Address1"),
        record.get("AddressFields_Address2"),
        record.get("AddressFields_Address3"),
        record.get("AddressFields_Address4"),
    ])
    
    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        raise ValueError(f"Customer with ID {record['AssociatedCustomerId']} not found while processing shipping address for contact {record['Id']}")
    custom_attributes = []
    email_contact = record.get("ContactFields_Email")
    if conf.get('email', 'OBFUSCATE_EMAIL', fallback='False').lower() == 'true':
        email_contact = obfuscate_email(email_contact) if email_contact else None
    if email_contact is not None:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })
    else:
        logger.warning(f"Email contact not found for contact {record['Id']}")
    
    if record.get("ContactFields_CellPhone"):
        custom_attributes.append({
            "attribute_code": "telephone_mobile",
            "value": record.get("ContactFields_CellPhone")
        })

    payload = {
        "customer_id": MagentoAPIClient.Customer.get_by_id_contact_ebp(record["Id"])['id'],
        "firstname": require(record["ContactFields_FirstName"], f"ContactFields_FirstName is not present in contact {record['Id']}"),
        "lastname": require(record["ContactFields_Name"], f"ContactFields_Name is not present in contact {record['Id']}"),
        "prefix":  require(record["ContactFields_Civility"], f"ContactFields_Civility is not present in contact {record['Id']}"),
        "telephone": require(record.get("ContactFields_Phone") or record.get("ContactFields_CellPhone"), f"ContactFields_Phone or ContactFields_CellPhone is not present in contact {record['Id']}"),
        "street": require(street, f"AddressFields_Address* is not present in contact {record['Id']}"),
        "postcode": require(record.get("AddressFields_ZipCode"), f"AddressFields_ZipCode is not present in contact {record['Id']}"),
        "city": require(record.get("AddressFields_City"), f"AddressFields_City is not present in contact {record['Id']}"),
        "region": {
            "region": record.get("AddressFields_State")
        },
        "country_id": require(record.get("AddressFields_CountryIsoCode"), f"AddressFields_CountryIsoCode is not present in contact {record['Id']}"),
        "custom_attributes": custom_attributes,
        "company": erp_customer.get("Name"),
        "vat_id": erp_customer.get("IntracommunityVATNumber"),
        "default_shipping": True
    }
    return payload

def generate_billing_address_payload(record):
    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    if not erp_customer:
        raise ValueError(f"Customer with ID {record['AssociatedCustomerId']} not found while processing billing address for contact {record['Id']}")

    street = remove_none([
        erp_customer.get("MainInvoicingAddress_Address1"),
        erp_customer.get("MainInvoicingAddress_Address2"),
        erp_customer.get("MainInvoicingAddress_Address3"),
        erp_customer.get("MainInvoicingAddress_Address4"),
    ])

    magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["Id"]) or {}
    customer_id = magento_customer.get('id')

    custom_attributes = []
    email_contact = erp_customer.get("MainInvoicingContact_Email")
    if conf.get('email', 'OBFUSCATE_EMAIL', fallback='False').lower() == 'true':
        email_contact = obfuscate_email(email_contact) if email_contact else None
    if email_contact is not None:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })
    else:
        logger.warning(f"Email contact not found for contact {record['Id']}")
    
    if erp_customer.get("MainInvoicingContact_CellPhone"):
        custom_attributes.append({
            "attribute_code": "telephone_mobile",
            "value": erp_customer.get("MainInvoicingContact_CellPhone")
        })

    payload = {
        "customer_id": customer_id,
        "firstname": require(erp_customer.get("MainInvoicingContact_FirstName"), f"MainInvoicingContact_FirstName is not present in contact {record['Id']}"),
        "lastname": require(erp_customer.get("MainInvoicingContact_Name"), f"MainInvoicingContact_Name is not present in contact {record['Id']}"),
        "prefix": require(erp_customer.get("MainInvoicingContact_Civility"), f"MainInvoicingContact_Civility is not present in contact {record['Id']}"),
        "telephone": require(erp_customer.get("MainInvoicingContact_Phone") or erp_customer.get("MainInvoicingContact_CellPhone"), f"MainInvoicingContact_Phone or MainInvoicingContact_CellPhone is not present in contact {record['Id']}"),
        "street": require(street, f"MainInvoicingAddress_Address* is not present in contact {record['Id']}"),
        "postcode": require(erp_customer.get("MainInvoicingAddress_ZipCode"), f"MainInvoicingAddress_ZipCode is not present in contact {record['Id']}"),
        "city": require(erp_customer.get("MainInvoicingAddress_City"), f"MainInvoicingAddress_City is not present in contact {record['Id']}"),
        "region": {
            "region": erp_customer.get("MainInvoicingAddress_State")
        },
        "country_id": require(erp_customer.get("MainInvoicingAddress_CountryIsoCode"), f"MainInvoicingAddress_CountryIsoCode is not present in contact {record['Id']}"),
        "custom_attributes": custom_attributes,
        "company": erp_customer.get("Name"),
        "vat_id": erp_customer.get("IntracommunityVATNumber"),
        "default_billing": True
    }
    return payload


    
def process_contact(record):
    # Process Customer
    if record["xx_customer_magento"] == 0:
        logger.info(f"Skipping contact {record['Id']} as its syncing is disabled")
        return 
        
    result = MagentoAPIClient.Customer.sync(generate_customer_payload(record))
    logger.info(f"✅ contact {record['Id']} {result} successfully")

    # Process Addresses for Contact
    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"])
    UseInvoicingContactAsDeliveryContact = erp_customer.get("UseInvoicingContactAsDeliveryContact", False)
    if UseInvoicingContactAsDeliveryContact:
        billing_address_payload = generate_billing_address_payload(record)
        billing_address_payload['default_shipping'] = True
        try:
            result = MagentoAPIClient.Address.sync(billing_address_payload)
            logger.info(f"✅ Billing + shipping address for contact {record['Id']} {result} successfully")
        except Exception as e:
            raise e
    else:
        try:     
            result = MagentoAPIClient.Address.sync(generate_billing_address_payload(record))
            logger.info(f"✅ Billing address for contact {record['Id']} {result} successfully")
        except Exception as e:
            raise e

        try:
            result = MagentoAPIClient.Address.sync(generate_shipping_address_payload(record))
            logger.info(f"✅ Shipping address for contact {record['Id']} {result} successfully")
        except Exception as e:
            raise e
    
    # Process Third Reference for Contact
    logger.info(f"·································································································")
    third_refs = ERPDatabaseClient.ThirdReference.get_by_third_id(record["Id"])
    logger.info(f"Found {len(third_refs)} third references for contact {record['Id']}")
    for third_ref in third_refs:
        try:
            process_third_reference(third_ref)
        except Exception as e:
            raise e
    logger.info(f"·································································································")

