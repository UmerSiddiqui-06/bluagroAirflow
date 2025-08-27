from app.tasks.magento_to_SMB.customer_group_to_erp import sync_customer_group_to_erp
from app.tasks.magento_to_SMB.customer_to_erp import sync_customer_to_erp
from app.tasks.magento_to_SMB.customer_reference_to_erp import sync_custom_reference_to_erp
from app.utils.logger import send_buffered_alerts
from app.utils.logger import logger

def sync_unified(**kwargs):
    logger.info("##############################################################")
    logger.info("########### STARTING MAGENTO EBP SYNCING UNIFIED #############")
    logger.info("##############################################################")
    sync_customer_group_to_erp(**kwargs)
    sync_customer_to_erp(**kwargs)
    sync_custom_reference_to_erp(**kwargs)
    send_buffered_alerts(**kwargs)
    logger.info("##############################################################")
    logger.info("########### FINISHED MAGENTO EBP SYNCING UNIFIED #############")
    logger.info("##############################################################")
    return