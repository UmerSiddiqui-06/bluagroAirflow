from datetime import timedelta
from zoneinfo import ZoneInfo  # ✅ built-in timezone support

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

        # Convert Airflow UTC → France local time (handles DST automatically)
        if last_run_date:
            # Convert Airflow UTC → France local time
            last_run_date = (
                last_run_date.replace(tzinfo=ZoneInfo("UTC"))
                .astimezone(ZoneInfo("Europe/Paris"))
                .replace(tzinfo=None)  # naive France local time for SQL Server
            )


        logger.info(f"Last successful run date (converted to Europe/Paris): {last_run_date} in sync_customer_to_magento")

        logger.info("Fetching customers...")
        rows = []
        if last_run_date:
            rows = ERPDatabaseClient.Customer.get_all(last_run_date)
        else:
            rows = ERPDatabaseClient.Customer.get_all(xx_company_magento=1, active_state=0)


        logger.info(f"Found {len(rows)} customers to process")

        for record in rows:        
            try:
                logger.info(f"=================================================================================================")
                logger.info(f"🚀 Processing customer Id: {record['Id']}, Name:{record['Name']}")
                process_customer(record)
                logger.info(f"================================================================================================")
            except Exception as e:
                logger.error(f"❌ Failed to process customer Id: {record['Id']}, Name: {record['Name']}: {str(e)}", exc_info=True)
                cleanup_company(record)
                raise e
    except Exception as e:
        logger.error(f"Error in sync_customer_to_magento: {str(e)}", exc_info=True)
        send_buffered_alerts(**kwargs)
        raise e

    logger.info("#################################################################################################")
    logger.info("------------------------------Finished customer sync to Magento-----------------------------------")
    logger.info("#################################################################################################")
    send_buffered_alerts(**kwargs)
    

    return
