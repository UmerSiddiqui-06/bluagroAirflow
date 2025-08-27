from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.utils.logger import logger
from app.utils.dag_run_time import get_last_dag_run_successful_date
import json

def cleanup_company_for_customer(erp_customer):
    """Handles cleanup of Magento company for a specific ERP customer if disabled"""
    try:
        customer_id = erp_customer["Id"]
        
        # Check if customer is disabled for Magento sync
        if erp_customer["xx_company_magento"] != 0 and erp_customer["ActiveState"] == 0:
            logger.info(f"Skipping enabled customer {customer_id} - no cleanup needed")
            return True  # Skipped counts as success
        
        # Find the Magento company for this customer using the direct lookup
        try:
            try:
                magento_company = MagentoAPIClient.Company.get_by_id_client_ebp(customer_id)
            except Exception as e:
                logger.info(f"No Magento company found for disabled ERP customer {customer_id} - nothing to delete")
                return True
            
            # Delete the company since customer is disabled
            MagentoAPIClient.Company.delete(magento_company["company_id"])
            logger.info(f"✅ Deleted Magento company ID {magento_company['company_id']} for disabled ERP customer: {customer_id}")
            
            # Delete any associated Magento customers
            company_customers = magento_company.get("customer_ids", [])
            company_customers.append(magento_company["super_user_id"])
            for cust_id in company_customers:
                try:
                    MagentoAPIClient.Customer.delete(cust_id)
                    logger.info(f"   - Deleted associated Magento customer ID {cust_id}")
                except Exception as e:
                    logger.error(f"❌ Failed to delete associated Magento customer ID {cust_id}: {str(e)}", exc_info=True)
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to process Magento company for disabled ERP customer {customer_id}: {str(e)}", exc_info=True)
            return False

    except Exception as e:
        logger.error(f"❌ Error while processing ERP customer {erp_customer.get('Id', 'UNKNOWN')}: {str(e)}", exc_info=True)
        return False

def cleanup_stale_magento_companies(**kwargs):
    """Main function to cleanup stale Magento companies based on disabled ERP customers"""
    try:
        logger.info("#################################################################################################")
        logger.info("--------------------------Starting cleanup of stale Magento companies----------------------------")
        logger.info("#################################################################################################")
        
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
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(cleanup_company_for_customer, customer): customer for customer in erp_customers}
            
            for future in as_completed(futures):
                if future.result():
                    success_count += 1
                else:
                    failure_count += 1

        logger.info(f"✅ Company cleanup completed: {success_count} successful/skipped, {failure_count} failed")

    except Exception as e:
        logger.error(f"Error during company cleanup: {str(e)}", exc_info=True)
        raise

    logger.info("#################################################################################################")
    logger.info("--------------------------Finished cleanup of stale Magento companies----------------------------")
    logger.info("#################################################################################################")