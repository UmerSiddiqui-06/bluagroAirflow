from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger
from core.utils.custom_attributes import get_custom_attribute_value

def generate_customer_entry(record):
    customer_group_name = MagentoAPIClient.Customer.get_by_id(record["customer_group_id"])['code']
    return {
        "Id": get_custom_attribute_value(
                record['custom_attributes'], 'id_customer_edp'
            ),
        "Name": record["legal_name"],
        "SubFamilyId": ERPDatabaseClient.CustomerSubFamily.get_by_name(customer_group_name)['Id'],
        "IntracommunityVATNumber": record["vat_id"],
        "SIREN": record["siren"]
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
