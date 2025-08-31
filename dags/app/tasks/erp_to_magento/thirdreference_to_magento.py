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
    logger.info("~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
    """Generate payload and send it, handling exceptions."""
    if record['ReferenceThirdType']!=1:
        return "skipped"
    payload = generate_third_reference_payload(record)
    MagentoAPIClient.CustomReference.sync(payload)
    logger.info("~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
    return "success"
