from core.magento_api_client import MagentoAPIClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger


def generate_customer_subfamily_entry(record):
    return {
        "Caption": record.get("code"),
    }

def sync_customer_group_to_erp(**kwargs):
    try:
        logger.info("Starting sync for customer groups to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_group_to_erp")
        if last_run_date:
            logger.info(f"Fetching customer groups modified since last successful run: {last_run_date}")
            customer_groups = MagentoAPIClient.get_modified_customer_groups_since(last_run_date)
            if not customer_groups:
                logger.info("No customer groups modified since last successful run. Fetching all customer groups.")
                customer_groups = MagentoAPIClient.get_all_customer_groups()
        else:
            logger.info("No previous successful run found. Fetching all customer groups.")
            customer_groups = MagentoAPIClient.get_all_customer_groups()

        if not customer_groups:
            logger.warning("No customer groups found")
            return

        logger.info(f"Found {len(customer_groups)} customer groups to process")
        for group in customer_groups:
            try:
                logger.info(f"Processing customer group: {group.Caption}")
                SMB.sync_customer_group(generate_customer_subfamily_entry(group))
                logger.info(f"Customer group {group.Caption} synced to SMB successfully")
            except Exception as e:
                logger.error(f"Error processing customer group {group.Caption}: {e}")
    except Exception as e:
        logger.error(f"Error in sync_customer_group_to_erp: {e}", exc_info=True)
        raise
    finally:
        logger.info("Completed sync for customer groups to SMB")


