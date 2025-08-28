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
        logger.info(f"✅ Deleted Magento customer ID {magento_customer['id']} for {delete_reason} (contact: {contact_id})")
        return "success"
    else:
        logger.info(f"Skipping enabled contact {contact_id} with company association - no cleanup needed")
        return "skipped"  # Skipped counts as success