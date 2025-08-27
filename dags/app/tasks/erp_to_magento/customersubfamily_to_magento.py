from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from airflow.operators.python import get_current_context
from app.utils.logger import logger

MAX_WORKERS = 5  # adjust depending on Magento API limits

def generate_customer_group_payload(record):
    return {
        "code": f"{record['Id']}-{record['Caption']}",
        "tax_class_id": 3  # Typically 3 for customer groups
    }


def process_customer_subfamily(record):
    """Process a single CustomerSubFamily → Magento Customer Group."""
    try:
        payload = generate_customer_group_payload(record)
        MagentoAPIClient.CustomerGroup.sync(payload)
        logger.info(f"✅ Subfamily ({record['Id']}) processed successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to process subfamily {record['Id']}: {str(e)}", exc_info=True)
        return False

def sync_customersubfamily_to_magento(**kwargs):
    try:
        logger.info("#################################################################################################")
        logger.info("------------------------Starting customer subfamilies sync to Magento----------------------------")
        logger.info("#################################################################################################")
        # Get the last successful DAG run time
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)    
        logger.info(f"Last successful run date: {last_run_date}")

        # Fetch subfamilies
        subfamilies_ids = ERPDatabaseClient.Customer.get_all_distinct_subfamily_ids()
        subfamilies = ERPDatabaseClient.CustomerSubFamily.get_by_ids(subfamilies_ids, since_datetime=last_run_date)
        if not subfamilies:
            logger.warning("No customer subfamilies found")
            logger.info("✅ Customer Subfamily Sync Summary: Success = 0, Failures = 0")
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
        logger.error(f"❌ Error in sync_customersubfamily_to_magento: {str(e)}", exc_info=True)
        raise
    finally:
        logger.info("#################################################################################################")
        logger.info("---------------------------Finished customer subfamilies sync to Magento------------------------------")
        logger.info("#################################################################################################")
