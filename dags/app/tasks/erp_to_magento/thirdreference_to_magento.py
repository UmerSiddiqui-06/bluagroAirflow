from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger

def generate_third_reference_payload(record):
    id_client = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["ThirdId"])
    if not id_client:
        logger.error(f"No Magento customer found for ThirdId {record['ThirdId']}")
        raise 
    return {
        "id_client": id_client["id"],
        "sku_produit": record["ItemId"],
        "value": record["Reference"],
    }


def process_third_reference(record):
    """Generate payload and send it, handling exceptions."""
    try:
        if record['ReferenceThirdType']!=1:
            logger.info(f"Skipped third reference Id: {record['Id']}, ThirdId: {record['ThirdId']} because it is disabled")
            return
        payload = generate_third_reference_payload(record)
        result = MagentoAPIClient.CustomReference.sync(payload)
        logger.info(f"✅ Third reference Id: {record['Id']}, ThirdId: {record['ThirdId']} {result} successfully")
    except Exception as e:
        logger.error(f"❌ Failed to process third reference {record['Id']}: {str(e)}")
        raise     
