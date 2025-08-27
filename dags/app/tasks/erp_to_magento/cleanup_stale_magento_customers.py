from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.logger import logger
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.core.core_utils.field_extractors import extract_custom_attribute_value
from app.core.core_utils.field_extractors import extract_amcompany_custom_attribute_value_from_customer

def cleanup_customer_for_contact(erp_contact):
    """Handles cleanup of Magento customer for a specific ERP contact"""
    try:
        contact_id = erp_contact["Id"]
        
        # Find the Magento customer for this contact using the direct lookup
        try:
            try:
                magento_customer = MagentoAPIClient.Customer.get_by_id_contact_ebp(contact_id)
            except Exception as e:
                logger.info(f"No Magento customer found for ERP contact {contact_id} - nothing to delete")
                return True  # No customer exists, so successful
            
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
                return True
            else:
                logger.info(f"Skipping enabled contact {contact_id} with company association - no cleanup needed")
                return True  # Skipped counts as success
            
        except Exception as e:
            logger.error(f"❌ Failed to process Magento customer for ERP contact {contact_id}: {str(e)}", exc_info=True)
            return False

    except Exception as e:
        logger.error(f"❌ Error while processing ERP contact {erp_contact.get('Id', 'UNKNOWN')}: {str(e)}", exc_info=True)
        return False

def cleanup_stale_magento_customers(**kwargs):
    """Main function to cleanup stale Magento customers"""
    try:
        logger.info("#################################################################################################")
        logger.info("--------------------------Starting cleanup of stale Magento customers----------------------------")
        logger.info("#################################################################################################")
        
        # Get last successful DAG run date
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} for customer cleanup")
        
        # Get all contacts from DB since last run
        try:
            erp_contacts = ERPDatabaseClient.Contact.get_all(last_run_date)
            logger.info(f"Found {len(erp_contacts)} ERP contacts to process for cleanup")
        except Exception as e:
            logger.error(f"❌ Failed to fetch ERP contacts: {str(e)}", exc_info=True)
            raise

        if not erp_contacts:
            logger.info("No ERP contacts found for cleanup")
            return

        success_count = 0
        failure_count = 0

        # Process all contacts in parallel - each worker handles the filtering
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(cleanup_customer_for_contact, contact): contact for contact in erp_contacts}
            
            for future in as_completed(futures):
                if future.result():
                    success_count += 1
                else:
                    failure_count += 1

        logger.info(f"✅ Customer cleanup completed: {success_count} successful/skipped, {failure_count} failed")

    except Exception as e:
        logger.error(f"Error during customer cleanup: {str(e)}", exc_info=True)
        raise

    logger.info("#################################################################################################")
    logger.info("--------------------------Finished cleanup of stale Magento customers----------------------------")
    logger.info("#################################################################################################")