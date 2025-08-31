from app.core.magento_api_client import MagentoAPIClient
from app.core.smb_client import SMBClient
from app.utils.dag_run_time import get_last_dag_run_successful_date

from app.utils.logger import logger


def generate_customer_subfamily_entry(record):
    parts = record["code"].split("-", 1)
    if len(parts) == 2:
        id_part, caption_part = parts
    else:
        id_part, caption_part = None, parts[0]
    return {
        "Id": id_part,
        "Caption": caption_part,
    }



def sync_customer_group_to_erp(**kwargs):
    success_count = 0
    failure_count = 0

    try:
        logger.info("#################################################################################################")
        logger.info("------------------------Starting sync for customer groups to SMB--------------------------------")
        logger.info("#################################################################################################")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_group_to_erp")

        logger.info("Fetching customer groups ...")
        customer_groups = MagentoAPIClient.CustomerGroup.get_all(last_run_date)

        if not customer_groups:
            logger.info("No customer groups found")
            logger.info("✅ Customer Group Sync Summary: Success = 0, Failures = 0")
            return

        logger.info(f"Found {len(customer_groups)} customer groups to process")
        for group in customer_groups:
            try:
                logger.info(f"=================================================================================================")
                logger.info(f"🚀 Processing customer group {group['code']}")
                customer_subfamily_entry = generate_customer_subfamily_entry(group)
                SMBClient.CustomerSubFamily.sync(customer_subfamily_entry)
                logger.info(f"✅ Customer group {group['code']} synced to SMB successfully")
                success_count += 1
                logger.info(f"=================================================================================================")
            except Exception as e:
                logger.error(f"❌ Error processing customer group {group['code']}: {e}")
                failure_count += 1
                raise e

    except Exception as e:
        logger.error(f"❌ Error in sync_customer_group_to_erp: {e}", exc_info=True)
        raise e
    
    logger.info(f"✅ Customer Group Sync Summary: Success = {success_count}, Failures = {failure_count}")
    logger.info("#################################################################################################")
    logger.info("------------------------Finished sync for customer groups to SMB--------------------------------")
    logger.info("#################################################################################################")
