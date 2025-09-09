from app.core.magento_api_client import MagentoAPIClient
from app.core.smb_client import SMBClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from datetime import datetime
from app.core.core_utils.field_extractors import extract_custom_attribute_value
import os
from zoneinfo import ZoneInfo
def generate_third_reference_entry(record):
    customer = MagentoAPIClient.Customer.get_by_id(record["id_client"])
    if not customer:
        raise ValueError(f"No Magento customer found for id_client {record['id_client']}")
    id_contact_ebp = extract_custom_attribute_value(customer['custom_attributes'], 'id_contact_ebp')
    if not id_contact_ebp:
        raise ValueError(f"No id_contact_ebp found for customer {record['id_client']}")
    return {
        "ThirdId": id_contact_ebp,
        "ItemId": record["sku_produit"],
        "Reference": record["value"]
    }

def sync_custom_reference_to_erp(**kwargs):
    success_count = 0
    failure_count = 0

    dag_id = kwargs['dag'].dag_id

    try:
        logger.info("#################################################################################################")
        logger.info("------------------------Starting sync for custom references to SMB--------------------------------")
        logger.info("#################################################################################################")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)

        # Convert Airflow UTC → France local time (handles DST automatically)
        if last_run_date:
            # Convert Airflow UTC → France local time
            last_run_date = (
                last_run_date.replace(tzinfo=ZoneInfo("UTC"))
                .astimezone(ZoneInfo("Europe/Paris"))
                .replace(tzinfo=None)  # naive France local time for SQL Server
            )
        logger.info(f"Last successful run date (converted to Europe/Paris): {last_run_date} in sync_custom_reference_to_erp")


        custom_references = MagentoAPIClient.CustomReference.get_all(last_run_date)


        logger.info(f"Found {len(custom_references)} custom references to process")
        for reference in custom_references:
            try:
                logger.info(f"=================================================================================================")
                logger.info(f"🚀 Processing custom reference {reference['id']}")
                result = SMBClient.ThirdReference.sync(generate_third_reference_entry(reference))
                logger.info(f"✅ Successfully {result} custom reference {reference['id']}")
                logger.info(f"=================================================================================================")
            except Exception as e:
                logger.error(f"❌ Error processing custom reference {reference['id']}: {e}")
                raise e
    except Exception as e:
        logger.error(f"❌ Error in sync_custom_reference_to_erp: {e}", exc_info=True)
        raise e
    
    logger.info("#################################################################################################")
    logger.info("------------------------Finished sync for custom references to SMB--------------------------------")
    logger.info("#################################################################################################")
