from smb import SMB
from utils.logger import logger
from utils.s3_client import S3
from core.magento_api_client import MagentoAPIClient

def extract_document_id_from_filename(name):
    # Assumes filename format: CL00730-QT00123.pdf
    return name.split("-")[1] if "-" in name else None

def sync_quote_pdf_to_magento(**kwargs):
    try:
        logger.info("Fetching list of quote PDF names...")
        quote_names = SMB.Qoute.get_all()

        if not quote_names:
            logger.warning("No quote PDFs found.")
            return {"uploaded": 0, "skipped": 0, "failed": 0}

        logger.info(f"Found {len(quote_names)} quotes to process.")

        uploaded_count = 0
        skipped_count = 0
        failed_count = 0

        for name in quote_names:
            try:
                logger.info(f"Checking S3 for quote: {name}")
                if S3.is_uploaded(name):
                    logger.info(f"{name} already exists on S3. Skipping.")
                    skipped_count += 1
                    continue

                logger.info(f"Fetching content for {name}")
                content = SMB.Qoute.get_by_name(name)

                logger.info(f"Uploading {name} to S3...")
                url = S3.upload_pdf(name, content)
                logger.info(f"✅ Uploaded to S3: {url}")

                document_id = extract_document_id_from_filename(name)
                if not document_id:
                    raise ValueError(f"Invalid filename format, can't extract document ID from: {name}")

                order_id = MagentoAPIClient.Order.get_by_id_document_edp(document_id)['Id']               #TODO : might need to change to Quote
                if not order_id:
                    raise ValueError(f"Magento order not found for document_id: {document_id}")

                MagentoAPIClient.Qoute.upload_pdf(order_id, url)
                logger.info(f"✅ Quote uploaded to Magento for order_id {order_id}")

                uploaded_count += 1

            except Exception as e:
                failed_count += 1
                logger.error(f"❌ Failed to process {name}: {str(e)}", exc_info=True)
                continue

        logger.info(f"📝 Quote Upload Summary → Uploaded: {uploaded_count}, Skipped: {skipped_count}, Failed: {failed_count}")
        return {"uploaded": uploaded_count, "skipped": skipped_count, "failed": failed_count}

    except Exception as e:
        logger.error(f"🚨 Critical error in upload_missing_quotes_to_s3: {str(e)}", exc_info=True)
        raise
