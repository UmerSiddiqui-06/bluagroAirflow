
from app.tasks.erp_to_magento.customersubfamily_to_magento import sync_customersubfamily_to_magento
from app.tasks.erp_to_magento.contact_to_magento import sync_contact_to_magento
from app.tasks.erp_to_magento.customer_to_magento import sync_customer_to_magento
from app.tasks.erp_to_magento.thirdreference_to_magento import sync_third_reference_to_magento
from app.tasks.erp_to_magento.cleanup_stale_magento_customers import cleanup_stale_magento_customers
from app.tasks.erp_to_magento.cleanup_stale_magento_companies import cleanup_stale_magento_companies
from app.utils.logger import send_buffered_alerts
from app.utils.logger import logger

def sync_unified(**kwargs):
    logger.info("##############################################################")
    logger.info("########### STARTING EBP MAGENTO SYNCING UNIFIED #############")
    logger.info("##############################################################")
    sync_customersubfamily_to_magento(**kwargs)
    sync_contact_to_magento(**kwargs)
    sync_customer_to_magento(**kwargs)
    cleanup_stale_magento_companies(**kwargs)
    cleanup_stale_magento_customers(**kwargs)
    sync_third_reference_to_magento(**kwargs)
    send_buffered_alerts(**kwargs)
    logger.info("##############################################################")
    logger.info("############ FINISHED EBP MAGENTO SYNCING UNIFIED ############")
    logger.info("##############################################################")
    return