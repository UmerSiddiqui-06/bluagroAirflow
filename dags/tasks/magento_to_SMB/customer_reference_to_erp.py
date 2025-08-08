from core.magento_api_client import MagentoAPIClient
from core.smb_client import SMBClient
from utils.dag_run_time import get_last_dag_run_successful_date, store_successful_run_time
from utils.logger import logger
from datetime import datetime
from core.core_utils.field_extractors import extract_custom_attribute_value

def generate_third_reference_entry(record):
    logger.debug(f"Generating third reference entry for record: {record}")
    customer = MagentoAPIClient.Customer.get_by_id(record["id_client"])
    logger.debug(f"Customer data fetched: {customer}")
    id_contact_ebp = extract_custom_attribute_value(customer['custom_attributes'], 'id_contact_ebp')
    logger.debug(f"id_contact_ebp: {id_contact_ebp}")
    return {
        "ThirdId": extract_custom_attribute_value(
                MagentoAPIClient.Customer.get_by_id(record["id_client"])['custom_attributes'], 'id_contact_ebp'
            ),
        "ItemId": record["sku_produit"],
        "Reference": record["value"]
    }

def sync_custom_reference_to_erp(**kwargs):
    success_count = 0
    failure_count = 0

    dag_id = kwargs['dag'].dag_id

    try:
        logger.info("Starting sync for custom references to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_custom_reference_to_erp")

        logger.info(f"Fetching custom references modified since last successful run: {last_run_date}")
        custom_references = MagentoAPIClient.CustomReference.get_all(last_run_date)

        if not custom_references:
            logger.warning("No custom references found")
            logger.info(f"Custom Reference Sync Summary: Success = 0, Failures = 0")
            return

        logger.info(f"Found {len(custom_references)} custom references to process")
        for reference in custom_references:
            try:
                logger.info(f"Processing custom reference with ID: {reference['id']}")
                SMBClient.ThirdReference.sync(generate_third_reference_entry(reference))
                logger.info(f"Custom reference {reference['id']} synced to SMB successfully")
                success_count += 1
            except KeyError as e:
                logger.error(f"Missing expected field in reference data: {e}")
                failure_count += 1
            except Exception as e:
                logger.error(f"Error processing custom reference {reference.get('id', 'UNKNOWN')}: {e}")
                failure_count += 1
    except Exception as e:
        logger.error(f"Error in sync_custom_reference_to_erp: {e}", exc_info=True)
        raise
    finally:
        logger.info(f"Custom Reference Sync Summary: Success = {success_count}, Failures = {failure_count}")
        logger.info("Completed sync for custom references to SMB")