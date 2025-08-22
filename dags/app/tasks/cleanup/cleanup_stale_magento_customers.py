from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.logger import logger
from app.core.core_utils.field_extractors import extract_custom_attribute_value

def cleanup_customer(customer):
    try:
        id_contact_ebp = extract_custom_attribute_value(customer.get("custom_attributes", []), "id_contact_ebp")

        if not id_contact_ebp:
            logger.warning(f"Skipping Magento customer ID {customer['id']} due to missing id_contact_ebp")
            return True

        erp_contact = None
        try:
            erp_contact = ERPDatabaseClient.Contact.get_by_id(id_contact_ebp)
        except Exception as e:
            logger.error(f"❌ Failed to fetch ERP contact {id_contact_ebp}: {str(e)}", exc_info=True)
            return False
        
        delete_flag = False
        if erp_contact:
            if erp_contact["xx_customer_magento"] == 0:
                delete_flag = True
            if erp_contact["AssociatedCustomerId"]:
                erp_customer = None
                try:
                    erp_customer = ERPDatabaseClient.Customer.get_by_id(erp_contact["AssociatedCustomerId"])
                except Exception as e:
                    logger.error(f"❌ Failed to fetch ERP customer {erp_contact['AssociatedCustomerId']}: {str(e)}", exc_info=True)
                    return False
                if not erp_customer or erp_customer["xx_company_magento"] == 0 or erp_customer["ActiveState"] != 0:
                    delete_flag = True
            else:
                delete_flag = True
        else:
            delete_flag = True

        if delete_flag:
            try:
                MagentoAPIClient.Customer.delete(customer["id"])
                logger.info(f"✅ Deleted Magento customer ID {customer['id']}")
            except Exception as e:
                logger.error(f"❌ Failed to delete Magento customer ID {customer['id']}: {str(e)}", exc_info=True)
            return True
        return True
    except Exception as e:
        logger.error(f"❌ Error while processing Magento customer ID {customer.get('id', 'UNKNOWN')}: {str(e)}", exc_info=True)
        return False

def cleanup_stale_magento_customers(**kwargs):
    try:
        logger.info("Starting cleanup of stale Magento customers...")
        
        # Get all Magento customers
        try:
            magento_customers = MagentoAPIClient.Customer.get_all()
            logger.info(f"Found {len(magento_customers)} Magento customers for cleanup")
        except Exception as e:
            logger.error(f"❌ Failed to fetch Magento customers: {str(e)}", exc_info=True)
            raise

        cleanup_success = 0
        cleanup_failure = 0

        # Process cleanup in parallel
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(cleanup_customer, customer): customer for customer in magento_customers}

            for future in as_completed(futures):
                if future.result():
                    cleanup_success += 1
                else:
                    cleanup_failure += 1

        logger.info(f"✅ Cleanup completed: {cleanup_success} successful, {cleanup_failure} failed")

    except Exception as e:
        logger.error(f"Error during customer cleanup: {str(e)}", exc_info=True)
        raise

    logger.info("Customer cleanup task completed")