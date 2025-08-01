from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger
from core.utils.custom_attributes import extract_custom_attribute_value,extract_amcompany_custom_attribute_value

def generate_customer_entry(record):
    super_user_customer = MagentoAPIClient.Customer.get_by_id(record["super_user_id"])
    super_user_customer_default_billing = super_user_customer["DefaultBilling"]
    customer_group_name = MagentoAPIClient.Customer.get_by_id(record["customer_group_id"])['code']
    return {
        
        "Id": extract_amcompany_custom_attribute_value(record['extension_attributes'], 'id_customer_edp'),
        "Name": record["legal_name"],
        "SubFamilyId": ERPDatabaseClient.CustomerSubFamily.get_by_name(customer_group_name)['Id'],
        "IntracommunityVATNumber": record["vat_id"],
        "SIREN": record["siren"]

        # Special fields
        "SettlementModeId": extract_custom_attribute_value(
            super_user_customer['custom_attributes'], 'modalite_paiement'
        ),
        "xx_Seuil_frais_de_port_gratuit_web": extract_custom_attribute_value(
            super_user_customer['custom_attributes'], 'franco_port'
        )

        # Main Invoicing Address
        "MainInvoicingAddress_Address1": super_user_customer_default_billing["street"][0],
        "MainInvoicingAddress_Address2": super_user_customer_default_billing["street"][1],
        "MainInvoicingAddress_Address3": super_user_customer_default_billing["street"][2],
        "MainInvoicingAddress_Address4": super_user_customer_default_billing["street"][3],
        "MainInvoicingAddress_ZipCode": super_user_customer_default_billing["postcode"],
        "MainInvoicingAddress_City": super_user_customer_default_billing["city"],
        "MainInvoicingAddress_State": super_user_customer_default_billing["region"],
        "MainInvoicingAddress_CountryIsoCode": super_user_customer_default_billing["country_id"],

        # Main Invoicing Contact
        "MainInvoicingContact_Civility": super_user_customer_default_billing["prefix"],
        "MainInvoicingContact_Name": super_user_customer_default_billing["lastname"],
        "MainInvoicingContact_FirstName": super_user_customer_default_billing["firstname"],
        "MainInvoicingContact_Email": super_user_customer_default_billing["email"],
        "MainInvoicingContact_Phone": super_user_customer_default_billing["telephone"],
        "MainInvoicingContact_CellPhone": super_user_customer_default_billing["telephone"],
        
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
                logger.info(f"Processing company: {company['Name']}")
                SMB.sync_customer(generate_customer_entry(company))
                success_count += 1
                logger.info(f"Company {company['Name']} synced to SMB successfully")
            except Exception as e:
                failure_count += 1
                logger.error(f"Error processing company {company['Name']}: {e}")

    except Exception as e:
        logger.error(f"Error in sync_company_to_erp: {e}", exc_info=True)
        raise
    finally:
        logger.info(f"Company Sync Summary: Success = {success_count}, Failures = {failure_count}")
