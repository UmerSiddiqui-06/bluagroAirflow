from core.magento_api_client import MagentoAPIClient
from core.smb import SMB
from utils.dag_run_time import get_last_dag_run_successful_date

from utils.logger import logger

def generate_customer_entry(record):
    db = DatabaseHelper(
        server=os.getenv("DB_SERVER"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )   
    db.connect()
    customer_group_name = MagentoAPIClient.get_customer_group_name(record.get("customer_group_id"))
    db.close()
    return {
        "MainDeliveryContact_Email": MagentoAPIClient.get_customer_email(record.get("super_user_id")),
        "Name": record.get("company_name"),
        "MainInvoicingAddress_Address1": record.get("street", [None])[0],
        "MainInvoicingAddress_Address2": record.get("street", [None])[1],
        "MainInvoicingAddress_Address3": record.get("street", [None])[2],
        "MainInvoicingAddress_Address4": record.get("street", [None])[3],
        "MainInvoicingAddress_ZipCode":  record.get("postcode"),
        "MainInvoicingAddress_City":     record.get("city"),
        "MainInvoicingAddress_CountryIsoCode": record.get("country_id"),
        "MainInvoicingContact_Phone": record.get("telephone"),
        "MainInvoicingContact_CellPhone": record.get("telephone"),
        "MainInvoicingContact_Email": record.get("company_email"),
        "SubFamilyId": db.get_customersubfamily_id_by_name(
            customer_group_name
        ),
        "IntracommunityVATNumber": record.get("vat_id"),
        "SIREN": record.get("siren")
    }

def sync_company_to_erp(**kwargs):
    try:
        logger.info("Starting sync for companies to SMB")
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_company_to_erp")
        if last_run_date:
            logger.info(f"Fetching companies modified since last successful run: {last_run_date}")
            companies = MagentoAPIClient.get_modified_companies_since(last_run_date)
        else:
            logger.info("No previous successful run found. Fetching all companies.")
            companies = MagentoAPIClient.get_all_companies()

        if not companies:
            logger.warning("No companies found")
            return

        logger.info(f"Found {len(companies)} companies to process")
        for company in companies:
            try:
                logger.info(f"Processing company: {company.Name}")
                SMB.sync_company(generate_customer_entry(company))
                logger.info(f"Company {company.Name} synced to SMB successfully")
            except Exception as e:
                logger.error(f"Error processing company {company.Name}: {e}")
    except Exception as e:
        logger.error(f"Error in sync_company_to_erp: {e}", exc_info=True)
        raise
    finally:
        store_successful_run_time(execution_date=datetime.utcnow(), **kwargs)
        logger.info("Completed sync for companies to SMB")