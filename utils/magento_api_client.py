import os
import json
import requests
from dotenv import load_dotenv
from utils.magento_api_helper import ApiHelper

# Load environment variables
load_dotenv()

class MagentoAPIClient:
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
            raise ValueError(f"Missing required fields for {context}: {field_list}")

    @staticmethod
    def create_company(company_payload):
        try:
            MagentoAPIClient.validate_required_fields(company_payload, [
                "company_name",
                "super_user_id",
                "company_email",
                "customer_group_id",
                "country_id"
            ])
        except ValueError as ve:
            raise ve

        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company"
        payload = {"company": company_payload}

        response = requests.post(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code in [200, 201]:
            return response.json()
        else:
            raise Exception(f"Failed to create company: {response.status_code} - {response.text}")

    @staticmethod
    def get_company(company_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company/{company_id}"
        response = requests.get(url, headers=MagentoAPIClient.headers)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch company: {response.status_code} - {response.text}")

    @staticmethod
    def update_company(company_payload):
        company_id = company_payload.get("id")
        if not company_id:
            raise Exception("Company ID not found in payload.")

        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company/{company_id}"
        payload = {"company": company_payload}

        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update company: {response.status_code} - {response.text}")

    @staticmethod
    def create_customer(customer_payload):
        try:
            MagentoAPIClient.validate_required_fields(customer_payload, [
                "email",
                "firstname"
            ])
        except ValueError as ve:
            raise ve

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers"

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
            return response.json()
        else:
            raise Exception(f"Failed to create customer: {response.status_code} - {response.text}")

    @staticmethod
    def get_customer(customer_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}"
        response = requests.get(url, headers=MagentoAPIClient.headers)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch customer: {response.status_code} - {response.text}")

    @staticmethod
    def update_customer(updated_payload):
        try:
            MagentoAPIClient.validate_required_fields(updated_payload, [
                "email",
                "firstname"
            ])
        except ValueError as ve:
            raise ve

        email = updated_payload.get("email")
        if not email:
            raise Exception("Email not found in payload.")

        customer_id = ApiHelper.contact_email_to_customer_id(email)
        if not customer_id:
            raise Exception(f"No customer found for email: {email}")

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}"
        payload = {"customer": updated_payload}

        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update customer: {response.status_code} - {response.text}")

    @staticmethod
    def create_customer_address(address_payload):
        try:            
            # Validate required fields
            required_fields = [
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
            ]
            
            MagentoAPIClient.validate_required_fields(address_payload, required_fields)
            
            customer_id = address_payload.get("customer_id")
            url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}/addresses"
            payload = {"customerAddress": address_payload}       
            
            # Make API request
            response = requests.post(url, headers=MagentoAPIClient.headers, json=payload)
            
            if response.status_code in [200, 201]:
                return response.json()
            else:
                error_msg = f"Failed to create address: {response.status_code} - {response.text}"
                raise Exception(error_msg)
                
        except ValueError as ve:
            raise
        except Exception as e:
            raise

    @staticmethod
    def update_customer_address(updated_address_payload):
        email = updated_address_payload.get("email")
        if not email:
            raise Exception("Email is missing from the address payload.")

        default_type = None
        if updated_address_payload.get("default_shipping"):
            default_type = "shipping"
        elif updated_address_payload.get("default_billing"):
            default_type = "billing"
        else:
            raise Exception("No default address type (shipping or billing) found in payload.")

        address_id = ApiHelper.address_default_to_address_id(email, default_type)
        if not address_id:
            raise Exception(f"Could not find address ID for {email} ({default_type})")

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
            raise ve

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/addresses/{address_id}"
        payload = {"customerAddress": updated_address_payload}

        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update address: {response.status_code} - {response.text}")

    @staticmethod
    def get_customer_address_by_id(address_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/addresses/{address_id}"
        response = requests.get(url, headers=MagentoAPIClient.headers)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch address: {response.status_code} - {response.text}")

    @staticmethod
    def delete_customer_address(address_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/addresses/{address_id}"
        response = requests.delete(url, headers=MagentoAPIClient.headers)

        if response.status_code != 200:
            raise Exception(f"Failed to delete address: {response.status_code} - {response.text}")

    @staticmethod
    def get_customer_group_by_code(group_code):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/search"
        params = {
            "searchCriteria[filter_groups][0][filters][0][field]": "code",
            "searchCriteria[filter_groups][0][filters][0][value]": group_code,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq"
        }

        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)

        if response.status_code == 200:
            items = response.json().get("items", [])
            if items:
                return items[0]
            else:
                return None
        else:
            raise Exception(f"Failed to fetch customer group: {response.status_code} - {response.text}")

    @staticmethod
    def create_customer_group(payload):
        try:
            MagentoAPIClient.validate_required_fields(payload, ["code", "tax_class_id"])
        except ValueError as ve:
            raise ve

        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups"
        wrapped_payload = {"group": payload}

        response = requests.post(url, headers=MagentoAPIClient.headers, json=wrapped_payload)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to create customer group: {response.status_code} - {response.text}")

    @staticmethod
    def update_customer_group(updated_payload):
        try:
            MagentoAPIClient.validate_required_fields(updated_payload, ["code", "tax_class_id"])
        except ValueError as ve:
            raise ve

        group_code = updated_payload["code"]
        group_id = ApiHelper.CustomerSubFamily_caption_to_CustomerGroup_id(group_code)
        if not group_id:
            raise Exception(f"No customer group found with code '{group_code}'.")

        updated_payload["id"] = group_id
        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/{group_id}"
        wrapped_payload = {"group": updated_payload}

        response = requests.put(url, headers=MagentoAPIClient.headers, json=wrapped_payload)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update group: {response.status_code} - {response.text}")