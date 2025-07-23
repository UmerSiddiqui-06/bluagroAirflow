from core.magento_api_client import MagentoAPIClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger

def generate_customer_entry(record):
    return {
        "MainDeliveryContact_Email": #will be set later,
        "Name": #will be set later,
        "MainInvoicingAddress_Address1": #will be set later,
        "MainInvoicingAddress_Address2": #will be set later,
        "MainInvoicingAddress_Address3": #will be set later,
        "MainInvoicingAddress_Address4": #will be set later,
        "MainInvoicingAddress_ZipCode": #will be set later,
        "MainInvoicingAddress_City": #will be set later,
        "MainInvoicingAddress_CountryIsoCode": #will be set later,
        "MainInvoicingContact_Phone": #will be set later,
        "MainInvoicingContact_CellPhone": #will be set later,
        "MainInvoicingContact_Email": #will be set later,
        "SubFamilyId": #will be set later,
        "IntracommunityVATNumber": #will be set later,
        "SIREN": #will be set later
    }

def sync_company_to_erp(**kwargs):
    try:
        logger.info("Starting sync for companies to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_company_to_erp")
        if last_run_date:
            logger.info(f"Fetching companies modified since last successful run: {last_run_date}")
            companies = MagentoAPIClient.get_modified_companies_since(last_run_date)
        else:
            logger.info("No previous successful run found. Fetching all companies.")
            companies = MagentoAPIClient.get_all_companies()

        if not companies:
            logger.warning("No companies found")
            return

        logger.info(f"Found {len(companies)} companies to process")
        for company in companies:
            try:
                logger.info(f"Processing company: {company.Name}")
                SMB.sync_company(generate_customer_entry(company))
                logger.info(f"Company {company.Name} synced to SMB successfully")
            except Exception as e:
                logger.error(f"Error processing company {company.Name}: {e}")
    except Exception as e:
        logger.error(f"Error in sync_company_to_erp: {e}", exc_info=True)
        raise
    finally:
        store_successful_run_time(execution_date=datetime.utcnow(), **kwargs)
        logger.info("Completed sync for companies to SMB")