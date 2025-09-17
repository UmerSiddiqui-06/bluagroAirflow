from app.core.magento_api_client import MagentoAPIClient
from app.core.erp_database_client import ERPDatabaseClient
from app.core.smb_client import SMBClient
from app.utils.dag_run_time import get_last_dag_run_successful_date
from app.utils.logger import logger
from app.core.core_utils.field_extractors import extract_default_shipping_address, extract_amcompany_custom_attribute_value_from_customer, extract_custom_attribute_value, extract_default_billing_address

def generate_shipping_address_entry(address_data, customer_id):
    """Generate address entry for separate address sync"""
    
    # Extract id_adresse_ebp from address custom attributes
    id_adresse_ebp = extract_custom_attribute_value(address_data.get("custom_attributes", []), "id_adresse_ebp")
    
    address_entry = {
        "Id": id_adresse_ebp,
        "AddressFields_Address1": (address_data.get("street", []) + [None]*4)[0],
        "AddressFields_Address2": (address_data.get("street", []) + [None]*4)[1],
        "AddressFields_Address3": (address_data.get("street", []) + [None]*4)[2],
        "AddressFields_Address4": (address_data.get("street", []) + [None]*4)[3],
        "AddressFields_ZipCode": address_data.get("postcode", None),
        "AddressFields_City": address_data.get("city", None),
        "AddressFields_State": address_data.get("region", {}).get("region"),
        "AddressFields_CountryIsoCode": address_data.get("country_id", None),
        "IsMainDelivery": True,
    }
    
    return address_entry

def generate_customer_payload(record):
    """Generate customer payload for SMB when id_contact_ebp is not set"""
    shipping_address = extract_default_shipping_address(record["addresses"])
    billing_address = extract_default_billing_address(record["addresses"])

    # --- Delivery Address (Shipping) ---
    delivery1 = (shipping_address.get("street", []) + [None]*4)[0] if shipping_address else None
    delivery2 = (shipping_address.get("street", []) + [None]*4)[1] if shipping_address else None
    delivery3 = (shipping_address.get("street", []) + [None]*4)[2] if shipping_address else None
    delivery4 = (shipping_address.get("street", []) + [None]*4)[3] if shipping_address else None
    delivery_zip = shipping_address.get("postcode") if shipping_address else None
    delivery_city = shipping_address.get("city") if shipping_address else None
    delivery_state = shipping_address.get("region", {}).get("region") if shipping_address else None
    delivery_country = shipping_address.get("country_id") if shipping_address else None

    delivery_phone = shipping_address.get("telephone") if shipping_address else None
    delivery_cell = extract_custom_attribute_value(
        shipping_address.get("custom_attributes", []), "telephone_mobile"
    ) if shipping_address else None
    delivery_email = extract_custom_attribute_value(
        shipping_address.get("custom_attributes", []), "email_contact"
    ) if shipping_address else record.get("email", None)

    # --- Invoicing Address (Billing) ---
    invoice1 = (billing_address.get("street", []) + [None]*4)[0] if billing_address else None
    invoice2 = (billing_address.get("street", []) + [None]*4)[1] if billing_address else None
    invoice3 = (billing_address.get("street", []) + [None]*4)[2] if billing_address else None
    invoice4 = (billing_address.get("street", []) + [None]*4)[3] if billing_address else None
    invoice_zip = billing_address.get("postcode") if billing_address else None
    invoice_city = billing_address.get("city") if billing_address else None
    invoice_state = billing_address.get("region", {}).get("region") if billing_address else None
    invoice_country = billing_address.get("country_id") if billing_address else None

    invoice_phone = billing_address.get("telephone") if billing_address else None
    invoice_cell = extract_custom_attribute_value(
        billing_address.get("custom_attributes", []), "telephone_mobile"
    ) if billing_address else None
    invoice_email = extract_custom_attribute_value(
        billing_address.get("custom_attributes", []), "email_contact"
    ) if billing_address else record.get("email", None)

    # Get mapping for modalite_paiement
    value_to_label, _ = MagentoAPIClient.CustomerAttributes.get_all_modalite_paiement()
    modalite_paiement_value = extract_custom_attribute_value(record.get("custom_attributes", []), "modalite_paiement")
    modalite_paiement_label = None
    if modalite_paiement_value:
        modalite_paiement_label = value_to_label.get(modalite_paiement_value)

    id_customer_ebp = extract_custom_attribute_value(record["custom_attributes"], "id_contact_ebp")

    customer_payload = {
        "Id": id_customer_ebp if id_customer_ebp else None,
        "Civility": record.get("prefix", None),
        "Name": "|".join(filter(None, [
            record.get("firstname", None),
            record.get("lastname", None),
        ])),

        # Invoicing Address
        "MainInvoicingAddress_Address1": invoice1,
        "MainInvoicingAddress_Address2": invoice2,
        "MainInvoicingAddress_Address3": invoice3,
        "MainInvoicingAddress_Address4": invoice4,
        "MainInvoicingAddress_ZipCode": invoice_zip,
        "MainInvoicingAddress_City": invoice_city,
        "MainInvoicingAddress_State": invoice_state,
        "MainInvoicingAddress_CountryIsoCode": invoice_country,

        # Invoicing Contact
        "MainInvoicingContact_Civility": billing_address.get("prefix") if billing_address else None,
        "MainInvoicingContact_Name": billing_address.get("lastname") if billing_address else None,
        "MainInvoicingContact_FirstName": billing_address.get("firstname") if billing_address else None,
        "MainInvoicingContact_Phone": invoice_phone,
        "MainInvoicingContact_CellPhone": invoice_cell,
        "MainInvoicingContact_Email": invoice_email,

        # Delivery Address
        "MainDeliveryAddress_Address1": delivery1,
        "MainDeliveryAddress_Address2": delivery2,
        "MainDeliveryAddress_Address3": delivery3,
        "MainDeliveryAddress_Address4": delivery4,
        "MainDeliveryAddress_ZipCode": delivery_zip,
        "MainDeliveryAddress_City": delivery_city,
        "MainDeliveryAddress_State": delivery_state,
        "MainDeliveryAddress_CountryIsoCode": delivery_country,

        # Delivery Contact
        "MainDeliveryContact_Civility": shipping_address.get("prefix") if shipping_address else None,
        "MainDeliveryContact_Name": shipping_address.get("lastname") if shipping_address else None,
        "MainDeliveryContact_FirstName": shipping_address.get("firstname") if shipping_address else None,
        "MainDeliveryContact_Phone": delivery_phone,
        "MainDeliveryContact_CellPhone": delivery_cell,
        "MainDeliveryContact_Email": delivery_email,

        # Company & Legal
        "IntracommunityVATNumber": billing_address.get("vat_id") if billing_address else None,
        "SettlementModeId": modalite_paiement_label,

        # Id of magento customer
        "xx_id_customer_magento": record.get("id"),
    }
    return customer_payload

def generate_contact_entry(record):
    company_id_of_customer = extract_amcompany_custom_attribute_value_from_customer(record, "company_id")
    super_user_of_company = None
    if company_id_of_customer:
        try:
            super_user_of_company = MagentoAPIClient.Company.get_by_id(company_id_of_customer)["super_user_id"]
        except Exception:
            pass  
    id_contact_ebp = extract_custom_attribute_value(record["custom_attributes"], "id_contact_ebp")
    shipping = extract_default_shipping_address(record["addresses"])
    billing = extract_default_billing_address(record["addresses"])

    # Base contact entry without address fields
    contact_entry = {
        "Id": id_contact_ebp if id_contact_ebp else None,
        "ContactFields_Civility": record.get("prefix", None),
        "ContactFields_Name": record.get("lastname", None),
        "ContactFields_FirstName": record.get("firstname", None),
        "ContactFields_Email": record.get("email", None),
        "IsMainDelivery": record['id'] == super_user_of_company,
    }  
    sync_shipping = True
    if shipping and billing:
        if billing.get("id") == shipping.get("id"):
            sync_shipping = False

    # Check if shipping address has id_adresse_ebp
    id_adresse_ebp = False
    if shipping:
        id_adresse_ebp = extract_custom_attribute_value(shipping.get("custom_attributes", []), "id_adresse_ebp")

    # Only sync shipping address to contact if:
    # 1. We should sync shipping (not same as billing)
    # 2. Shipping address doesn't have id_adresse_ebp (otherwise it will be synced separately)
    if sync_shipping and shipping and not id_adresse_ebp:
        contact_entry.update({
            "AddressFields_Address1": (shipping.get("street", []) + [None]*4)[0],
            "AddressFields_Address2": (shipping.get("street", []) + [None]*4)[1],
            "AddressFields_Address3": (shipping.get("street", []) + [None]*4)[2],
            "AddressFields_Address4": (shipping.get("street", []) + [None]*4)[3],
            "AddressFields_ZipCode": shipping.get("postcode", None),
            "AddressFields_City": shipping.get("city", None),
            "AddressFields_State": shipping.get("region", {}).get("region"),
            "AddressFields_CountryIsoCode": shipping.get("country_id", None),
            "ContactFields_CellPhone": shipping.get("telephone", None),
            "ContactFields_Phone": shipping.get("telephone", None),
        })
    else:
        # Add all address fields with None values
        contact_entry.update({
            "AddressFields_Address1": None,
            "AddressFields_Address2": None,
            "AddressFields_Address3": None,
            "AddressFields_Address4": None,
            "AddressFields_ZipCode": None,
            "AddressFields_City": None,
            "AddressFields_State": None,
            "AddressFields_CountryIsoCode": None,
            "ContactFields_CellPhone": None,
            "ContactFields_Phone": None,
        })

    return contact_entry

def sync_customer_to_erp(**kwargs):
    try:
        logger.info("#################################################################################################")
        logger.info("--------------------------------Starting customer sync to SMB------------------------------------")
        logger.info("#################################################################################################")
        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)

        logger.info(f"Last successful run date: {last_run_date} in sync_customer_to_erp")
        customers = MagentoAPIClient.Customer.get_all(last_run_date)

        for customer in customers:
            try:
                logger.info(f"=================================================================================================")
                logger.info(f"🚀 Processing customer {customer['id']}")
                customer_id = customer["id"]
                
                shipping = extract_default_shipping_address(customer["addresses"])
                billing = extract_default_billing_address(customer["addresses"])
                
                # Check if customer has a company association
                company_id_of_customer = customer.get("extension_attributes", {}).get("amcompany_attributes", {}).get("company_id", None)
                
                # DECISION LOGIC: If customer doesn't have a company, create customer, otherwise create contact
                if not company_id_of_customer:
                    logger.info(f"🏢 No company association found, generating customer payload for customer {customer_id}")
                    customer_payload = generate_customer_payload(customer)
                    customer_result = SMBClient.Customer.sync(customer_payload)
                    logger.info(f"✅ Successfully {customer_result} customer for customer {customer_id}")
                else:
                    logger.info(f"👥 Company association found (company_id: {company_id_of_customer}), generating contact for customer {customer_id}")
                    # Sync contact
                    contact_result = SMBClient.Contact.sync(generate_contact_entry(customer))
                    logger.info(f"✅ Successfully {contact_result} contact for customer {customer_id}")
                    
                    # Sync shipping address if it has id_adresse_ebp
                    sync_shipping = True
                    id_adresse_ebp = None
                    if shipping:
                        id_adresse_ebp = extract_custom_attribute_value(shipping.get("custom_attributes", []), "id_adresse_ebp")
                    
                    if (
                        not shipping
                        or (billing and shipping.get("id") == billing.get("id"))
                        or not id_adresse_ebp
                    ):
                        sync_shipping = False

                    # Sync shipping address
                    if sync_shipping:
                        address_entry = generate_shipping_address_entry(shipping, customer_id)
                        try:
                            address_result = SMBClient.Address.sync(address_entry)
                            logger.info(f"✅ Successfully {address_result} shipping address for customer {customer_id}")
                        except Exception as e:
                            logger.info(f"ℹ️  No separate address sync needed for customer {customer_id} (no id_adresse_ebp)")
                            raise Exception()
                                
                logger.info(f"=================================================================================================")
            except Exception:
                logger.error(f"❌ Error processing customer {customer['id']}", exc_info=True)
                raise

    except Exception:
        logger.error(f"❌ Customer sync failed")
        raise

    logger.info("#################################################################################################")
    logger.info("-------------------------------Finished customer sync to SMB-------------------------------------")
    logger.info("#################################################################################################")