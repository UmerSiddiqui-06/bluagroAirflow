from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

def generate_third_reference_payload(record):
    return {
        "id_client": MagentoAPIClient.Customer.get_by_id_contact_ebp(record["ThirdId"])['id'],
        "sku_produit": record["ItemId"],
        "value": record["Reference"],
    }

def send_third_reference_payload(payload):
    status = MagentoAPIClient.check_payload_status("custom_references", payload)
    
    if status == -1:
        logger.info("Creating third reference...")
        MagentoAPIClient.CustomReference.create(payload)
        logger.info("Third reference created successfully")
    elif status == 1:
        logger.info("Updating third reference...")
        MagentoAPIClient.CustomReference.update(payload)
        logger.info("Third reference updated successfully")

def sync_third_reference_to_magento(**kwargs):
    try:
        logger.info("DB connected successfully for third reference sync")
        
        # Get the last successful DAG run time
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_third_reference_to_magento")
        
        # Fetch third references
        logger.info("Fetching third references...")
        third_references = ERPDatabaseClient.ThirdReference.get_all(last_run_date, 1)
        
        success_count = 0
        failure_count = 0

        if not third_references:
            logger.warning("No third references found")
            return
            
        logger.info(f"Found {len(third_references)} third references to process")
        
        for record in third_references:
            try:
                logger.info(f"Processing third reference ({record['Id']})")
                send_third_reference_payload(generate_third_reference_payload(record))
                logger.info(f"Third reference ({record['Id']}) processed successfully")
                success_count += 1
            except Exception as e:
                failure_count += 1
                logger.error(f"Failed to process third reference {record['Id']}: {str(e)}", exc_info=True)

        logger.info(f"✅ sync_third_reference_to_magento completed: {success_count} success, {failure_count} failed")
        all=MagentoAPIClient.CustomReference.get_all()  #TODO: This line is for debugging purposes, remove in production
        logger.info(f"Fetched {len(all)} custom references from Magento API")
        for ref in all:
            logger.info(f"Custom Reference: {ref}")

    except Exception as e:
        logger.error(f"Error during third reference sync: {str(e)}", exc_info=True)
