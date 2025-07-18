import os
import json
import requests
from dotenv import load_dotenv
from utils.logger import setup_logger
from utils.magento_api_helper import ApiHelper

# Load environment variables
load_dotenv()

class MagentoAPIClient:
    logger = setup_logger()
    logger.info("Initializing MagentoAPIClient")

    base_url = os.getenv("BASE_URL")
    integration_token = os.getenv("TOKEN")
    headers = {
        "Authorization": f"Bearer {integration_token}",
        "Content-Type": "application/json"
    }
    
    # Centralized validation helper
    @staticmethod
    def validate_required_fields(payload: dict, required_fields: list, context: str = ""):
        missing = [field for field in required_fields if not payload.get(field)]
        if missing:
            field_list = ", ".join(missing)
            raise ValueError(f"❌ Missing required fields for {context}: {field_list}")

    @staticmethod
    def create_company(company_payload):
        try:
            # ✅ Validate most important required fields only
            MagentoAPIClient.validate_required_fields(company_payload, [
                "company_name",
                "super_user_id",
                "company_email",
                "customer_group_id",
                "country_id"
            ])
        except ValueError as ve:
            MagentoAPIClient.logger.error(f"❌ Payload validation error: {ve}")
            return

        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company"
        payload = {"company": company_payload}

        MagentoAPIClient.logger.info("📤 Creating a new company...")
        response = requests.post(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code in [200, 201]:
            MagentoAPIClient.logger.info("✅ Company created successfully!")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to create company: {response.status_code} - {response.text}")
            return None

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
    def update_company(company_payload):  # this will be done after client response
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
        try:
            # ✅ Validate only the most important required fields
            MagentoAPIClient.validate_required_fields(customer_payload, [
                "email",
                "firstname"
            ])
        except ValueError as ve:
            MagentoAPIClient.logger.error(f"❌ Payload validation error: {ve}")
            return

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers"
        MagentoAPIClient.logger.info("Creating a new customer...")

        # Fetch from env as default
        defaults = {
            "confirmed_email": os.getenv("CONFIRMED_EMAIL"),
            "created_in": os.getenv("CREATED_IN"),
            "login_type": os.getenv("LOGIN_TYPE"),
            "account_lock": os.getenv("ACCOUNT_LOCK"),
        }

        # Wrap payload under "customer" key
        payload = {"customer": customer_payload}

        # Prepare custom attributes
        existing_attrs = {
            attr["attribute_code"]: attr["value"]
            for attr in payload["customer"].get("custom_attributes", [])
        }

        custom_fields = []
        for key, env_value in defaults.items():
            if key not in existing_attrs and env_value is not None:
                custom_fields.append({"attribute_code": key, "value": env_value})

        if "custom_attributes" not in payload["customer"]:
            payload["customer"]["custom_attributes"] = []

        payload["customer"]["custom_attributes"].extend(custom_fields)

        # API call
        response = requests.post(url, headers=MagentoAPIClient.headers, json=payload)
        if response.status_code in [200, 201]:
            MagentoAPIClient.logger.info("✅ Customer created successfully!")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to create customer: {response.status_code} - {response.text}")
            return None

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
        try:
            # ✅ Validate critical fields
            MagentoAPIClient.validate_required_fields(updated_payload, [
                "email",
                "firstname"
            ])
        except ValueError as ve:
            MagentoAPIClient.logger.error(f"❌ Payload validation error: {ve}")
            return

        # Step 1: Extract email
        email = updated_payload.get("email")
        if not email:
            MagentoAPIClient.logger.error("❌ Email not found in payload.")
            return

        # Step 2: Get customer ID
        customer_id = ApiHelper.contact_email_to_customer_id(email)
        if not customer_id:
            MagentoAPIClient.logger.error(f"❌ No customer found for email: {email}")
            return

        # Step 3: Build request
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}"
        payload = {"customer": updated_payload}

        # Step 4: Send request
        MagentoAPIClient.logger.info(f"Updating customer ID {customer_id}")
        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)

        # Step 5: Handle response
        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Customer updated successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to update customer: {response.status_code} - {response.text}")
            return None

    @staticmethod
    def create_customer_address(address_payload):
        try:
            # ✅ Validate required fields for Magento address
            MagentoAPIClient.validate_required_fields(address_payload, [
                "customer_id",
                "firstname",
                "lastname",
                "telephone",
                "street",
                "postcode",
                "city",
                "region",
                "country_id",
                "email"
            ])
        except ValueError as ve:
            MagentoAPIClient.logger.error(f"❌ Address payload validation error: {ve}")
            return

        customer_id = address_payload.get("customer_id")
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}/addresses"
        payload = {"customerAddress": address_payload}

        MagentoAPIClient.logger.info(f"📦 Creating a new address for customer ID {customer_id}...")
        response = requests.post(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code in [200, 201]:
            MagentoAPIClient.logger.info("✅ Address created successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to create address: {response.status_code} - {response.text}")
            return None

    @staticmethod
    def update_customer_address(updated_address_payload):
        # Step 1: Validate 'email'
        email = updated_address_payload.get("email")
        if not email:
            MagentoAPIClient.logger.error("❌ Email is missing from the address payload.")
            return

        # Step 2: Determine default address type
        default_type = None
        if updated_address_payload.get("default_shipping"):
            default_type = "shipping"
        elif updated_address_payload.get("default_billing"):
            default_type = "billing"
        else:
            MagentoAPIClient.logger.error("❌ No default address type (shipping or billing) found in payload.")
            return

        # Step 3: Get address ID
        address_id = ApiHelper.address_default_to_address_id(email, default_type)
        if not address_id:
            MagentoAPIClient.logger.error(f"❌ Could not find address ID for {email} ({default_type})")
            return

        # Step 4: Validate critical fields in address
        try:
            MagentoAPIClient.validate_required_fields(updated_address_payload, [
                "firstname",
                "lastname",
                "telephone",
                "street",
                "postcode",
                "city",
                "region",
                "country_id"
            ])
        except ValueError as ve:
            MagentoAPIClient.logger.error(f"❌ Address validation error: {ve}")
            return

        # Step 5: Construct API call
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/addresses/{address_id}"
        payload = {"customerAddress": updated_address_payload}

        MagentoAPIClient.logger.info(f"📦 Updating {default_type} address (ID: {address_id}) for {email}...")
        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Address updated successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to update address: {response.status_code} - {response.text}")
            return None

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
    def create_customer_group(payload):
        try:
            MagentoAPIClient.validate_required_fields(payload, ["code", "tax_class_id"])
        except ValueError as ve:
            MagentoAPIClient.logger.error(f"❌ Payload validation failed: {ve}")
            return

        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups"
        MagentoAPIClient.logger.info(f"📤 Creating new customer group with code: {payload.get('code')}")

        wrapped_payload = {"group": payload}

        response = requests.post(url, headers=MagentoAPIClient.headers, json=wrapped_payload)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Customer group created successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to create customer group: {response.status_code} - {response.text}")
            return None

    @staticmethod
    def update_customer_group(updated_payload):
        try:
            MagentoAPIClient.validate_required_fields(updated_payload, ["code", "tax_class_id"])
        except ValueError as ve:
            MagentoAPIClient.logger.error(f"❌ Payload validation failed: {ve}")
            return

        group_code = updated_payload["code"]

        group_id = ApiHelper.CustomerSubFamily_caption_to_CustomerGroup_id(group_code)
        if not group_id:
            MagentoAPIClient.logger.error(f"❌ No customer group found with code '{group_code}'.")
            return

        updated_payload["id"] = group_id
        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/{group_id}"
        MagentoAPIClient.logger.info(f"🔄 Updating customer group '{group_code}' (ID: {group_id})...")

        wrapped_payload = {"group": updated_payload}

        response = requests.put(url, headers=MagentoAPIClient.headers, json=wrapped_payload)

        if response.status_code == 200:
            MagentoAPIClient.logger.info("✅ Customer group updated successfully.")
            MagentoAPIClient.logger.debug(json.dumps(response.json(), indent=4))
            return response.json()
        else:
            MagentoAPIClient.logger.error(f"❌ Failed to update group: {response.status_code} - {response.text}")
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
