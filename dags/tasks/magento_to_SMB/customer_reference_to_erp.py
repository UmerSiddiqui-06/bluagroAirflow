from core.magento_api_client import MagentoAPIClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date, store_successful_run_time
from utils.logger import logger
from datetime import datetime

def generate_third_reference_entry(record):
    return {
        "ThirdId": record.get("id_client")
        "ItemId":  record.get("sku_produit"),
        "Reference":  record.get("value")
    }

def sync_customer_reference_to_erp(**kwargs):
    try:
        logger.info("Starting sync for customer references to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_reference_to_erp")
        
        if last_run_date:
            logger.info(f"Fetching customer references modified since last successful run: {last_run_date}")
            customer_references = MagentoAPIClient.get_modified_customer_references_since(last_run_date)
            if not customer_references:
                logger.info("No customer references modified since last successful run. Fetching all customer references.")
                customer_references = MagentoAPIClient.get_all_customer_references()
        else:
            logger.info("No previous successful run found. Fetching all customer references.")
            customer_references = MagentoAPIClient.get_all_customer_references()

        if not customer_references:
            logger.warning("No customer references found")
            return

        logger.info(f"Found {len(customer_references)} customer references to process")
        for reference in customer_references:
            try:
                logger.info(f"Processing customer reference with ID: {reference.get('id')}")
                SMB.sync_third_reference(generate_third_reference_entry(reference))
                logger.info(f"Customer reference {reference.get('id')} synced to SMB successfully")
            except Exception as e:
                logger.error(f"Error processing customer reference {reference.get('id')}: {e}")
    except Exception as e:
        logger.error(f"Error in sync_customer_reference_to_erp: {e}", exc_info=True)
        raise
    finally:
        logger.info("Completed sync for customer references to SMB")
