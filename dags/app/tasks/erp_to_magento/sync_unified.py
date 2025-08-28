from app.tasks.erp_to_magento.customer_to_magento import process_customer
from app.tasks.erp_to_magento.cleanup_stale_magento_customers import cleanup_stale_magento_customers
from app.tasks.erp_to_magento.cleanup_stale_magento_companies import cleanup_stale_magento_companies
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
        logger.info(f"Last successful run date: {last_run_date} in sync_customer_to_magento")

        logger.info("Fetching customers...")
        rows = ERPDatabaseClient.Customer.get_all(last_run_date)

        if not rows:
            logger.warning("No customers found")
            logger.info("✅ Customer Sync Summary: Success = 0, Failures = 0")
            return

        logger.info(f"Found {len(rows)} customers to process")

        success_count = 0
        failure_count = 0
        skipped_count = 0

        for record in rows:
            result = process_customer(record)
            if result == "success":
                success_count += 1
            elif result == "failed":
                failure_count += 1
            elif result == "skipped":
                skipped_count += 1

        logger.info(
            f"✅ sync_customer_to_magento finished: "
            f"{success_count} success, {failure_count} failed, {skipped_count} skipped"
        )

    except Exception as e:
        logger.error(f"Error in sync_customer_to_magento: {str(e)}", exc_info=True)
        raise

    logger.info("#################################################################################################")
    logger.info("------------------------------Finished customer sync to Magento-----------------------------------")
    logger.info("#################################################################################################")

    logger.info("#################################################################################################")
    logger.info("------------------------------Starting cleanup of stale Magento companies------------------------")
    logger.info("#################################################################################################")

    cleanup_stale_magento_companies(**kwargs)

    logger.info("#################################################################################################")
    logger.info("------------------------------Finished cleanup of stale Magento companies------------------------")
    logger.info("#################################################################################################")

    logger.info("#################################################################################################")
    logger.info("------------------------------Starting cleanup of stale Magento customers------------------------")
    logger.info("#################################################################################################")

    cleanup_stale_magento_customers(**kwargs)

    logger.info("#################################################################################################")
    logger.info("------------------------------Finished cleanup of stale Magento customers------------------------")
    logger.info("#################################################################################################")

    send_buffered_alerts(**kwargs)

    return
