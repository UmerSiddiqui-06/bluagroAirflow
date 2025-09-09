from app.tasks.magento_to_SMB.customer_to_erp import sync_customer_to_erp
from app.tasks.magento_to_SMB.customer_reference_to_erp import sync_custom_reference_to_erp
from app.utils.logger import send_buffered_alerts
from app.utils.logger import logger
from app.core.smb_client import SMBClient

def sync_unified(**kwargs):
    try:
        logger.info("##############################################################")
        logger.info("########### STARTING MAGENTO EBP SYNCING UNIFIED #############")
        logger.info("##############################################################")
        sync_customer_to_erp(**kwargs)
        sync_custom_reference_to_erp(**kwargs)
        SMBClient.flush_all()
        send_buffered_alerts(**kwargs)
        logger.info("##############################################################")
        logger.info("########### FINISHED MAGENTO EBP SYNCING UNIFIED #############")
        logger.info("##############################################################")
    except Exception as e:
        logger.error(f"Error in sync_unified: {str(e)}", exc_info=True)
        send_buffered_alerts(**kwargs)
        raise e
