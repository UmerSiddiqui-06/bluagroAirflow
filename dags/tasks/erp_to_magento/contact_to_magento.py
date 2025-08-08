from core.magento_api_client import MagentoAPIClient
from core.erp_database_client import ERPDatabaseClient
from utils.dag_run_time import get_last_dag_run_successful_date
from utils.logger import logger
from core.core_utils.field_extractors import extract_custom_attribute_value
from utils.list_utils import remove_none

def generate_customer_payload(record):
    customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"]) or {}

    # Prepare the list, only add attributes if value is not None
    custom_attributes = []

    modalite_paiement = customer.get("modalite_paiement")
    if modalite_paiement is not None:
        custom_attributes.append({"attribute_code": "modalite_paiement","value": str(modalite_paiement)})

    franco_port = customer.get("xx_Seuil_frais_de_port_gratuit_web")
    if franco_port is not None:
        custom_attributes.append({"attribute_code": "franco_port","value": str(franco_port)})

    # This one is always included (assuming record["Id"] always exists)
    custom_attributes.append({"attribute_code": "id_contact_ebp","value": str(record["Id"])})

    return {
        "email": record["ContactFields_Email"],
        "firstname": record["ContactFields_FirstName"],
        "lastname": record["ContactFields_Name"],
        "prefix": record.get("ContactFields_Civility"),
        "gender": infer_gender(record.get("ContactFields_Civility")),
        "custom_attributes": custom_attributes,
    }

  
def generate_shipping_address_payload(record):
    street = remove_none([
        record.get("AddressFields_Address1"),
        record.get("AddressFields_Address2"),
        record.get("AddressFields_Address3"),
        record.get("AddressFields_Address4"),
    ])

    erp_customer = ERPDatabaseClient.Customer.get_by_id(record["AssociatedCustomerId"]) or {}

    custom_attributes = []
    email_contact = record.get("ContactFields_Email")
    if email_contact is not None:
        custom_attributes.append({
            "attribute_code": "email_contact",
            "value": email_contact
        })

    payload = {
        "customer_id": MagentoAPIClient.Customer.get_by_id_contact_edp(record["Id"])['id'],
        "firstname": record.get("ContactFields_FirstName"),
        "lastname": record.get("ContactFields_Name"),
        "prefix": record.get("ContactFields_Civility"),
        "telephone": record.get("ContactFields_Phone") or record.get("ContactFields_CellPhone"),
        "street": street,
        "postcode": record.get("AddressFields_ZipCode"),
        "city": record.get("AddressFields_City"),
        "region": {
            "region": record.get("AddressFields_State")
        },
        "country_id": record.get("AddressFields_CountryIsoCode"),
        "custom_attributes": custom_attributes,
        "company": erp_customer.get("Name"),
        "vat_id": erp_customer.get("IntracommunityVATNumber"),
        "default_shipping": True
    }
    return payload


def generate_billing_address_payload(record):
    return {
        "customer_id": ERPDatabaseClient.Customer.get_by_id_contact_edp(record["Id"])['id'],
        "firstname": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingContact_FirstName"],
        "lastname": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingContact_Name"],
        "prefix": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingContact_Civility"],
        "telephone": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingContact_Phone"] or ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingContact_CellPhone"],
        "street": [
            ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingAddress_Address1"],
            ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingAddress_Address2"],
            ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingAddress_Address3"],
            ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingAddress_Address4"],
        ],
        "postcode": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingAddress_ZipCode"],
        "city": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingAddress_City"],
        "region": {
            "region": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingAddress_State"]
        },
        "country_id": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingAddress_CountryIsoCode"],
        "custom_attributes": [
            {
                "attribute_code": "email_contact",
                "value": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["MainInvoicingContact_Email"]
            }
        ],
        "company": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["Name"],
        "vat_id": ERPDatabaseBase.Customer.get_by_id(record["AssociatedCustomerId"])["IntracommunityVATNumber"],
        "default_billing": True
    }
def send_customer_payload(payload):
    status = MagentoAPIClient.check_payload_status('customer', payload)
    if status == -1:
        logger.info("Creating customer...")
        MagentoAPIClient.Customer.create(payload)
        logger.info("Customer created successfully")
    elif status == 1:
        logger.info("Updating customer...")
        MagentoAPIClient.Customer.update(payload)
        logger.info("Customer updated successfully")

def send_address_payload(payload):
    status = MagentoAPIClient.check_payload_status("address", payload)
    if status == -1:
        logger.info(f"Creating address...")
        MagentoAPIClient.Address.create(payload)
        logger.info(f"Address created successfully")
    elif status == 1:
        logger.info(f"Updating address...")
        MagentoAPIClient.Address.update(payload)
        logger.info(f"Address updated successfully")
def sync_contact_to_magento(**kwargs):
    try:
        logger.info("DB connected successfully")

        dag_id = kwargs['dag'].dag_id
        last_run_date = get_last_dag_run_successful_date(dag_id)
        logger.info(f"Last successful run date: {last_run_date} in sync_contact_to_magento")

        logger.info("Fetching contacts...")
        rows = ERPDatabaseClient.Contact.get_all(last_run_date, 1)

        success_count = 0
        failure_count = 0

        if not rows:
            logger.info("No new contacts to sync")
        else:
            logger.info(f"Found {len(rows)} contacts to process")
            for record in rows:
                try:
                    if record["IsWebContact"] == 0 and record["IsMainDelivery"] == 0:
                        logger.info(f"Skipping contact {record['Id']} as its syncing is disabled")
                        continue
                    
                    logger.info(f"Processing contact {record['Id']}")
                    send_customer_payload(
                        generate_customer_payload(record)
                        )
                    logger.info(f"Contact {record['Id']} processed successfully")

                    logger.info(f"Processing billing address for contact {record['Id']}")
                    billing_address_payload = generate_billing_address_payload(record)
                    if ERPDatabaseClient.Customer.get(record["AssociatedCustomerId"])["UseInvoicingAddressAsDeliveryAddress"]:
                        billing_address_payload['default_shipping'] = True
                        send_address_payload(
                            billing_address_payload
                            )
                        logger.info(f"Billing address for contact {record['Id']} processed successfully and shipping address set to billing address")
                        success_count += 1
                        continue

                    send_address_payload(
                        billing_address_payload
                        )
                    logger.info(f"Billing address for contact {record['Id']} processed successfully")

                    logger.info(f"Processing shipping address for contact {record['Id']}")
                    send_address_payload(
                        generate_shipping_address_payload(record)
                        )
                    logger.info(f"Shipping address for contact {record['Id']} processed successfully")

                    success_count += 1

                except Exception as e:
                    failure_count += 1
                    logger.error(f"Failed to process contact {record['Id']}: {str(e)}", exc_info=True)
                    continue

        logger.info(f"✅ Sync completed: {success_count} successful, {failure_count} failed")

        # --- Cleanup of stale Magento customers ---
        logger.info("Starting cleanup of stale Magento customers...")
        try:
            magento_customers = MagentoAPIClient.Customer.get_all()
        except Exception as e:
            logger.error(f"Failed to fetch Magento customers: {str(e)}", exc_info=True)
            raise

        for customer in magento_customers:
            try:
                id_contact_ebp = extract_custom_attribute_value(customer.get("custom_attributes", []), "id_contact_ebp")

                if not id_contact_ebp:
                    logger.warning(f"Skipping Magento customer ID {customer['id']} due to missing id_contact_ebp")
                    continue

                erp_contact = None
                try:
                    erp_contact = ERPDatabaseClient.Contact.get_by_id(id_contact_ebp)
                except Exception as e:
                    logger.error(f"Failed to fetch ERP contact {id_contact_ebp}: {str(e)}", exc_info=True)
                    continue

                if not erp_contact or not erp_contact["IsWebContact"]:
                    logger.info(f"Deleting Magento customer ID {customer['id']} — ERP contact {id_contact_ebp} not found or has IsWebContact=False")
                    try:
                        MagentoAPIClient.Customer.delete(customer["id"])
                        logger.info(f"Deleted Magento customer ID {customer['id']}")
                    except Exception as e:
                        logger.error(f"Failed to delete Magento customer ID {customer['id']}: {str(e)}", exc_info=True)
                    continue

            except Exception as e:
                logger.error(f"Error while processing Magento customer ID {customer.get('id', 'UNKNOWN')}: {str(e)}", exc_info=True)

        logger.info("Magento customer cleanup completed")

    except Exception as e:
        logger.error(f"Error during contact sync: {str(e)}", exc_info=True)
        raise

    logger.info("Contact sync task fully completed")
