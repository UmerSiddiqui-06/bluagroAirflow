from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from core.smb_client import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger
from core.core_utils.field_extractors import extract_custom_attribute_value,extract_amcompany_custom_attribute_value,extract_default_billing_address

def generate_customer_entry(record):
    super_user_customer = MagentoAPIClient.Customer.get_by_id(record["super_user_id"])
    super_user_customer_default_billing = extract_default_billing_address(super_user_customer['addresses'])
    customer_group_name = MagentoAPIClient.Customer.get_by_id(record["customer_group_id"])['code']
    address_lines = record["street"][0].split("\n") if record.get("street") else []
    address_lines += [""] * (4 - len(address_lines))  # Ensure we have at least 4 elements
    return {
        
        "Id": extract_amcompany_custom_attribute_value(record['extension_attributes'], '_1754292691875_875'),
        "Name": record["legal_name"],
        "SubFamilyId": ERPDatabaseClient.CustomerSubFamily.get_by_name(customer_group_name)['Id'],
        "IntracommunityVATNumber": record["vat_tax_id"],
        "SIREN": extract_amcompany_custom_attribute_value(record['extension_attributes'], '_1747233074347_347'),

        # Special fields
        "SettlementModeId": extract_custom_attribute_value(
            super_user_customer['custom_attributes'], 'modalite_paiement'
        ),
        "xx_Seuil_frais_de_port_gratuit_web": extract_custom_attribute_value(
            super_user_customer['custom_attributes'], 'franco_port'
        ),

        # Main Invoicing Address
        "MainInvoicingAddress_Address1": address_lines[0],
        "MainInvoicingAddress_Address2": address_lines[1],
        "MainInvoicingAddress_Address3": address_lines[2],
        "MainInvoicingAddress_Address4": address_lines[3],
        "MainInvoicingAddress_ZipCode": record["postcode"],
        "MainInvoicingAddress_City": record["city"],
        "MainInvoicingAddress_State": record["region"],       #TODO: test wheather this works or not
        "MainInvoicingAddress_CountryIsoCode": record["country_id"],

        # Main Invoicing Contact
        "MainInvoicingContact_Civility": super_user_customer_default_billing["prefix"],
        "MainInvoicingContact_Name": super_user_customer_default_billing["lastname"],
        "MainInvoicingContact_FirstName": super_user_customer_default_billing["firstname"],
        "MainInvoicingContact_Email": record["company_email"],
        "MainInvoicingContact_Phone": record["telephone"],
        "MainInvoicingContact_CellPhone": record["telephone"],
        
    }

def sync_company_to_erp(**kwargs):
    success_count = 0
    failure_count = 0

    try:
        logger.info("Starting sync for companies to SMB")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_company_to_erp")

        logger.info(f"Fetching companies modified since: {last_run_date}")
        companies = MagentoAPIClient.Company.get_all(last_run_date)

        if not companies:
            logger.warning("No companies found")
            return

        logger.info(f"Found {len(companies)} companies to process")
        for company in companies:
            try:
                logger.info(f"Processing company: {company['Id']}")
                SMBClient.sync_customer(generate_customer_entry(company))
                success_count += 1
                logger.info(f"Company {company['Id']} synced to SMB successfully")
            except Exception as e:
                failure_count += 1
                logger.error(f"Error processing company {company['If']}: {e}")

    except Exception as e:
        logger.error(f"Error in sync_company_to_erp: {e}", exc_info=True)
        raise
    finally:
        logger.info(f"Company Sync Summary: Success = {success_count}, Failures = {failure_count}")
