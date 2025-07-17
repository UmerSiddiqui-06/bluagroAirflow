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
def generate_customer_payload(record, client):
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

def generate_shipping_address_payload(record, client, customer_id):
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

def generate_billing_address_payload(record, client, customer_id):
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

def generate_company_payload(record, client, customer_id, customer_group_id):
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
def send_customer_payload(client, payload):
    """Send customer data to Magento using create or update based on payload status"""
    print(f"{BOLD}{GREEN}Processing customer payload...{RESET}")
    print(json.dumps(payload, indent=2, cls=CustomEncoder))
    
    try:
        status = MagentoAPIHelper.check_payload_status('customer', payload)
        
        if status == -1:
            print(f"{CYAN}Creating new customer...{RESET}")
            response = client.create_customer(payload)
        elif status == 1:
            print(f"{CYAN}Updating existing customer...{RESET}")
            response = client.update_customer(payload)
        else:
            print(f"{YELLOW}Customer payload requires no action, skipping...{RESET}")
            return None
            
        return response.get('id') if response else None
    
    except Exception as e:
        print(f"{RED}Error processing customer payload: {e}{RESET}")
        return None

def send_address_payload(client, payload, customer_id, address_type="shipping"):
    """Send address data to Magento using create or update based on payload status"""
    print(f"{BOLD}{GREEN}Processing {address_type} address payload...{RESET}")
    print(json.dumps(payload, indent=2, cls=CustomEncoder))
    
    try:
        status = MagentoAPIHelper.check_payload_status('address', payload)
        
        if status == -1:
            print(f"{CYAN}Creating new {address_type} address...{RESET}")
            if address_type == "shipping":
                return client.create_shipping_address(payload)
            else:
                return client.create_billing_address(payload)
        elif status == 1:
            print(f"{CYAN}Updating existing {address_type} address...{RESET}")
            if address_type == "shipping":
                return client.update_shipping_address(payload)
            else:
                return client.update_billing_address(payload)
        else:
            print(f"{YELLOW}{address_type.capitalize()} address payload requires no action, skipping...{RESET}")
            return True
    
    except Exception as e:
        print(f"{RED}Error processing {address_type} address payload: {e}{RESET}")
        return False

def send_company_payload(client, payload):
    """Send company data to Magento using create or update based on payload status"""
    print(f"{BOLD}{GREEN}Processing company payload...{RESET}")
    print(json.dumps(payload, indent=2, cls=CustomEncoder))
    
    try:
        status = MagentoAPIHelper.check_payload_status('company', payload)
        
        if status == -1:
            print(f"{CYAN}Creating new company...{RESET}")
            return client.create_company(payload)
        elif status == 1:
            print(f"{CYAN}Updating existing company...{RESET}")
            return client.update_company(payload)
        else:
            print(f"{YELLOW}Company payload requires no action, skipping...{RESET}")
            return True
    
    except Exception as e:
        print(f"{RED}Error processing company payload: {e}{RESET}")
        return False

# -------------------- Main Processing Function --------------------
def process_customer_row(record, client):
    """Process a single customer record through all steps with create/update logic"""
    # Step 1: Process customer
    customer_payload = generate_customer_payload(record, client)
    customer_id = send_customer_payload(client, customer_payload)
    
    if not customer_id:
        print(f"{RED}Failed to process customer, aborting...{RESET}")
        return False
    
    # Step 2: Process addresses
    shipping_payload = generate_shipping_address_payload(record, client, customer_id)
    if not send_address_payload(client, shipping_payload, customer_id, "shipping"):
        print(f"{YELLOW}Warning: Failed to process shipping address{RESET}")
    
    billing_payload = generate_billing_address_payload(record, client, customer_id)
    if not send_address_payload(client, billing_payload, customer_id, "billing"):
        print(f"{YELLOW}Warning: Failed to process billing address{RESET}")
    
    # Step 3: Process company
    customer_group_id = client.CustomerSubFamily_caption_to_CustomerGroup_id(record.SubFamilyId)
    company_payload = generate_company_payload(record, client, customer_id, customer_group_id)
    if not send_company_payload(client, company_payload):
        print(f"{YELLOW}Warning: Failed to process company{RESET}")
    
    return True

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

    # Initialize API clients
    client = Apiclient_wrapper()
    
    try:
        db.connect()
        row = db.get_one_customer_row()
        if row:
            record = CustomerRecord(*row)
            print_customer_row(db.customer_fields, row)
            success = process_customer_row(record, client)
            print(f"{GREEN if success else RED}Processing {'completed successfully' if success else 'failed'}{RESET}")
        else:
            print(f"{RED}No customer data found.{RESET}")
    except Exception as e:
        print(f"{RED}Error processing customer: {e}{RESET}")
    finally:
        db.disconnect()