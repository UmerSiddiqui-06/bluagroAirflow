from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger

def generate_third_reference_payload(record):
    id_client = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["ThirdId"])
    if not id_client:
        logger.warning(f"No Magento customer found for ThirdId {record['ThirdId']}")
        raise ValueError(f"No Magento customer found for ThirdId {record['ThirdId']}")
    return {
        "id_client": id_client["id"],
        "sku_produit": record["ItemId"],
        "value": record["Reference"],
    }


def process_third_reference(record):
    """Generate payload and send it, handling exceptions."""
    try:
        if record['ReferenceThirdType']!=1:
            logger.info(f"Skipping third reference {record['Id']} as its syncing is disabled")
            return True
        payload = generate_third_reference_payload(record)
        MagentoAPIClient.CustomReference.sync(payload)
        logger.info(f"✅ Third reference ({record['Id']}) processed successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to process third reference {record['Id']}: {str(e)}", exc_info=True)
        return False


def sync_third_reference_to_magento(**kwargs):
    try:
        logger.info("#################################################################################################")
        logger.info("------------------------Starting third reference sync to Magento----------------------------")
        logger.info("#################################################################################################")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_third_reference_to_magento")
        third_references = ERPDatabaseClient.ThirdReference.get_all(last_run_date, 1)

        if not third_references:
            logger.warning("No third references found")
            logger.info("✅ Third Reference Sync Summary: Success = 0, Failures = 0")
            return
        logger.info(f"Found {len(third_references)} third references to process")
        success_count = 0
        failure_count = 0

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(process_third_reference, record): record for record in third_references}

            for future in as_completed(futures):
                if future.result():
                    success_count += 1
                else:
                    failure_count += 1

        logger.info(f"✅ sync_third_reference_to_magento completed: {success_count} success, {failure_count} failed")
    except Exception as e:
        logger.error(f"❌ Error during third reference sync: {str(e)}", exc_info=True)
        raise
    finally:
        logger.info("#################################################################################################")
        logger.info("------------------------Finished third reference sync to Magento----------------------------")
        logger.info("#################################################################################################")