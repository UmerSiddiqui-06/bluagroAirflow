from concurrent.futures import ThreadPoolExecutor, as_completed
from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

MAX_WORKERS = 5  # adjust depending on Magento API limits

def generate_customer_group_payload(record):
    return {
        "code": f"{record['Id']}-{record['Caption']}",
        "tax_class_id": 3  # Typically 3 for customer groups
    }

def send_customer_group_payload(payload):
    status = MagentoAPIClient.check_payload_status("customer_group", payload)
    if status == -1:
        MagentoAPIClient.CustomerGroup.create(payload)
    elif status == 1:
        MagentoAPIClient.CustomerGroup.update(payload)

def process_customer_subfamily(record):
    """Process a single CustomerSubFamily → Magento Customer Group."""
    try:
        logger.info(f"Processing subfamily ({record['Id']})")
        payload = generate_customer_group_payload(record)
        send_customer_group_payload(payload)
        logger.info(f"✅ Subfamily ({record['Id']}) processed successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to process subfamily {record['Id']}: {str(e)}", exc_info=True)
        return False

def sync_customersubfamily_to_magento(**kwargs):
    try:
        logger.info("DB connected successfully for customer subfamilies sync")

        # Get the last successful DAG run time
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date}")

        # Fetch subfamilies
        subfamilies = ERPDatabaseClient.CustomerSubFamily.get_all(last_run_date)
        if not subfamilies:
            logger.warning("No customer subfamilies found")
            return

        logger.info(f"Found {len(subfamilies)} customer subfamilies to process")

        success_count = 0
        failure_count = 0

        # Run in parallel
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_record = {executor.submit(process_customer_subfamily, rec): rec for rec in subfamilies}
            for future in as_completed(future_to_record):
                if future.result():
                    success_count += 1
                else:
                    failure_count += 1

        logger.info(f"✅ sync_customersubfamily_to_magento completed: {success_count} success, {failure_count} failed")

    except Exception as e:
        logger.error(f"Error in sync_customersubfamily_to_magento: {str(e)}", exc_info=True)
        raise
    finally:
        logger.info("DB disconnected for customer subfamilies sync")
