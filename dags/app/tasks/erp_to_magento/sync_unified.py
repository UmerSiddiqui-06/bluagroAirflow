from datetime import timedelta

from app.tasks.erp_to_magento.customer_to_magento import process_customer
from app.tasks.erp_to_magento.cleanup_company import cleanup_company
from app.utils.logger import send_buffered_alerts
from app.utils.logger import logger
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.core.erp_database_client import ERPDatabaseClient


def sync_unified(**kwargs):
    try:
        logger.info("#################################################################################################")
        logger.info("------------------------------Starting customer sync to Magento----------------------------------")
        logger.info("#################################################################################################")

        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)

        # Adjust from Airflow UTC → ERP DB GMT+2
        if last_run_date:
            last_run_date = last_run_date + timedelta(hours=2)

        logger.info(f"Last successful run date (adjusted to GMT+2): {last_run_date} in sync_customer_to_magento")

        logger.info("Fetching customers...")
        rows = ERPDatabaseClient.Customer.get_all(last_run_date)

        if not rows:
            logger.warning("No customers found")
            logger.info("✅ Customer Sync Summary: Success = 0, Failures = 0")
            return

        logger.info(f"Found {len(rows)} customers to process")

        for record in rows:        
            try:
                logger.info(f"=================================================================================================")
                logger.info(f"🚀 Processing customer {record['Id']}")
                result = process_customer(record)
                if result == "skipped":
                    logger.info(f"Skipping customer {record['Id']} as its syncing is disabled")
                elif result == "success":
                    logger.info(f"✅ Successfully processed customer {record['Id']}")
                logger.info(f"=================================================================================================")
            except Exception as e:
                logger.error(f"❌ Failed to process customer {record['Id']}: {str(e)}", exc_info=True)
                logger.info(f"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
                logger.info(f"🚀 Processing cleanup for customer {record['Id']}")
                cleanup_company(record)
                logger.info(f"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
                raise e
    except Exception as e:
        logger.error(f"Error in sync_customer_to_magento: {str(e)}", exc_info=True)
        raise e

    logger.info("#################################################################################################")
    logger.info("------------------------------Finished customer sync to Magento-----------------------------------")
    logger.info("#################################################################################################")

    logger.info("#################################################################################################")
    logger.info("-------------------------------------Starting cleanup -------------------------------------------")
    logger.info("#################################################################################################")

    try:
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)

        # Adjust from Airflow UTC → ERP DB GMT+2
        if last_run_date:
            last_run_date = last_run_date + timedelta(hours=2)

        logger.info(f"Last successful run date (adjusted to GMT+2): {last_run_date} for cleanup")
        
        try:
            erp_customers = ERPDatabaseClient.Customer.get_all(last_run_date)
            logger.info(f"Found {len(erp_customers)} ERP customers to process for cleanup")
        except Exception as e:
            logger.error(f"❌ Failed to fetch ERP customers: {str(e)}", exc_info=True)
            raise e

        if not erp_customers:
            logger.info("No ERP customers found for cleanup")
            return

        for customer in erp_customers:
            try:
                logger.info(f"=================================================================================================")
                logger.info(f"🚀 Processing customer {customer['Id']} for cleanup")
                result = cleanup_company(customer)
                if result == "success":
                    logger.info(f"✅ Successfully processed customer {customer['Id']} for cleanup")
                logger.info(f"=================================================================================================")
            except Exception as e:
                logger.error(f"❌ Error processing customer {customer['Id']} for cleanup: {str(e)}")
                raise e

        logger.info(f"✅ Company cleanup completed")

    except Exception as e:
        logger.error(f"Error during company cleanup: {str(e)}")
        raise e

    logger.info("#################################################################################################")
    logger.info("-------------------------------------Finished cleanup -------------------------------------------")
    logger.info("#################################################################################################")

    send_buffered_alerts(**kwargs)

    return
