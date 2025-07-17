import os
import json
import requests
from dotenv import load_dotenv
from utils.logger import setup_logger  
from utils.magento_api_helper import ApiHelper

# Load environment variables
load_dotenv()

class MagentoAPIClient:
    logger = setup_logger('logs/magento_api_client.log')
    logger.info("Initializing MagentoAPIClient")

    base_url = os.getenv("BASE_URL")
    integration_token = os.getenv("TOKEN")
    headers = {
        "Authorization": f"Bearer {integration_token}",
        "Content-Type": "application/json"
    }

    @staticmethod
    def create_company(company_payload):
        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company"
        payload = {"company": company_payload}

        MagentoAPIClient.logger.info("Creating a new company...")
        response = requests.post(url, headers=MagentoAPIClient.headers, json=payload)
        if response.status_code in [200, 201]:
            MagentoAPIClient.logger.info("Company created successfully!")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
        else:
            MagentoAPIClient.logger.error(f"Failed to create company: {response.status_code} - {response.text}")

    @staticmethod
    def get_company(company_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company/{company_id}"
        MagentoAPIClient.logger.info(f"Fetching company with ID {company_id}...")
        response = requests.get(url, headers=MagentoAPIClient.headers)
        if response.status_code == 200:
            MagentoAPIClient.logger.info("Company details fetched successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"Failed to fetch company: {response.status_code} - {response.text}")
            return None

    @staticmethod
    def update_company(company_payload):####this will be done after client response
        company_id = company_payload.get("id")
        if not company_id:
            MagentoAPIClient.logger.error("Company ID not found in payload.")
            return

        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company/{company_id}"
        payload = {"company": company_payload}

        MagentoAPIClient.logger.info(f"Updating company ID {company_id}")
        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)
        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Company updated successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to update company: {response.status_code} - {response.text}")

    @staticmethod
    def create_customer(customer_payload):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers"
        MagentoAPIClient.logger.info("Creating a new customer...")

        # Fetch from env as default
        defaults = {
            "confirmed_email": os.getenv("CONFIRMED_EMAIL"),
            "created_in": os.getenv("CREATED_IN"),
            "login_type": os.getenv("LOGIN_TYPE"),
            "account_lock": os.getenv("ACCOUNT_LOCK"),
        }

        existing_attrs = {
            attr["attribute_code"]: attr["value"]
            for attr in customer_payload.get("customer", {}).get("custom_attributes", [])
        }

        # Build custom_fields list (override with env only if not already present)
        custom_fields = []
        for key, env_value in defaults.items():
            if key not in existing_attrs and env_value is not None:
                custom_fields.append({"attribute_code": key, "value": env_value})

        if "custom_attributes" not in customer_payload["customer"]:
            customer_payload["customer"]["custom_attributes"] = []

        customer_payload["customer"]["custom_attributes"].extend(custom_fields)

        # API call
        response = requests.post(url, headers=MagentoAPIClient.headers, json=customer_payload)
        if response.status_code in [200, 201]:
            MagentoAPIClient.logger.info("✅ Customer created successfully!")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to create customer: {response.status_code} - {response.text}")

    @staticmethod
    def get_customer(customer_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}"
        MagentoAPIClient.logger.info(f"Fetching customer with ID {customer_id}...")
        response = requests.get(url, headers=MagentoAPIClient.headers)
        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Customer details fetched successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to fetch customer: {response.status_code} - {response.text}")
            return None

    @staticmethod
    def update_customer(updated_payload):
        # Step 1: Get email from payload
        email = updated_payload.get("email")
        if not email:
            MagentoAPIClient.logger.error("❌ Email not found in payload.")
            return

        # Step 2: Get customer ID using helper
        customer_id = ApiHelper.contact_email_to_customer_id(email)
        if not customer_id:
            MagentoAPIClient.logger.error(f"❌ No customer found for email: {email}")
            return

        # Step 3: Prepare URL and payload
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}"
        payload = {"customer": updated_payload}

        # Step 4: Send update request
        MagentoAPIClient.logger.info(f"Updating customer ID {customer_id}")
        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Customer updated successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to update customer: {response.status_code} - {response.text}")

    @staticmethod
    def create_customer_address(address_payload):
        address = address_payload.get("address", {})
        customer_id = address.get("customer_id")

        if not customer_id:
            MagentoAPIClient.logger.error("❌ 'customer_id' is missing in the address payload.")
            return

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}/addresses"
        payload = {"customerAddress": address}

        MagentoAPIClient.logger.info(f"Creating a new address for customer ID {customer_id}...")
        response = requests.post(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code in [200, 201]:
            MagentoAPIClient.logger.info("✅ Address created successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to create address: {response.status_code} - {response.text}")

    @staticmethod
    def update_customer_address(updated_address_payload):
        address_data = updated_address_payload.get("address", {})

        email = address_data.get("email")
        if not email:
            MagentoAPIClient.logger.error("❌ Email is missing from the address payload.")
            return

        # Determine the default type (e.g., 'shipping' or 'billing')
        default_type = None
        if address_data.get("default_shipping"):
            default_type = "shipping"
        elif address_data.get("default_billing"):
            default_type = "billing"
        else:
            MagentoAPIClient.logger.error("❌ No default address type (shipping or billing) found in payload.")
            return

        # Get address ID using ApiHelper
        address_id = ApiHelper.address_default_to_address_id(email, default_type)
        if not address_id:
            MagentoAPIClient.logger.error(f"❌ Could not find address ID for {email} ({default_type})")
            return

        # Update address using Magento API
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/addresses/{address_id}"
        payload = {"customerAddress": address_data}

        MagentoAPIClient.logger.info(f"Updating {default_type} address (ID: {address_id}) for {email}...")
        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Address updated successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to update address: {response.status_code} - {response.text}")

    @staticmethod
    def get_customer_address_by_id(address_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/addresses/{address_id}"
        MagentoAPIClient.logger.info(f"Fetching customer address for address ID {address_id}...")
        
        response = requests.get(url, headers=MagentoAPIClient.headers)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Address fetched successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to fetch address: {response.status_code} - {response.text}")
            return None

    @staticmethod
    def delete_customer_address(address_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/addresses/{address_id}"

        MagentoAPIClient.logger.info(f"Deleting address ID {address_id}...")
        response = requests.delete(url, headers=MagentoAPIClient.headers)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Address deleted successfully.")
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to delete address: {response.status_code} - {response.text}")

    @staticmethod
    def get_customer_group_by_code(group_code):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/search"
        params = {
        "searchCriteria[filter_groups][0][filters][0][field]": "code",
        "searchCriteria[filter_groups][0][filters][0][value]": group_code,
        "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq"
         }

        MagentoAPIClient.logger.info(f"🔍 Searching for customer group with code '{group_code}'...")

        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)

        if response.status_code == 200:
            items = response.json().get("items", [])
            if items:
                MagentoAPIClient.logger.info("✅ Customer group found.")
                MagentoAPIClient.logger.debug(json.dumps(items[0], indent=4))
                return items[0]
            else:
                MagentoAPIClient.logger.warning("⚠️ No customer group found with the given code.")
                return None
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to fetch customer group: {response.status_code} - {response.text}")
            return None
    @staticmethod
    def update_customer_group(updated_payload):
        group_code = updated_payload.get("code")
        if not group_code:
            MagentoAPIClient.logger.error("❌ Group code is missing from payload.")
            return

        # Get group ID from helper class
        group_id = ApiHelper.CustomerSubFamily_caption_to_CustomerGroup_id(group_code)
        if not group_id:
            MagentoAPIClient.logger.error(f"❌ No customer group found with code '{group_code}'.")
            return

        # Add ID to payload before updating
        updated_payload["id"] = group_id

        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/{group_id}"
        MagentoAPIClient.logger.info(f"🔄 Updating customer group '{group_code}' (ID: {group_id})...")

        response = requests.put(url, headers=MagentoAPIClient.headers, json=updated_payload)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Customer group updated successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to update group: {response.status_code} - {response.text}")
            return None

    @staticmethod
    def create_customer_group(payload):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups"
        MagentoAPIClient.logger.info(f"📤 Creating new customer group with code: {payload.get('code')}")

        response = requests.post(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Customer group created successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to create customer group: {response.status_code} - {response.text}")
            return None



# usage
# from magento_api_client import MagentoAPIClient

# def main():
#     client = MagentoAPIClient()

#     # Example 1: Get customer by email
#     email = "john.doe@example.com"
#     customer = client.get_customer_by_email(email)
#     if customer:
#         print(f"Customer found: {customer['id']} - {customer['firstname']} {customer['lastname']}")
#     else:
#         print("Customer not found.")

#     # Example 2: Search company by name
#     company_name = "BlueAgro Pvt Ltd"
#     company = client.get_company_by_name(company_name)
#     if company:
#         print(f"Company found: {company['id']} - {company['company_name']}")
#     else:
#         print("Company not found.")

#     # Example 3: Update customer (hypothetical usage)
#     customer_id = customer["id"]
#     updated_data = {
#         "customer": {
#             "id": customer_id,
#             "firstname": "John",
#             "lastname": "Doe Updated"
#         }
#     }
#     updated = client.update_customer(customer_id, updated_data)
#     print("Customer update response:", updated)

# if __name__ == "__main__":
#     main()
