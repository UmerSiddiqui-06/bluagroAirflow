from collections import namedtuple



from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

ThirdReferenceRecord = namedtuple('ThirdReferenceRecord', [
    "ThirdId",
    "ItemId",
    "Reference",
])

def generate_third_reference_payload(record):
    return {
        "id_client": MagentoAPIClient.get_customer_id_by_email(
            MagentoAPIClient.get_customer_email(record.ThirdId)
        ),
        "sku_produit": record.ItemId,
        "Reference": record.Reference,
    }

def send_third_reference_payload(payload):
    status = MagentoAPIClient.check_payload_status("third_reference", payload)
    
    if status == -1:
        logger.info("Creating third reference...")
        MagentoAPIClient.create_third_reference(payload)
        logger.info("Third reference created successfully")
    elif status == 1:
        logger.info("Updating third reference...")
        MagentoAPIClient.update_third_reference(payload)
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
        third_references = ERPDatabaseClient.get_third_references(last_run_date)
            
        if not third_references:
            logger.warning("No third references found")
            return
            
        logger.info(f"Found {len(third_references)} third references to process")
        
        for ref in third_references:
            try:
                record = ThirdReferenceRecord(*ref)  # Unpack the tuple
                send_third_reference_payload(
                    generate_third_reference_payload(record)
                )
                logger.info(f"Third reference ({record.Reference}) processed successfully")
            except Exception as e:
                logger.error(f"Failed to process third reference: {str(e)}", exc_info=True)
                
    except Exception as e:
        logger.error(f"Error during third reference sync: {str(e)}", exc_info=True)