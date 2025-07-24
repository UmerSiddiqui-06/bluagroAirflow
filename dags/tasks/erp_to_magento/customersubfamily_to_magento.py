from collections import namedtuple


from core.api_client import MagentoAPIClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger

CustomerSubFamilyRecord = namedtuple('CustomerSubFamilyRecord', [
    'Caption'
])
def generate_customer_group_payload(record):
    return {
        "code": record.Caption,
        "tax_class_id": 3  # Typically 3 for customer groups (verify for your Magento)
    }

def send_customer_group_payload(record):
    status = MagentoAPIClient.check_payload_status("customer_group", payload)
    if status == -1:
        logger.info("Creating customer group...")
        MagentoAPIClient.create_customer_group(payload)
        logger.info("Customer group created successfully")
    elif status == 1:
        logger.info("Updating customer group...")
        MagentoAPIClient.update_customer_group(payload)
        logger.info("Customer group updated successfully")

def sync_customersubfamily_to_magento(**kwargs):
    db = DatabaseHelper(
        server=os.getenv("DB_SERVER"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )
    
    try:
        db.connect()
        logger.info("DB connected successfully for customer subfamilies sync")
        
        # Get the last successful DAG run time
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customersubfamily_to_magento")
        
        if last_run_date:
            logger.info(f"Fetching subfamilies modified since last successful run: {last_run_date}")
            subfamilies = db.get_modified_customersubfamilies_since(last_run_date)
            if not subfamilies:
                logger.info("No customer subfamilies modified since last successful run. Fetching all subfamilies.")
                subfamilies = db.get_all_customersubfamilies()
        else:
            logger.info("No previous successful run found. Fetching all subfamilies.")
            subfamilies = db.get_all_customersubfamilies()
            
        if not subfamilies:
            logger.warning("No customer subfamilies found")
            return
            
        logger.info(f"Found {len(subfamilies)} customer subfamilies to process")
        for subfamily in subfamilies:
            try:
                record = CustomerSubFamilyRecord(*subfamily)  # Unpack the tuple
                # Access by index if rows are tuples/lists
                
                logger.info(f"Processing subfamily  ({record.Caption})")
                send_customer_group_payload(
                    generate_customer_group_payload(record)
                )
                logger.info(f"Subfamily ({record.Caption}) processed successfully")
            except Exception as e:
                logger.error(f"Failed to process subfamily: {str(e)}", exc_info=True)
                continue
                
    except Exception as e:
        logger.error(f"Error in sync_customersubfamily_to_magento: {str(e)}", exc_info=True)
        raise
    finally:
        db.disconnect()
        logger.info("DB disconnected for customer subfamilies sync")