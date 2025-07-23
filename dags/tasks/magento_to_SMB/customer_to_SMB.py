from core.magento_api_client import MagentoAPIClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger

def generate_customer_entry(record):
    return {
        "MainDeliveryContact_Civility": # will be set later,
        "MainDeliveryContact_FirstName": # will be set later,
        "MainDeliveryContact_Name": # will be set later,
        "MainDeliveryContact_Fax": # will be set later,
        "MainDeliveryContact_Email": # will be set later,
        "SettlementModeId": # will be set later,
        "xx_Seuil_frais_de_port_gratuit_web": # will be set
    }

def generater_contact_entry(record):
    return {
        "ContactFields_Civility": # will be set later,
        "ContactFields_FirstName": # will be set later,
        "ContactFields_Name": # will be set later,
        "ContactFields_Fax": # will be set later,
        "ContactFields_Email": # will be set later,
        "IsMainDelivery": # will be set later,
    }

def sync_customer_to_SMB(**kwargs):
    try:
        logger.info("Starting sync for customers to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_to_SMB")
        if last_run_date:
            logger.info(f"Fetching customers modified since last successful run: {last_run_date}")
            customers = MagentoAPIClient.get_modified_customers_since(last_run_date)
        else:
            logger.info("No previous successful run found. Fetching all customers.")
            customers = MagentoAPIClient.get_all_customers()

        if not customers:
            logger.warning("No customers found")
            return

        logger.info(f"Found {len(customers)} customers to process")
        for customer in customers:
            try:
                logger.info(f"Processing customer: {customer.Name}")
                SMB.sync_customer(
                    generate_customer_entry(customer)
                )
                SMB.sync_contact(
                    generater_contact_entry(customer)
                )
                logger.info(f"Customer {customer.Name} synced to SMB successfully")
            except Exception as e:
                logger.error(f"Error processing customer {customer.Name}: {e}")
    except Exception as e:
        logger.error(f"Error in sync_customer_to_SMB: {e}", exc_info=True)
        raise
    finally:
        store_successful_run_time(execution_date=datetime.utcnow(), **kwargs)
        logger.info("Completed sync for customers to SMB")