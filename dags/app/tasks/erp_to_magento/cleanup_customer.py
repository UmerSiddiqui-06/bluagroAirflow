from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.logger import logger
from app.utils.dag_run_time import get_last_dag_run_successful_date
import json
from app.core.core_utils.field_extractors import extract_amcompany_custom_attribute_value_from_customer
def cleanup_customer(erp_contact):
    try:
        """Handles cleanup of Magento customer for a specific ERP contact"""
        contact_id = erp_contact["Id"]
        
        # Find the Magento customer for this contact using the direct lookup
        try:
            magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(contact_id)
        except Exception as e:
            logger.info(f"Skipping contact Id: {contact_id}, ContactFields_Name: {erp_contact['ContactFields_Name']} as no Magento customer found")
            return 
        
        # Determine if we should delete the customer
        should_delete = False
        delete_reason = ""
        
        # Check if customer has no company association - delete regardless of xx_customer_magento status
        company_id = extract_amcompany_custom_attribute_value_from_customer(magento_customer, "company_id")
        if not company_id:
            should_delete = True
            delete_reason = "no company association"
        
        # If company exists, check if contact is disabled for Magento sync
        elif erp_contact["xx_customer_magento"] == 0:
            should_delete = True
            delete_reason = "contact sync disabled"
        
        # Delete the customer if needed
        if should_delete:
            try:
                MagentoAPIClient.Customer.delete(magento_customer["id"])
                logger.info(f"✅ Customer {magento_customer['id']} deleted successfully")
            except Exception as e:
                logger.error(f"Failed to delete customer {magento_customer['id']}: {str(e)}")
                raise
            
            third_refs = ERPDatabaseClient.ThirdReference.get_by_third_id(contact_id)
            logger.info(f"~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")   
            for third_ref in third_refs:        
                try:
                    try:
                        custom_ref = MagentoAPIClient.CustomReference.get(
                            {
                                "id_client": magento_customer["id"],
                                "sku_produit": third_ref["ItemId"],
                            }
                        )
                    except Exception as e:
                        logger.info(f"Skipping custom reference Id: {third_ref['Id']}, Contact {contact_id}")
                        continue    
                    MagentoAPIClient.CustomReference.delete(
                        {
                            "id_client": magento_customer["id"],
                            "sku_produit": third_ref["ItemId"],
                        }   
                    )    
                    logger.info(f"✅ Custom reference {third_ref['Id']} for contact {contact_id} deleted successfully")
                except Exception as e:
                    logger.error(f"Failed to delete custom reference for contact {contact_id}: {str(e)}")
                    raise
            logger.info(f"~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
            return
        else:
            logger.info(f"Skipping cleanup for contact {contact_id}")
            return
    except Exception as e:
        logger.error(f"❌ Error in cleanup_customer for contact Id: {erp_contact.get('Id', 'UNKNOWN')}: {str(e)}", exc_info=True)
        raise