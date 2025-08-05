from core.smb_client_client_client_client_client import SMB
from utils.logger import logger
from utils.s3_client import S3
from core.magento_api_client import MagentoAPIClient

def sync_delivery_pdf_to_magento(**kwargs):
    try:
        logger.info("Fetching list of delivery PDF names...")
        delivery_names = SMBClient.Delivery.get_all()

        if not delivery_names:
            logger.warning("No delivery PDFs found.")
            return {"uploaded": 0, "skipped": 0, "failed": 0}

        logger.info(f"Found {len(delivery_names)} deliveries to process.")

        uploaded_count = 0
        skipped_count = 0
        failed_count = 0

        for name in delivery_names:
            try:
                logger.info(f"Checking S3 for delivery: {name}")
                if S3Client.Delivery.is_uploaded(name):
                    logger.info(f"{name} already exists on S3, means it was already uploaded to Magento. Skipping.")
                    skipped_count += 1
                    continue

                logger.info(f"Fetching content for {name}")
                content = SMBClient.Delivery.get_by_name(name)

                logger.info(f"Uploading {name} to S3Client...")
                url = S3Client.Delivery.upload_pdf(name, content)
                logger.info(f"✅ Uploaded to S3: {url}")

                SaleDocumentNumberForOrder = MagentoAPIClient.Delivery.extract_name_components(name)['SaleDocumentNumberForOrder']
                if not SaleDocumentNumberForOrder:
                    raise ValueError(f"Invalid filename format, can't extract document ID from: {name}")

                order_id = MagentoAPIClient.Order.get_by_id_document_edp(SaleDocumentNumberForOrder)["Id"]
                if not order_id:
                    raise ValueError(f"Magento order not found for SaleDocumentNumberForOrder: {SaleDocumentNumberForOrder}")

                MagentoAPIClient.Delivery.upload_pdf(order_id, url)
                logger.info(f"✅ Delivery uploaded to Magento for order_id {order_id}")

                uploaded_count += 1

            except Exception as e:
                failed_count += 1
                logger.error(f"❌ Failed to process {name}: {str(e)}", exc_info=True)
                continue

        logger.info(f"📦 Delivery Upload Summary → Uploaded: {uploaded_count}, Skipped: {skipped_count}, Failed: {failed_count}")
    except Exception as e:
        logger.error(f"🚨 Critical error in upload_missing_deliveries_to_s3: {str(e)}", exc_info=True)
        raise
