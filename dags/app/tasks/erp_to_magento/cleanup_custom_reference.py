from app.core.magento_api_client import MagentoAPIClient
def cleanup_custom_reference(erp_third_reference):
    id_client = MagentoAPIClient.Customer.get_by_id_contact_ebp(record["ThirdId"])
    if not id_client:
        MagentoAPIClient.CustomReference.delete(
            {
                "id_client": id_client["id"],
                "sku_produit": record["ItemId"],
            }
        )
        return "success"
    return "skipped"