import json
from decimal import Decimal
from collections import namedtuple
from utils.infer_gender import infer_gender
from utils.mssql_database import MSSQLDatabase
from magento_api_client_wrapper import Apiclient_wrapper 
from magento_api_client import MagentoApiClient
from magento_api_helper import MagentoAPIHelper

# -------------------- ANSI Colors --------------------
YELLOW = "\033[93m"
CYAN = "\033[96m"
RED = "\033[91m"
BOLD = "\033[1m"
GREEN = "\033[92m"
RESET = "\033[0m"

# -------------------- Data Structure --------------------
CustomerRecord = namedtuple('CustomerRecord', [
    'Name', 
    'MainDeliveryContact_Email',
    'MainInvoicingAddress_Address1',
    'MainInvoicingAddress_Address2',
    'MainInvoicingAddress_Address3',
    'MainInvoicingAddress_Address4',
    'MainInvoicingAddress_ZipCode',
    'MainInvoicingAddress_City',
    'MainInvoicingAddress_State',
    'MainInvoicingAddress_CountryIsoCode',
    'MainInvoicingContact_Phone',
    'MainInvoicingContact_Email',
    'SubFamilyId',
    'IntracommunityVATNumber',
    'SIREN',
    'MainDeliveryAddress_Address1',
    'MainDeliveryAddress_Address2',
    'MainDeliveryAddress_Address3',
    'MainDeliveryAddress_Address4',
    'MainDeliveryAddress_ZipCode',
    'MainDeliveryAddress_City',
    'MainDeliveryAddress_CountryIsoCode',
    'MainDeliveryAddress_State',
    'MainDeliveryContact_Civility',
    'MainDeliveryContact_FirstName',
    'MainDeliveryContact_Name',
    'MainDeliveryContact_Phone',
    'MainDeliveryContact_CellPhone',
    'MainDeliveryContact_Email_2',
    'SettlementModeId',
    'xx_Seuil_frais_de_port_gratuit_web'
])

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

# -------------------- Payload Generators --------------------
def generate_customer_payload(record):
    gender_code = infer_gender(record.MainDeliveryContact_Civility)
    
    return {
        "customer": {
            "email": record.MainDeliveryContact_Email,
            "firstname": record.MainDeliveryContact_FirstName,
            "lastname": record.MainDeliveryContact_Name,
            "prefix": record.MainDeliveryContact_Civility,
            "gender": gender_code,
            "custom_attributes": [
                {"attribute_code": "modalite_paiement", "value": str(record.SettlementModeId)},
                {"attribute_code": "franco_port", "value": float(record.xx_Seuil_frais_de_port_gratuit_web)}
            ]
        }
    }

def generate_shipping_address_payload(record):
    customer_id = MagentoAPIHelper.contact_email_to_customer_id(record.MainDeliveryContact_Email)
    if not customer_id:
        raise ValueError(f"Customer ID not found for email: {record.MainDeliveryContact_Email}")
    
    return {
        "address": {
            "customer_id": customer_id,
            "firstname": record.MainDeliveryContact_FirstName,
            "lastname": record.MainDeliveryContact_Name,
            "prefix": record.MainDeliveryContact_Civility,
            "telephone": record.MainDeliveryContact_Phone or record.MainDeliveryContact_CellPhone,
            "street": [
                record.MainDeliveryAddress_Address1,
                record.MainDeliveryAddress_Address2,
                record.MainDeliveryAddress_Address3,
                record.MainDeliveryAddress_Address4,
            ],
            "postcode": record.MainDeliveryAddress_ZipCode,
            "city": record.MainDeliveryAddress_City,
            "region": record.MainDeliveryAddress_State,
            "country_id": record.MainDeliveryAddress_CountryIsoCode,
            "email": record.MainDeliveryContact_Email,
            "company": record.Name,
            "vat_id": record.IntracommunityVATNumber,
            "default_shipping": True
        }
    }

def generate_billing_address_payload(record):
    customer_id = MagentoAPIHelper.contact_email_to_customer_id(record.MainDeliveryContact_Email)
    if not customer_id:
        raise ValueError(f"Customer ID not found for email: {record.MainDeliveryContact_Email}")
    
    return {
        "address": {
            "customer_id": customer_id,
            "firstname": record.MainDeliveryContact_FirstName,
            "lastname": record.MainDeliveryContact_Name,
            "prefix": record.MainDeliveryContact_Civility,
            "telephone": record.MainDeliveryContact_Phone or record.MainDeliveryContact_CellPhone,
            "street": [
                record.MainInvoicingAddress_Address1,
                record.MainInvoicingAddress_Address2,
                record.MainInvoicingAddress_Address3,
                record.MainInvoicingAddress_Address4,
            ],
            "postcode": record.MainInvoicingAddress_ZipCode,
            "city": record.MainInvoicingAddress_City,
            "region": record.MainInvoicingAddress_State,
            "country_id": record.MainInvoicingAddress_CountryIsoCode,
            "email": record.MainDeliveryContact_Email,
            "company": record.Name,
            "vat_id": record.IntracommunityVATNumber,
            "default_billing": True
        }
    }

def generate_company_payload(record):
    customer_id = MagentoAPIHelper.contact_email_to_customer_id(record.MainDeliveryContact_Email)
    if not customer_id:
        raise ValueError(f"Customer ID not found for email: {record.MainDeliveryContact_Email}")
    
    customer_group_id = MagentoAPIHelper.CustomerSubFamily_caption_to_CustomerGroup_id(record.SubFamilyId)
    if not customer_group_id:
        raise ValueError(f"Customer group ID not found for SubFamilyId: {record.SubFamilyId}")
    
    return {
        "company_name": record.Name,
        "legal_name": record.Name,
        "super_user_id": customer_id,
        "company_email": record.MainInvoicingContact_Email,
        "telephone": record.MainInvoicingContact_Phone,
        "vat_id": record.IntracommunityVATNumber,
        "customer_group_id": customer_group_id,
        "street": [
            record.MainInvoicingAddress_Address1,
            record.MainInvoicingAddress_Address2,
            record.MainInvoicingAddress_Address3,
            record.MainInvoicingAddress_Address4,
        ],
        "postcode": record.MainInvoicingAddress_ZipCode,
        "city": record.MainInvoicingAddress_City,
        "country_id": record.MainInvoicingAddress_CountryIsoCode,
        "extension_attributes": {
            "amcompany_custom_attributes": {
                "_1747233074347_347": record.SIREN
            }
        }
    }

# -------------------- Enhanced Sending Functions --------------------
def send_customer_payload(payload):
    """Send customer data to Magento using create or update based on payload status"""
    print(f"{BOLD}{GREEN}Processing customer payload...{RESET}")
    print(json.dumps(payload, indent=2, cls=CustomEncoder))
    
    try:
        status = MagentoAPIHelper.check_payload_status('customer', payload)
        customer_email = payload['customer']['email']
        
        if status == -1:
            print(f"{CYAN}Creating new customer...{RESET}")
            Apiclient_wrapper.create_customer(payload)
        elif status == 1:
            print(f"{CYAN}Updating existing customer...{RESET}")
            Apiclient_wrapper.update_customer(payload)
        else:
            print(f"{YELLOW}Customer payload requires no action, skipping...{RESET}")
    
    except Exception as e:
        print(f"{RED}Error processing customer payload: {e}{RESET}")

def send_address_payload(payload, address_type="shipping"):
    """Send address data to Magento using create or update based on payload status"""
    print(f"{BOLD}{GREEN}Processing {address_type} address payload...{RESET}")
    print(json.dumps(payload, indent=2, cls=CustomEncoder))
    
    try:
        status = MagentoAPIHelper.check_payload_status('address', payload)
        customer_email = payload['address']['email']
        default_type = "default_shipping" if address_type == "shipping" else "default_billing"
        
        if status == -1:
            print(f"{CYAN}Creating new {address_type} address...{RESET}")
            Apiclient_wrapper.create_customer_address(payload)
        elif status == 1:
            print(f"{CYAN}Updating existing {address_type} address...{RESET}")
            Apiclient_wrapper.update_customer_address(payload)
        else:
            print(f"{YELLOW}{address_type.capitalize()} address payload requires no action, skipping...{RESET}")
    
    except Exception as e:
        print(f"{RED}Error processing {address_type} address payload: {e}{RESET}")

def send_company_payload(payload):
    """Send company data to Magento using create or update based on payload status"""
    print(f"{BOLD}{GREEN}Processing company payload...{RESET}")
    print(json.dumps(payload, indent=2, cls=CustomEncoder))
    
    try:
        status = MagentoAPIHelper.check_payload_status('company', payload)
        siren = payload.get('extension_attributes', {}).get('amcompany_custom_attributes', {}).get('_1747233074347_347')
        
        if status == -1:
            print(f"{CYAN}Creating new company...{RESET}")
            Apiclient_wrapper.create_company(payload)
        elif status == 1:
            print(f"{CYAN}Updating existing company...{RESET}")
            Apiclient_wrapper.update_company(payload)
        else:
            print(f"{YELLOW}Company payload requires no action, skipping...{RESET}")
    
    except Exception as e:
        print(f"{RED}Error processing company payload: {e}{RESET}")

# -------------------- Main Processing Function --------------------
def process_customer_row(record):
    """Process a single customer record through all steps with create/update logic"""
    try:
        # Step 1: Process customer
        customer_payload = generate_customer_payload(record)
        send_customer_payload(customer_payload)
        
        # Step 2: Process addresses
        try:
            shipping_payload = generate_shipping_address_payload(record)
            send_address_payload(shipping_payload, address_type="shipping")
        except ValueError as e:
            print(f"{RED}Error generating shipping address: {e}{RESET}")
        
        try:
            billing_payload = generate_billing_address_payload(record)
            send_address_payload(billing_payload, address_type="billing")
        except ValueError as e:
            print(f"{RED}Error generating billing address: {e}{RESET}")
        
        # Step 3: Process company
        try:
            company_payload = generate_company_payload(record)
            send_company_payload(company_payload)
        except ValueError as e:
            print(f"{RED}Error generating company payload: {e}{RESET}")
            
    except Exception as e:
        print(f"{RED}Error processing customer row: {e}{RESET}")

# -------------------- Main Execution --------------------
if __name__ == "__main__":
    # Initialize database connection
    db = MSSQLDatabase(
        server="51.79.254.194",
        port=1433,
        database="2020_0895452f-b7c1-4c00-a316-c6a6d0ea4bf4",
        username="sa",
        password="Admin@123"
    )
    
    try:
        db.connect()
        row = db.get_one_customer_row()
        if row:
            record = CustomerRecord(*row)
            print_customer_row(db.customer_fields, row)
            process_customer_row(record)
            print(f"{GREEN}Processing completed{RESET}")
        else:
            print(f"{RED}No customer data found.{RESET}")
    except Exception as e:
        print(f"{RED}Error processing customer: {e}{RESET}")
    finally:
        db.disconnect()