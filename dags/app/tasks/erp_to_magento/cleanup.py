from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.logger import logger
from app.utils.dag_run_time import get_last_dag_run_successful_date
import json

def cleanup_customer_for_contact(erp_contact):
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
            


def cleanup_company_for_customer(erp_customer):
    """Handles cleanup of Magento company for a specific ERP customer if disabled"""    
    # Find the Magento company for this customer using the direct lookup

    if erp_customer["xx_company_magento"] == 0 or erp_customer["ActiveState"] != 0:
        magento_company = MagentoAPIClient.Company.get_by_id_client_ebp(erp_customer["Id"]) 
        MagentoAPIClient.Company.delete(magento_company["company_id"])
        logger.info(f"✅ Deleted Magento company ID {magento_company['company_id']} for disabled ERP customer: {erp_customer["Id"]}")    
    else:
        logger.info(f"Skipping enabled customer {erp_customer["Id"]} with company association - no cleanup needed")   
        
    contacts = ERPDatabaseClient.Contact.get_by_customer(erp_customer["Id"])
    for contact in contacts:
        try:
            result = cleanup_customer_for_contact(contact)
            if result == "skipped":
                logger.info(f"Skipping contact for disabled customer {erp_customer["Id"]} as its syncing is disabled")
            elif result == "success":
                logger.info(f"✅ Contact for disabled customer {erp_customer["Id"]} processed successfully")
        except Exception as e:
            logger.error(f"❌ Error while cleaning up ERP contact {contact.get('Id', 'UNKNOWN')}: {str(e)}", exc_info=True)
    return "success"        

def cleanup(**kwargs):
    """Main function to cleanup stale Magento companies based on disabled ERP customers"""
    try:
        # Get last successful DAG run date
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} for cleanup")
        
        # Get all customers from DB since last run
        try:
            erp_customers = ERPDatabaseClient.Customer.get_all(last_run_date)
            logger.info(f"Found {len(erp_customers)} ERP customers to process for cleanup")
        except Exception as e:
            logger.error(f"❌ Failed to fetch ERP customers: {str(e)}", exc_info=True)
            raise

        if not erp_customers:
            logger.info("No ERP customers found for cleanup")
            return

        success_count = 0
        failure_count = 0

        # Process all customers in parallel - each worker handles the filtering
        for customer in erp_customers:
            if cleanup_company_for_customer(customer):
                success_count += 1
            else:
                failure_count += 1

        logger.info(f"✅ Company cleanup completed: {success_count} successful/skipped, {failure_count} failed")

    except Exception as e:
        logger.error(f"Error during company cleanup: {str(e)}", exc_info=True)
        raise
