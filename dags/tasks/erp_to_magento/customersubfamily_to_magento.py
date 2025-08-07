from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

def generate_customer_group_payload(record):
    return {
        "code": str(record['Id'])+'-'+record["Caption"],
        "tax_class_id": 3  # Typically 3 for customer groups (verify for your Magento)
    }

def send_customer_group_payload(payload):
    status = MagentoAPIClient.check_payload_status("customer_group", payload)
    if status == -1:
        logger.info("Creating customer group...")
        MagentoAPIClient.CustomerGroup.create(payload)
        logger.info("Customer group created successfully")
    elif status == 1:
        logger.info("Updating customer group...")
        MagentoAPIClient.CustomerGroup.update(payload)
        logger.info("Customer group updated successfully")

def sync_customersubfamily_to_magento(**kwargs):
    try:
        logger.info("DB connected successfully for customer subfamilies sync")
        
        # Get the last successful DAG run time
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        if last_run_date is None:
            logger.info("No previous successful run found, syncing all customer subfamilies")
        else:
            logger.info(f"Last successful run date: {last_run_date} in sync_customersubfamily_to_magento")

        # Fetch subfamilies
        logger.info("Fetching customer subfamilies...")
        subfamilies = ERPDatabaseClient.CustomerSubFamily.get_all(last_run_date)

        success_count = 0
        failure_count = 0

        if not subfamilies:
            logger.warning("No customer subfamilies found")
            return
            
        logger.info(f"Found {len(subfamilies)} customer subfamilies to process")
        for record in subfamilies:
            try:
                logger.info(f"Processing subfamily ({record['Id']})")
                send_customer_group_payload(generate_customer_group_payload(record))
                logger.info(f"Subfamily ({record['Id']}) processed successfully")
                success_count += 1
            except Exception as e:
                failure_count += 1
                logger.error(f"Failed to process subfamily {record['Id']}: {str(e)}", exc_info=True)
                continue

        logger.info(f"✅ sync_customersubfamily_to_magento completed: {success_count} success, {failure_count} failed")

    except Exception as e:
        logger.error(f"Error in sync_customersubfamily_to_magento: {str(e)}", exc_info=True)
        raise
    finally:
        logger.info("DB disconnected for customer subfamilies sync")
