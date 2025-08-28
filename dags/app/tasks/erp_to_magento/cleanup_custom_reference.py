from app.core.magento_api_client import MagentoAPIClient
def cleanup_custom_reference(erp_third_reference):
    id_client = MagentoAPIClient.Customer.get_by_id_contact_ebp(erp_third_reference["ThirdId"])
    if not id_client:
        MagentoAPIClient.CustomReference.delete(
            {
                "id_client": id_client["id"],
                "sku_produit": erp_third_reference["ItemId"],
            }
        )
        return "success"
    return "skipped"