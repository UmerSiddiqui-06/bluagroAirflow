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
