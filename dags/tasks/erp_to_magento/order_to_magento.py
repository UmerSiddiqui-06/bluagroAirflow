from core.erp_database_client import ERPDatabaseClient
from core.magento_api_client import MagentoAPIClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger


def sync_order_to_magento(**kwargs):
    try:
        logger.info("Starting sync of sales documents to Magento")

        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful DAG run: {last_run_date}")

        orders = ERPDatabaseClient.Order.get_all(last_run_date)

        if not orders:
            logger.warning("No sales documents for orders found")
            return

        logger.info(f"Found {len(orders)} sales documents for orders to process")

        success_count = 0
        failure_count = 0
        skipped_count = 0

        for order in orders:
            try:
                document_number = order["DocumentNumber"]
                logger.info(f"Processing Sales Order Document ID: {document_number}")

                lines = ERPDatabaseClient.SaleDocumentLine.get_by_document(order["Id"])

                items = []

                for line in lines:
                    line_type = line["LineType"]
                    nomenclature_level = line.get("NomenclatureLevel")

                    if line_type in [2, 10, 11, 12] or (line_type == 3 and nomenclature_level == '0'):
                        item_id = line["ItemId"]
                        quantity = line["Quantity"]
                        sku = ERPDatabaseClient.Item.get_sku_by_id(item_id)  # 🔁 Replace with actual lookup
                        if sku:
                            items.append({"sku": sku, "quantity": quantity})
                        else:
                            logger.warning(f"SKU not found for ItemId: {item_id}, skipping line")

                if not items:
                    logger.warning(f"No valid product SKUs found for Document ID {document_number}")
                    skipped_count += 1
                    continue

                customer_id = MagentoAPIClient.Customer.get_by_id_client_ebp(order["CustomerId"])["super_user_id"]
                if not customer_id:
                    logger.warning(f"Magento Customer ID not found for ERP CustomerId: {order['CustomerId']}")
                    skipped_count += 1
                    continue

                payload = {
                    "document_number": document_number,
                    "customer_id": customer_id,
                    "payment_method": "checkmo",  
                    "shipping_method_code": "classic",
                    "shipping_carrier_code": "dpd",
                    "items": items
                }

                MagentoAPIClient.Order.create(payload)
                logger.info(f"✅ Successfully synced order for Document ID {document_id}")
                success_count += 1

            except Exception as e:
                logger.error(f"❌ Failed to process Document ID {order.get('DocumentId')}: {str(e)}", exc_info=True)
                failure_count += 1
                continue

        logger.info(
            f"📦 Sales Document Sync Summary → Success: {success_count}, Skipped: {skipped_count}, Failed: {failure_count}"
        )

    except Exception as e:
        logger.error(f"🚨 Critical error in sync_order_to_magento: {str(e)}", exc_info=True)
        raise
