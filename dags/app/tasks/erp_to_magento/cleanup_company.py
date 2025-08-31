from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.logger import logger
from app.utils.dag_run_time import get_last_dag_run_successful_date
import json
from app.tasks.erp_to_magento.cleanup_customer import cleanup_customer   
from app.core.core_utils.field_extractors import extract_amcompany_custom_attribute_value_from_customer

def cleanup_company(erp_customer):
    """Handles cleanup of Magento company for a specific ERP customer if disabled"""    
    # Find the Magento company for this customer using the direct lookup

    if erp_customer["xx_company_magento"] == 0 or erp_customer["ActiveState"] != 0:
        try:
            magento_company = MagentoAPIClient.Company.get_by_id_client_ebp(erp_customer["Id"])         
            MagentoAPIClient.Company.delete(magento_company["company_id"])
        except Exception as e:
            pass
    else:
        logger.info(f"Skipping enabled customer {erp_customer['Id']} with company association - no cleanup needed")   
        
    contacts = ERPDatabaseClient.Contact.get_by_customer(erp_customer["Id"])
    for contact in contacts:        
        try:
            logger.info(f"-------------------------------------------------------------------------------------------------")
            logger.info(f"🚀 Processing contact for disabled customer {erp_customer['Id']}")
            result = cleanup_customer(contact)
            if result == "skipped":
                logger.info(f"Skipping contact for disabled customer {erp_customer['Id']}")
            elif result == "success":
                logger.info(f"✅ Contact for disabled customer {erp_customer['Id']} processed successfully")
            logger.info(f"-------------------------------------------------------------------------------------------------")
        except Exception as e:
            logger.error(f"❌ Error while cleaning up ERP contact {contact.get('Id', 'UNKNOWN')}: {str(e)}", exc_info=True)
            raise e
    return "success" 