from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.logger import logger
from app.core.core_utils.field_extractors import extract_amcompany_custom_attribute_value_from_company
import json

def cleanup_company(company):
    """Handles cleanup of a single Magento company"""
    try:
        # Extract the EBP customer ID from company custom attributes
        ebp_customer_id = extract_amcompany_custom_attribute_value_from_company(company.get("extension_attributes", []), "_1754292691875_875")
        
        if not ebp_customer_id:
            logger.warning(f"Skipping Magento company ID {company.get('company_id', 'UNKNOWN')} due to missing EBP customer ID")
            return True

        # Check if the customer exists in ERP and is enabled for Magento sync
        erp_customer = None
        try:
            erp_customer = ERPDatabaseClient.Customer.get_by_id(ebp_customer_id)
        except Exception as e:
            logger.error(f"❌ Failed to fetch ERP customer {ebp_customer_id}: {str(e)}", exc_info=True)
            return False

        # Delete company if it doesn't exist in ERP or sync is disabled
        if not erp_customer or erp_customer["xx_company_magento"] == 0 or erp_customer["ActiveState"] != 0:
            try:
                MagentoAPIClient.Company.delete(company["id"])
                logger.info(f"✅ Deleted Magento company ID {company['company_id']} (ERP customer: {ebp_customer_id})")
            except Exception as e:
                logger.error(f"❌ Failed to delete Magento company ID {company['company_id']}: {str(e)}", exc_info=True)
                return False
            return True
        
        return True

    except Exception as e:
        logger.error(f"❌ Error while processing Magento company ID {company.get('company_id', 'UNKNOWN')}: {str(e)}", exc_info=True)
        return False

def cleanup_stale_magento_companies(**kwargs):
    """Main function to cleanup stale Magento companies"""
    try:
        logger.info("Starting cleanup of stale Magento companies...")
        
        # Get all Magento companies
        try:
            magento_companies = MagentoAPIClient.Company.get_all()
            logger.info(f"Found {len(magento_companies)} Magento companies for cleanup")
        except Exception as e:
            logger.error(f"❌ Failed to fetch Magento companies: {str(e)}", exc_info=True)
            raise

        cleanup_success = 0
        cleanup_failure = 0

        # Process cleanup in parallel
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(cleanup_company, company): company for company in magento_companies}

            for future in as_completed(futures):
                if future.result():
                    cleanup_success += 1
                else:
                    cleanup_failure += 1

        logger.info(f"✅ Company cleanup completed: {cleanup_success} successful, {cleanup_failure} failed")

    except Exception as e:
        logger.error(f"Error during company cleanup: {str(e)}", exc_info=True)
        raise

    logger.info("Company cleanup task completed")