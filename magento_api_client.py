import requests
import json
import logging
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']

def setup_logger(log_file='magento_api_client.log'):
    logger = logging.getLogger("MagentoAPI")
    logger.setLevel(logging.DEBUG)

    if logger.hasHandlers():
        logger.handlers.clear()

    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    logging_enabled = str_to_bool(os.getenv("LOGGING", "false"))
    console_enabled = str_to_bool(os.getenv("CONSOLELOGGING", "false"))

    if logging_enabled:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        if console_enabled:
            import sys, io
            sys.stdout = io.TextIOWrapper(sys.stdout.detach(), encoding='utf-8')
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

    return logger

class MagentoAPIClient:
    def __init__(self):
        self.logger = setup_logger()
        self.logger.info("Initializing MagentoAPIClient")
        self.base_url = os.getenv("BASE_URL")
        self.integration_token = os.getenv("TOKEN")

    def create_company(self, company_payload):
        url = f"{self.base_url}/rest/V1/amcompany/company"
        headers = {
            "Authorization": f"Bearer {self.integration_token}",
            "Content-Type": "application/json"
        }
        payload = {"company": company_payload}

        self.logger.info("Creating a new company...")
        response = requests.post(url, headers=headers, json=payload)
        if response.status_code in [200, 201]:
            self.logger.info("Company created successfully!")
            self.logger.debug(json.dumps(response.json(), indent=4))
        else:
            self.logger.error(f"Failed to create company: {response.status_code} - {response.text}")

    def get_company(self, company_id):
        url = f"{self.base_url}/rest/V1/amcompany/company/{company_id}"
        headers = {
            "Authorization": f"Bearer {self.integration_token}"
        }

        self.logger.info(f"Fetching company with ID {company_id}...")
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            self.logger.info("Company details fetched successfully.")
            company_data = response.json()
            self.logger.debug(json.dumps(company_data, indent=4))
            return company_data
        else:
            self.logger.error(f"Failed to fetch company details: {response.status_code} - {response.text}")
            return None

    def update_company(self, company_id, updated_fields):
        self.logger.info(f"Updating company ID {company_id} with fields: {updated_fields}")
        existing_data = self.get_company(company_id)
        if not existing_data:
            self.logger.error("Cannot update company — original data not fetched.")
            return

        for key, value in updated_fields.items():
            existing_data[key] = value

        url = f"{self.base_url}/rest/V1/amcompany/company"
        headers = {
            "Authorization": f"Bearer {self.integration_token}",
            "Content-Type": "application/json"
        }
        payload = {"company": existing_data}

        response = requests.put(url, headers=headers, json=payload)
        if response.status_code == 200:
            self.logger.info("Company updated successfully.")
            self.logger.debug(json.dumps(response.json(), indent=4))
        else:
            self.logger.error(f"Failed to update company: {response.status_code} - {response.text}")

    def create_customer(self, customer_payload, confirmed_email=None, created_in=None, login_type=None, account_lock=None):
        url = f"{self.base_url}/rest/V1/customers"
        headers = {
            "Authorization": f"Bearer {self.integration_token}",
            "Content-Type": "application/json"
        }

        self.logger.info("Creating a new customer...")

        # Read from env if not passed explicitly
        confirmed_email = confirmed_email if confirmed_email is not None else os.getenv("CONFIRMED_EMAIL")
        created_in = created_in if created_in is not None else os.getenv("CREATED_IN")
        login_type = login_type if login_type is not None else os.getenv("LOGIN_TYPE")
        account_lock = account_lock if account_lock is not None else os.getenv("ACCOUNT_LOCK")

        custom_fields = []
        if confirmed_email is not None:
            custom_fields.append({"attribute_code": "confirmed_email", "value": confirmed_email})
        if created_in is not None:
            custom_fields.append({"attribute_code": "created_in", "value": created_in})
        if login_type is not None:
            custom_fields.append({"attribute_code": "login_type", "value": login_type})
        if account_lock is not None:
            custom_fields.append({"attribute_code": "account_lock", "value": account_lock})

        if "custom_attributes" not in customer_payload["customer"]:
            customer_payload["customer"]["custom_attributes"] = []

        customer_payload["customer"]["custom_attributes"].extend(custom_fields)

        response = requests.post(url, headers=headers, json=customer_payload)
        if response.status_code in [200, 201]:
            self.logger.info("Customer created successfully!")
            self.logger.debug(json.dumps(response.json(), indent=4))
        else:
            self.logger.error(f"Failed to create customer: {response.status_code} - {response.text}")

    def get_customer(self, customer_id):
        url = f"{self.base_url}/rest/V1/customers/{customer_id}"
        headers = {
            "Authorization": f"Bearer {self.integration_token}"
        }

        self.logger.info(f"Fetching customer with ID {customer_id}...")
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            self.logger.info("✅ Customer details fetched successfully.")
            customer_data = response.json()
            self.logger.debug(json.dumps(customer_data, indent=4))
            return customer_data
        else:
            self.logger.error(f"❌ Failed to fetch customer: {response.status_code} - {response.text}")
            return None

    def update_customer(self, customer_id, updated_fields):
        self.logger.info(f"Updating customer ID {customer_id} with fields: {updated_fields}")
        existing_data = self.get_customer(customer_id)
        if not existing_data:
            self.logger.error("❌ Cannot update customer — original data not fetched.")
            return

        for key, value in updated_fields.items():
            existing_data[key] = value

        url = f"{self.base_url}/rest/V1/customers/{customer_id}"
        headers = {
            "Authorization": f"Bearer {self.integration_token}",
            "Content-Type": "application/json"
        }
        payload = {"customer": existing_data}

        response = requests.put(url, headers=headers, json=payload)
        if response.status_code == 200:
            self.logger.info("✅ Customer updated successfully.")
            self.logger.debug(json.dumps(response.json(), indent=4))
        else:
            self.logger.error(f"❌ Failed to update customer: {response.status_code} - {response.text}")

    def create_customer_address(self, customer_id, address_payload):
        url = f"{self.base_url}/rest/V1/customers/{customer_id}/addresses"
        headers = {
            "Authorization": f"Bearer {self.integration_token}",
            "Content-Type": "application/json"
        }

        payload = {"customerAddress": address_payload}

        self.logger.info(f"Creating a new address for customer ID {customer_id}...")
        response = requests.post(url, headers=headers, json=payload)

        if response.status_code in [200, 201]:
            self.logger.info("✅ Address created successfully.")
            self.logger.debug(json.dumps(response.json(), indent=4))
        else:
            self.logger.error(f"❌ Failed to create address: {response.status_code} - {response.text}")

    def update_customer_address(self, address_id, updated_address):
        url = f"{self.base_url}/rest/V1/customers/addresses/{address_id}"
        headers = {
            "Authorization": f"Bearer {self.integration_token}",
            "Content-Type": "application/json"
        }

        payload = {"customerAddress": updated_address}

        self.logger.info(f"Updating address ID {address_id}...")
        response = requests.put(url, headers=headers, json=payload)

        if response.status_code == 200:
            self.logger.info("✅ Address updated successfully.")
            self.logger.debug(json.dumps(response.json(), indent=4))
        else:
            self.logger.error(f"❌ Failed to update address: {response.status_code} - {response.text}")

    def delete_customer_address(self, address_id):
        url = f"{self.base_url}/rest/V1/customers/addresses/{address_id}"
        headers = {
            "Authorization": f"Bearer {self.integration_token}",
            "Content-Type": "application/json"
        }

        self.logger.info(f"Deleting address ID {address_id}...")
        response = requests.delete(url, headers=headers)

        if response.status_code == 200:
            self.logger.info("✅ Address deleted successfully.")
        else:
            self.logger.error(f"❌ Failed to delete address: {response.status_code} - {response.text}")
    
    
    


# ----------------- ✅ Example Usage -----------------
if __name__ == "__main__":
    client = MagentoAPIClient(
        base_url='https://www.swagger-ard4pay-ec65vtal7jo4w.fr-4.platformsh.site',
        integration_token='0tjky7msmpv07qwt3t07khnpwn9ipfom',
        log_to_console=True
    )
    test_company_payload = {
        "status": 1,
        "company_name": "TestCo Pvt Ltd",
        "legal_name": "TestCo Pvt Ltd Legal",
        "street": ["Street 1", "Street 2", "Street 3", "Street 4"],
        "postcode": "75000",
        "city": "Paris",
        "state": "Île-de-France",
        "country_id": "FR",
        "reseller_id": "RES12345",
        "sales_representative_id": 1,
        "super_user_id": 2,
        "telephone": "0123456789",
        "company_email": "testco@example.com",
        "vat_tax_id": "FR123456789",
        "customer_group_id": 1,
        "extension_attributes": {
            "amcompany_custom_attributes": ["SIREN123456"]
        },
        "customer_ids": [4, 10]
    }

    customer_payload = {
        "customer": {
            "group_id": 1,
            "email": "john.doe@example.com",
            "firstname": "John",
            "middlename": "A",
            "lastname": "Doe",
            "prefix": "Mr",
            "suffix": "Jr",
            "gender": 1,
            "website_id": 1,
            "store_id": 1,
            "addresses": [
                {
                    "defaultBilling": True,
                    "defaultShipping": True,
                    "firstname": "John",
                    "lastname": "Doe",
                    "company": "Doe Industries",
                    "street": ["123 Main Street", "Suite 4"],
                    "city": "Paris",
                    "region": "Île-de-France",
                    "postcode": "75000",
                    "country_id": "FR",
                    "telephone": "0123456789",
                    "fax": "0123450000"
                }
            ],
            "custom_attributes": [
                {"attribute_code": "modalite_paiement", "value": "virement"},
                {"attribute_code": "franco_port", "value": "150"},
                {"attribute_code": "company_name", "value": "Doe Industries"},
                {"attribute_code": "dealer", "value": "yes"}
            ]
        },
        "password": "Password@123"
    }

    # client.create_customer(customer_payload)  # ✅ uses values from .env

    # Example: Add a new address
new_address_payload = {
    "customer_id": 14,
    "firstname": "John",
    "lastname": "Doe",
    "street": ["456 New Street"],
    "city": "Lyon",
    "region": "Auvergne-Rhône-Alpes",
    "postcode": "69000",
    "country_id": "FR",
    "telephone": "0111222333",
    "default_shipping": False,
    "default_billing": False
}
# client.create_customer_address(customer_id=14, address_payload=new_address_payload)

# Example: Update address with ID 123
updated_address = {
    "id": 123,
    "customer_id": 14,
    "firstname": "UpdatedName",
    "lastname": "UpdatedLast",
    "street": ["999 Updated Street"],
    "city": "Nice",
    "region": "Provence-Alpes-Côte d'Azur",
    "postcode": "06000",
    "country_id": "FR",
    "telephone": "0999888777",
    "default_shipping": True,
    "default_billing": True
}
# client.update_customer_address(address_id=123, updated_address=updated_address)

# # Example: Delete address with ID 123
# client.delete_customer_address(address_id=123)
