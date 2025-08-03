from core.erp_database_client import ERPDatabaseClient
from core.magento_api_client import MagentoAPIClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger


def sync_sales_documents_to_magento(**kwargs):
    try:
        logger.info("Starting sync of sales documents to Magento")

        # Get DAG ID and last successful run time
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful DAG run: {last_run_date}")

        # Fetch all sale documents
        documents = ERPDatabaseClient.SaleDocument.get_all(last_run_date)

        if not documents:
            logger.warning("No sales documents found")
            return

        logger.info(f"Found {len(documents)} sales documents to process")

        success_count = 0
        failure_count = 0
        skipped_count = 0

        for document in documents:
            doc_type = document["DocumentType"]
            document_id = document["DocumentId"]

            if doc_type == 8:
                try:
                    logger.info(f"Processing Sales Order Document ID: {document_id}")

                    lines = ERPDatabaseClient.SaleDocumentLine.get_by_document(document["Id"])

                    product_ids = []
                    quantities = []

                    for line in lines:
                        line_type = line["LineType"]
                        nomenclature_level = line.get("NomenclatureLevel")

                        if line_type in [2, 10, 11, 12] or (line_type == 3 and nomenclature_level == '0'):
                            product_ids.append(line["ItemId"])
                            quantities.append(line["Quantity"])

                    if not product_ids:
                        logger.warning(f"No valid product lines found for Document ID {document_id}")
                        skipped_count += 1
                        continue

                    # Call Magento Order API
                    MagentoAPIClient.Order.create(document_id, product_ids, quantities)
                    logger.info(f"✅ Successfully synced order for Document ID {document_id}")
                    success_count += 1

                except Exception as e:
                    logger.error(f"❌ Failed to process Document ID {document_id}: {str(e)}", exc_info=True)
                    failure_count += 1
                    continue

            elif doc_type == 1:
                logger.info(f"Skipping Quote Document ID {document_id}")
                pass
            elif doc_type == 2:
                logger.info(f"Skipping Invoice Document ID {document_id}")
                pass
            elif doc_type == 3:
                logger.info(f"Skipping Credit Note Document ID {document_id}")
                pass
            elif doc_type == 6:
                logger.info(f"Skipping Delivery Note Document ID {document_id}")
                pass
            elif doc_type == 7:
                logger.info(f"Skipping Return Voucher Document ID {document_id}")
                pass
            else:
                logger.info(f"Skipping unknown DocumentType {doc_type} for Document ID {document_id}")
                pass

            skipped_count += 1

        logger.info(
            f"📦 Sales Document Sync Summary → Success: {success_count}, Skipped: {skipped_count}, Failed: {failure_count}"
        )
        return {"success": success_count, "skipped": skipped_count, "failed": failure_count}

    except Exception as e:
        logger.error(f"🚨 Critical error in sync_sales_documents_to_magento: {str(e)}", exc_info=True)
        raise
