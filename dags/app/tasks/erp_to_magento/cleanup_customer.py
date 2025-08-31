from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.logger import logger
from app.utils.dag_run_time import get_last_dag_run_successful_date
import json
from app.core.core_utils.field_extractors import extract_amcompany_custom_attribute_value_from_customer
def cleanup_customer(erp_contact):
    """Handles cleanup of Magento customer for a specific ERP contact"""
    contact_id = erp_contact["Id"]
    
    # Find the Magento customer for this contact using the direct lookup
    try:
        magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(contact_id)
    except Exception as e:
        logger.info(f"No Magento customer found for ERP contact {contact_id} - nothing to delete")
        return "skipped"  # No customer exists, so successful
    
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
        MagentoAPIClient.Customer.delete(magento_customer["id"])
        third_refs = ERPDatabaseClient.ThirdReference.get_by_third_id(contact_id)
        for third_ref in third_refs:   
            logger.info(f"~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")   
            logger.info(f"Deleting custom reference {third_ref['Id']} for contact {contact_id}")      
            try:
                try:
                    custom_ref = MagentoAPIClient.CustomReference.get(
                        {
                            "id_client": magento_customer["id"],
                            "sku_produit": third_ref["ItemId"],
                        }
                    )
                except Exception as e:
                    logger.info(f"Skipping custom reference {third_ref['Id']} for contact {contact_id}")
                    continue    
                MagentoAPIClient.CustomReference.delete(
                    {
                        "id_client": magento_customer["id"],
                        "sku_produit": third_ref["ItemId"],
                    }   
                )    
                logger.info(f"✅ Custom reference {third_ref['Id']} for contact {contact_id} processed successfully") 
                logger.info(f"~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
            except Exception as e:
                logger.error(f"Failed to delete custom reference for contact {contact_id}: {str(e)}")
        logger.info(f"###############################################################################################")
        return "success"
    else:
        logger.info(f"Skipping enabled contact {contact_id} with company association - no cleanup needed")
        logger.info(f"###############################################################################################")
        return "skipped"  # Skipped counts as success