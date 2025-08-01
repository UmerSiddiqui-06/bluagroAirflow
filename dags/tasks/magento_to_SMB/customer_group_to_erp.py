from core.magento_api_client import MagentoAPIClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger


def generate_customer_subfamily_entry(record):
    return {
        "Caption": record["code"], #TODO: Ask customer if this is correct
    }


def sync_customer_group_to_erp(**kwargs):
    success_count = 0
    failure_count = 0

    try:
        logger.info("Starting sync for customer groups to SMB")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_group_to_erp")

        logger.info("Fetching customer groups modified since last successful run")
        customer_groups = MagentoAPIClient.CustomerGroup.get_all(last_run_date)

        if not customer_groups:
            logger.warning("No customer groups found")
            logger.info("Customer Group Sync Summary: Success = 0, Failures = 0")
            return

        logger.info(f"Found {len(customer_groups)} customer groups to process")
        for group in customer_groups:
            try:
                logger.info(f"Processing customer group: {group['code']}")
                SMB.sync_customer_group(generate_customer_subfamily_entry(group))
                logger.info(f"Customer group {group['code']} synced to SMB successfully")
                success_count += 1
            except Exception as e:
                logger.error(f"Error processing customer group {group['code']}: {e}")
                failure_count += 1

    except Exception as e:
        logger.error(f"Error in sync_customer_group_to_erp: {e}", exc_info=True)
        raise
    finally:
        logger.info(f"Customer Group Sync Summary: Success = {success_count}, Failures = {failure_count}")
