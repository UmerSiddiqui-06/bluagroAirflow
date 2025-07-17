import pyodbc
import json
from decimal import Decimal
from utils.infer_gender import infer_gender
from utils.mssql_database import MSSQLDatabase
from magento_api_client_wrapper import Apiclient_wrapper 

# -------------------- ANSI Colors --------------------

YELLOW = "\033[93m"
CYAN = "\033[96m"
RED = "\033[91m"
BOLD = "\033[1m"
GREEN = "\033[92m"
RESET = "\033[0m"



# -------------------- Custom JSON Encoder --------------------

class CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


# -------------------- Print Customer Row with Colors --------------------

def print_customer_row(fields, row):
    print(f"\n{BOLD}{GREEN}--- Customer Row Fields ---{RESET}")
    for field, value in zip(fields, row):
        value = float(value) if isinstance(value, Decimal) else value
        color = CYAN if value is not None else RED
        print(f"{YELLOW}{field}:{RESET} {color}{value}{RESET}")
    print(f"{BOLD}{GREEN}--- End of Row ---{RESET}\n")


# -------------------- Payload Generator --------------------

def generate_magento_payloads_from_customer_row(row, client: Apiclient_wrapper):
    (
        Name,
        MainDeliveryContact_Email,
        MainInvoicingAddress_Address1,
        MainInvoicingAddress_Address2,
        MainInvoicingAddress_Address3,
        MainInvoicingAddress_Address4,
        MainInvoicingAddress_ZipCode,
        MainInvoicingAddress_City,
        MainInvoicingAddress_State,
        MainInvoicingAddress_CountryIsoCode,
        MainInvoicingContact_Phone,
        MainInvoicingContact_Email,
        SubFamilyId,
        IntracommunityVATNumber,
        SIREN,
        MainDeliveryAddress_Address1,
        MainDeliveryAddress_Address2,
        MainDeliveryAddress_Address3,
        MainDeliveryAddress_Address4,
        MainDeliveryAddress_ZipCode,
        MainDeliveryAddress_City,
        MainDeliveryAddress_CountryIsoCode,
        MainDeliveryAddress_State,
        MainDeliveryContact_Civility,
        MainDeliveryContact_FirstName,
        MainDeliveryContact_Name,
        MainDeliveryContact_Phone,
        MainDeliveryContact_CellPhone,
        MainDeliveryContact_Email_2,
        SettlementModeId,
        xx_Seuil_frais_de_port_gratuit_web,
    ) = row

    customer_id = client.contact_email_to_customer_id(MainDeliveryContact_Email)
    customer_group_id = client.CustomerSubFamily_caption_to_CustomerGroup_id(SubFamilyId)
    company_id = client.customer_siren_to_company_id(SIREN)
    gender_code = infer_gender(MainDeliveryContact_Civility)

    customer_payload = {
        "customer": {
            "email": MainDeliveryContact_Email,
            "firstname": MainDeliveryContact_FirstName,
            "lastname": MainDeliveryContact_Name,
            "prefix": MainDeliveryContact_Civility,
            "gender": gender_code,
            "custom_attributes": [
                {"attribute_code": "modalite_paiement", "value": str(SettlementModeId)},
                {"attribute_code": "franco_port", "value": float(xx_Seuil_frais_de_port_gratuit_web)}
            ]
        }
    }

    shipping_address_payload = {
        "address": {
            "customer_id": customer_id,
            "firstname": MainDeliveryContact_FirstName,
            "lastname": MainDeliveryContact_Name,
            "prefix": MainDeliveryContact_Civility,
            "telephone": MainDeliveryContact_Phone or MainDeliveryContact_CellPhone,
            "street": [
                MainDeliveryAddress_Address1,
                MainDeliveryAddress_Address2,
                MainDeliveryAddress_Address3,
                MainDeliveryAddress_Address4,
            ],
            "postcode": MainDeliveryAddress_ZipCode,
            "city": MainDeliveryAddress_City,
            "region": MainDeliveryAddress_State,
            "country_id": MainDeliveryAddress_CountryIsoCode,
            "email": MainDeliveryContact_Email,
            "company": Name,
            "vat_id": IntracommunityVATNumber,
            "default_shipping": True
        }
    }

    billing_address_payload = {
        "address": {
            "customer_id": customer_id,
            "firstname": MainDeliveryContact_FirstName,
            "lastname": MainDeliveryContact_Name,
            "prefix": MainDeliveryContact_Civility,
            "telephone": MainDeliveryContact_Phone or MainDeliveryContact_CellPhone,
            "street": [
                MainInvoicingAddress_Address1,
                MainInvoicingAddress_Address2,
                MainInvoicingAddress_Address3,
                MainInvoicingAddress_Address4,
            ],
            "postcode": MainInvoicingAddress_ZipCode,
            "city": MainInvoicingAddress_City,
            "region": MainInvoicingAddress_State,
            "country_id": MainInvoicingAddress_CountryIsoCode,
            "email": MainDeliveryContact_Email,
            "company": Name,
            "vat_id": IntracommunityVATNumber,
            "default_billing": True
        }
    }

    company_payload = {
        "company_name": Name,
        "legal_name": Name,
        "super_user_id": customer_id,
        "company_email": MainInvoicingContact_Email,
        "telephone": MainInvoicingContact_Phone,
        "vat_id": IntracommunityVATNumber,
        "customer_group_id": customer_group_id,
        "street": [
            MainInvoicingAddress_Address1,
            MainInvoicingAddress_Address2,
            MainInvoicingAddress_Address3,
            MainInvoicingAddress_Address4,
        ],
        "postcode": MainInvoicingAddress_ZipCode,
        "city": MainInvoicingAddress_City,
        "country_id": MainInvoicingAddress_CountryIsoCode,
        "extension_attributes": {
            "amcompany_custom_attributes": {
                "_1747233074347_347": SIREN
            }
        }
    }

    return {
        "customer": customer_payload,
        "shipping_address": shipping_address_payload,
        "billing_address": billing_address_payload,
        "company": company_payload
    }


# -------------------- Main Execution --------------------

if __name__ == "__main__":
    db = MSSQLDatabase(
        server="51.79.254.194",
        port=1433,
        database="2020_0895452f-b7c1-4c00-a316-c6a6d0ea4bf4",
        username="sa",
        password="Admin@123"
    )

    client = Apiclient_wrapper()

    try:
        db.connect()
        row = db.get_one_customer_row()
        if row:
            print_customer_row(db.customer_fields, row)
            payloads = generate_magento_payloads_from_customer_row(row, client)
            print(f"{BOLD}{GREEN}--- Magento Payloads ---{RESET}")
            print(json.dumps(payloads, indent=2, cls=CustomEncoder))
        else:
            print(f"{RED}No customer data found.{RESET}")
    finally:
        db.disconnect()
