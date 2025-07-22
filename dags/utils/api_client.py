import os
import json
import requests
from dotenv import load_dotenv
from utils.api_client_helper import ApiClientHelper

# Load environment variables
load_dotenv()

class MagentoAPIClient:
    base_url = os.getenv("BASE_URL")
    integration_token = os.getenv("TOKEN")
    headers = {
        "Authorization": f"Bearer {integration_token}",
        "Content-Type": "application/json"
    }
    
    #COMPANY API ENDPOINTS
    @staticmethod
    def create_company(company_payload):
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
        params = {
        "withExtensions": "true"
        }
        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch company: {response.status_code} - {response.text}")

    @staticmethod
    def update_company(updated_payload):
    # Step 1: Validate and extract customer_group_id
        customer_group_id = updated_payload.get("customer_group_id")
        if not customer_group_id:
           raise Exception("customer_group_id is required in the payload to locate the company.")

    # Step 2: Get company ID(s) using helper
        company_ids = ApiClientHelper.get_company_id_by_customer_group_id(customer_group_id)
        if not company_ids:
           raise Exception(f"No company found for customer_group_id: {customer_group_id}")
        company_id = company_ids[0]  # assuming one-to-one mapping

    # Step 3: Fetch existing company details
        existing_company = MagentoAPIClient.get_company(company_id)
        if not existing_company:
            raise Exception(f"Failed to retrieve company with ID {company_id}")

    # Step 4: Merge only fields from updated_payload into existing_company
        for key, value in updated_payload.items():
            if value is None:
               continue

            if key == "extension_attributes":
                existing_ext = existing_company.get("extension_attributes", {})
                new_ext = value or {}

            # Merge inner amcompany_custom_attributes dictionary if exists
                if "amcompany_custom_attributes" in new_ext:
                    existing_inner = existing_ext.get("amcompany_custom_attributes", {})
                    new_inner = new_ext.get("amcompany_custom_attributes", {})
                    existing_inner.update(new_inner)
                    existing_ext["amcompany_custom_attributes"] = existing_inner

                existing_company["extension_attributes"] = existing_ext
            elif key == "street":
            # Ensure it's a list and not empty
                if isinstance(value, list) and any(value):
                    existing_company["street"] = value
            else:
            # General update for scalar fields
                existing_company[key] = value

    # Step 5: Prepare final payload and send update request
        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company/{company_id}"
        payload = { "company": existing_company }

        response = requests.put(url, headers=MagentoAPIClient.headers, json=payload)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update company: {response.status_code} - {response.text}")


    #CUSTOMER API ENDPOINTS
    @staticmethod
    def create_customer(customer_payload):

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
        # try:
        #     MagentoAPIClient.validate_required_fields(updated_payload, [
        #     "email",
        #     "firstname"
        # ])
        # except ValueError as ve:
        #     raise ve

        email = updated_payload.get("email")
        if not email:
            raise Exception("Email not found in payload.")

        # Step 1: Get Customer ID from email
        customer_id = ApiClientHelper.get_customer_id_by_email(email)
        if not customer_id:
            raise Exception(f"No customer found for email: {email}")

        # Step 2: Get existing customer data
        existing_customer_data = MagentoAPIClient.get_customer(customer_id)
        if not existing_customer_data:
            raise Exception("Could not retrieve existing customer data.")

        # Step 3: Merge custom_attributes properly
        if "custom_attributes" in updated_payload:
        # Convert existing list to a dict for easy merging
            existing_custom_attrs = {
               attr["attribute_code"]: attr["value"]
               for attr in existing_customer_data.get("custom_attributes", [])
        }

        # Convert new list to a dict
            new_custom_attrs = {
               attr["attribute_code"]: attr["value"]
               for attr in updated_payload.get("custom_attributes", [])
        }

        # Update only the provided custom attributes
            existing_custom_attrs.update(new_custom_attrs)

        # Convert back to list of dicts
            existing_customer_data["custom_attributes"] = [
               {"attribute_code": k, "value": v}
               for k, v in existing_custom_attrs.items()
        ]

        # Remove from payload so it doesn't overwrite again below
            updated_payload.pop("custom_attributes")

        # Step 4: Merge all other fields from updated_payload
        for key, value in updated_payload.items():
            existing_customer_data[key] = value

        # Step 5: Send the update request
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

    # Address API ENDPOINTS
    @staticmethod
    def update_address_of_customer(updated_payload):#helper fucntion for address updation.
        email = updated_payload.get("email")
        if not email:
            raise Exception("Email not found in payload.")

        customer_id = ApiClientHelper.get_customer_id_by_email(email)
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
            addr_id = ApiClientHelper.get_address_id_by_default_type(email, default_type)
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

    # Customer Group API ENDPOINTS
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

        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups"
        wrapped_payload = {"group": payload}

        response = requests.post(url, headers=MagentoAPIClient.headers, json=wrapped_payload)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to create customer group: {response.status_code} - {response.text}")

    @staticmethod
    def update_customer_group(updated_payload):#have to be asked from client.

        group_code = updated_payload["code"]
        group_id = ApiClientHelper.get_customerGroup_id_by_name(group_code)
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
    

    @staticmethod
    def create_customer_reference(payload):
        product_sku = payload.get("sku_produit")
        client_id = payload.get("id_client")
        reference = payload.get("value")

        if not all([client_id, product_sku, reference]):
            raise ValueError("Payload must include 'sku_produit', 'id_client', and 'value'")

        url = f"{MagentoAPIClient.base_url}/rest/V1/bleuagro/reference/add/{client_id}/{product_sku}/{reference}"

        response = requests.post(url, headers=MagentoAPIClient.headers)

        if response.status_code in [200, 201]:
            return response.json()
        elif response.status_code == 409:
            raise Exception("Reference already exists.")
        else:
            raise Exception(f"Failed to create customer reference: {response.status_code} - {response.text}")
    @staticmethod
    def update_customer_reference(payload):
        product_sku = payload.get("sku_produit")
        client_id = payload.get("id_client")
        reference = payload.get("value")

        if not all([client_id, product_sku, reference]):
            raise ValueError("Payload must include 'sku_produit', 'id_client', and 'value'")

        handle = f"{client_id}-{product_sku}"
        url = f"{MagentoAPIClient.base_url}/rest/V1/bleuagro/reference/update/{handle}/{reference}"

        response = requests.post(url, headers=MagentoAPIClient.headers)

        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            raise Exception("Reference not found for update.")
        else:
            raise Exception(f"Failed to update customer reference: {response.status_code} - {response.text}")
    @staticmethod
    def delete_customer_reference(payload):
        product_sku = payload.get("sku_produit")
        client_id = payload.get("id_client")

        if not all([client_id, product_sku]):
            raise ValueError("Payload must include 'sku_produit' and 'id_client'")

        handle = f"{client_id}-{product_sku}"
        url = f"{MagentoAPIClient.base_url}/rest/V1/bleuagro/reference/delete/{handle}"

        response = requests.post(url, headers=MagentoAPIClient.headers)

        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            raise Exception("Reference not found for deletion.")
        else:
            raise Exception(f"Failed to delete customer reference: {response.status_code} - {response.text}")
