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

    # Step 1: Get Customer ID from email
        customer_id = ApiHelper.contact_email_to_customer_id(email)
        if not customer_id:
            raise Exception(f"No customer found for email: {email}")

    # Step 2: Get existing customer data
        existing_customer_data = MagentoAPIClient.get_customer(customer_id)
        if not existing_customer_data:
            raise Exception("Could not retrieve existing customer data.")

    # Step 3: Update only fields present in the new payload
        for key, value in updated_payload.items():
            existing_customer_data[key] = value

    # Step 4: Prepare and send the update request
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}"
        payload = {"customer": existing_customer_data}

        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update customer: {response.status_code} - {response.text}")
 


    @staticmethod
    def get_customer(customer_id):
        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}"
        response = requests.get(url, headers=MagentoAPIClient.headers)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch customer: {response.status_code} - {response.text}")

    @staticmethod
    def update_address_of_customer(updated_payload):#helper fucntion for address updation.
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
            MagentoAPIClient.validate_required_fields(address_payload, [
            "customer_id",
            "firstname",
            "lastname",
            "telephone",
            "street",
            "postcode",
            "city",
            "country_id"
        ], context="address")
        except ValueError as ve:
           raise ve

    # Extract customer_id from address_payload
        customer_id = address_payload.get("customer_id")

    # Fetch customer details
        try:
           customer_data = MagentoAPIClient.get_customer(customer_id)
        except Exception as e:
           raise Exception(f"Failed to fetch customer details: {e}")

    # Ensure addresses field exists in customer data
        if "addresses" not in customer_data:
           customer_data["addresses"] = []

    # Remove customer_id from address_payload to avoid redundancy in the customer data
        address_data = address_payload.copy()
        address_data.pop("customer_id", None)

    # Append the new address to the addresses list
        customer_data["addresses"].append(address_data)

    # Update the customer with the new address
        try:
           response = MagentoAPIClient.update_address_of_customer(customer_data)
           return response
        except Exception as e:
           raise Exception(f"Failed to update customer with new address: {e}")
    @staticmethod
    def update_customer_address(updated_address_payload):
    # Step 1: Validate required fields
        MagentoAPIClient.validate_required_fields(updated_address_payload, [
        "customer_id",
        "firstname",
        "lastname",
        "telephone",
        "street",
        "postcode",
        "city",
        "country_id"
    ], context="address update")

        customer_id = updated_address_payload.get("customer_id")

    # Step 2: Get full customer profile
        try:
            customer_data = MagentoAPIClient.get_customer(customer_id)
        except Exception as e:
            raise Exception(f"Failed to retrieve customer profile: {e}")

    # Step 3: Get default types to update
        default_types = []
        if updated_address_payload.get("default_shipping"):
            default_types.append("shipping")
        if updated_address_payload.get("default_billing"):
            default_types.append("billing")
        if not default_types:
            raise Exception("Address must be marked as either default_shipping or default_billing.")

    # Step 4: Get customer email
        email = customer_data.get("email")
        if not email:
            raise Exception("Email not found in customer profile.")

    # Step 5: Get default address ID(s)
        address_ids_to_update = []
        for default_type in default_types:
            addr_id = ApiHelper.address_default_to_address_id(email, default_type)
            if not addr_id:
               raise Exception(f"Could not find default {default_type} address for email: {email}")
            address_ids_to_update.append((default_type, addr_id))

    # Step 6: Update address(es) in-place
        found = False
        for default_type, addr_id in address_ids_to_update:
            for i, addr in enumerate(customer_data.get("addresses", [])):
                if addr.get("id") == addr_id:
                    updated_address = addr.copy()
                    updated_address.update(updated_address_payload)
                    updated_address.pop("customer_id", None)
                    updated_address["id"] = addr_id  # Ensure ID stays
                    customer_data["addresses"][i] = updated_address
                # Set default reference in root customer object
                    if default_type == "billing":
                        customer_data["default_billing"] = addr_id
                    if default_type == "shipping":
                        customer_data["default_shipping"] = addr_id
                    found = True

        if not found:
            raise Exception(f"No matching default address found to update.")

    # Step 7: Update customer
        try:
            updated_customer = MagentoAPIClient.update_address_of_customer(customer_data)
            return updated_customer
        except Exception as e:
            raise Exception(f"Failed to update customer with modified address: {e}")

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
    def update_customer_group(updated_payload):#have to be asked from client.
        try:
            MagentoAPIClient.validate_required_fields(updated_payload, ["code"])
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