import os
import requests
from dotenv import load_dotenv
from utils.list_utils import remove_none
# Load .env variables
load_dotenv()

class ApiClientHelper:
    base_url = os.getenv("BASE_URL")
    integration_token = os.getenv("TOKEN")
    headers = {
        "Authorization": f"Bearer {integration_token}",
        "Content-Type": "application/json"
    }

    # Class-level caches
    customer_id_cache = {}
    group_id_cache = {}
    company_id_cache = {}
    address_id_cache = {}

    # -------------------- Customer Methods --------------------
    @staticmethod
    def get_customer_id_by_email(email):
        if not email:
            raise ValueError("Email cannot be empty")

        if email in ApiClientHelper.customer_id_cache:
            return ApiClientHelper.customer_id_cache[email]

        url = f"{ApiClientHelper.base_url}/rest/V1/customers/search"
        params = [
            ("searchCriteria[filter_groups][0][filters][0][field]", "email"),
            ("searchCriteria[filter_groups][0][filters][0][value]", email),
            ("searchCriteria[filter_groups][0][filters][0][condition_type]", "eq")
        ]

        response = requests.get(url, headers=ApiClientHelper.headers, params=params)
        response.raise_for_status()
        data = response.json()
        items = data.get("items", [])
        
        if not items:
            raise ValueError(f"No customer found for email: {email}")

        customer_id = items[0].get("id")
        if not customer_id:
            raise ValueError("Customer ID not found in response")

        ApiClientHelper.customer_id_cache[email] = customer_id
        return customer_id

    @staticmethod
    def get_customer_email(customer_id):
        if not customer_id:
            raise ValueError("Customer ID cannot be empty")

        url = f"{ApiClientHelper.base_url}/rest/V1/customers/{customer_id}"
        response = requests.get(url, headers=ApiClientHelper.headers)
        response.raise_for_status()
        customer_data = response.json()
        
        email = customer_data.get("email")
        if not email:
            raise ValueError("Email not found in customer data")

        return email
    # -------------------- Customer Group Methods --------------------
    @staticmethod
    def get_customerGroup_id_by_name(group_name):
        if not group_name:
            raise ValueError("Group name cannot be empty")

        if group_name in ApiClientHelper.group_id_cache:
            return ApiClientHelper.group_id_cache[group_name]

        url = f"{ApiClientHelper.base_url}/rest/V1/customerGroups/search"
        params = {
            "searchCriteria[filter_groups][0][filters][0][field]": "code",
            "searchCriteria[filter_groups][0][filters][0][value]": group_name,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq"
        }

        response = requests.get(url, headers=ApiClientHelper.headers, params=params)
        response.raise_for_status()
        items = response.json().get("items", [])
        
        if not items:
            raise ValueError(f"No customer group found for '{group_name}'")

        group_id = items[0].get("id")
        if not group_id:
            raise ValueError("Group ID not found in response")

        ApiClientHelper.group_id_cache[group_name] = group_id
        return group_id

    @staticmethod
    def get_customer_group_name(customer_group_id):
        if not customer_group_id:
            raise ValueError("Customer group ID cannot be empty")

        url = f"{ApiClientHelper.base_url}/rest/V1/customerGroups/{customer_group_id}"
        response = requests.get(url, headers=ApiClientHelper.headers)
        response.raise_for_status()
        group_data = response.json()
        
        group_name = group_data.get("code")
        if not group_name:
            raise ValueError("Group name not found in response")

        return group_name
    # -------------------- Company Methods --------------------
    @staticmethod
    def get_company_id_by_customer_group_id(customer_group_id):
        if not customer_group_id:
            raise ValueError("Customer group ID cannot be empty")

        url = f"{ApiClientHelper.base_url}/rest/V1/amcompany/company/all"
        params = {
        "searchCriteria[filterGroups][0][filters][0][field]": "customer_group_id",
        "searchCriteria[filterGroups][0][filters][0][value]": str(customer_group_id),
        "searchCriteria[filterGroups][0][filters][0][conditionType]": "eq",
        "withExtensions": "true"
         }

        response = requests.get(url, headers=ApiClientHelper.headers, params=params)
        response.raise_for_status()
        data = response.json()
    
        items = data.get("items", [])
        if not items:
            raise ValueError(f"No company found for customer group ID: {customer_group_id}")

    # You can return multiple company IDs if needed
        company_ids = [company.get("id") for company in items if company.get("id")]

        if not company_ids:
            raise ValueError("Company ID(s) not found in response")

        return company_ids

        

    @staticmethod
    def get_address_id_by_default_type(email, default_type):
        if not email:
            raise ValueError("Email cannot be empty")
        if default_type not in ["shipping", "billing"]:
            raise ValueError("Invalid address type, must be 'shipping' or 'billing'")

        key = (email, default_type)
        if key in ApiClientHelper.address_id_cache:
            return ApiClientHelper.address_id_cache[key]

        customer_id = ApiClientHelper.get_customer_id_by_email(email)
        url = f"{ApiClientHelper.base_url}/rest/V1/customers/{customer_id}"
        
        response = requests.get(url, headers=ApiClientHelper.headers)
        response.raise_for_status()
        
        customer_data = response.json()
        addresses = customer_data.get("addresses", [])
        
        for address in addresses:
            if address.get("default_" + default_type):
                address_id = address.get("id")
                if not address_id:
                    raise ValueError("Address ID not found in response")
                
                ApiClientHelper.address_id_cache[key] = address_id
                return address_id

        raise ValueError(f"No default {default_type} address found for {email}")
    
    @staticmethod
    def check_payload_status(payload_type, payload):
        """
        Compare given payload with existing data in Magento.

        Returns:
            -1 → Payload does not exist in Magento (needs create)
             0 → Payload exists and is up-to-date (skip)
             1 → Payload exists but is different (needs update)

        Raises:
            ValueError: For invalid inputs or missing required fields
            requests.exceptions.RequestException: For API call failures
        """
        if not payload_type:
            raise ValueError("Payload type cannot be empty")
        if not payload:
            raise ValueError("Payload cannot be empty")

        if payload_type == "customer":
            email = payload.get("email")
            if not email:
                raise ValueError("Customer payload missing email")

            try:
                customer_id = ApiClientHelper.get_customer_id_by_email(email)
            except ValueError:
                return -1

            url = f"{ApiClientHelper.base_url}/rest/V1/customers/{customer_id}"
            response = requests.get(url, headers=ApiClientHelper.headers)
            response.raise_for_status()
            existing_data = response.json()

            for key, value in payload.items():
                if key == "custom_attributes":
                    existing_attrs = {attr["attribute_code"]: attr["value"]
                                    for attr in existing_data.get("custom_attributes", [])}
                    for attr in value:
                        code = attr.get("attribute_code")
                        val = attr.get("value")
                        if existing_attrs.get(code) != val:
                            return 1
                else:
                    if existing_data.get(key) != value:
                        return 1
            return 0

        elif payload_type in ["shipping_address", "billing_address"]:
            default_type = "shipping" if payload_type == "shipping_address" else "billing"
            def extract_custom_attribute(payload, attribute_code):
                for attr in payload.get("custom_attributes", []):
                    if attr.get("attribute_code") == attribute_code:
                        return attr.get("value")
                return None
            email = extract_custom_attribute(payload, "email_contact")

            if not email:
                raise ValueError(f"{payload_type} payload missing email")

            try:
                address_id = ApiClientHelper.get_address_id_by_default_type(email, default_type)
            except ValueError:
                return -1

            url = f"{ApiClientHelper.base_url}/rest/V1/customers/addresses/{address_id}"
            response = requests.get(url, headers=ApiClientHelper.headers)
            response.raise_for_status()
            existing_data = response.json()
            for key, value in payload.items():
                if isinstance(value, list):
                    value = remove_none(value)

                if key == "region":
                    existing_region = existing_data.get("region", {}).get("region")
                    incoming_region = value.get("region", {})
                    if existing_region != incoming_region:
                        return 1
                elif key == "email":
                    continue
                elif existing_data.get(key) != value:
                    return 1
            return 0

        elif payload_type == "customer_group":
            group_code = payload.get("code")
            if not group_code:
                raise ValueError("customer_group payload missing 'code'")

            try:
                group_id = ApiClientHelper.get_customerGroup_id_by_name(group_code)
            except ValueError:
                return -1

            url = f"{ApiClientHelper.base_url}/rest/V1/customerGroups/{group_id}"
            response = requests.get(url, headers=ApiClientHelper.headers)
            response.raise_for_status()
            existing_data = response.json()

            for key, value in payload.items():
                if existing_data.get(key) != value:
                    return 1
            return 0

        elif payload_type == "company":
            customer_group_id = payload.get("customer_group_id")
            if not customer_group_id:
                raise ValueError("Company payload missing 'customer_group_id'")

            try:
        # Directly get the single company ID
               company_id = ApiClientHelper.get_company_id_by_customer_group_id(customer_group_id)
            except Exception:
                return -1  # Company not found

            try:
               from core.api_client import MagentoAPIClient # Lazy import to avoid circular dependency
               existing_data = MagentoAPIClient.get_company(company_id)
            except Exception:
               return -1  # Treat as non-existent if retrieval fails

    # Compare top-level fields
            for key, value in payload.items():
                if value is None:
                    continue

                if key == "extension_attributes":
                   existing_ext = existing_data.get("extension_attributes", {})
                   new_ext = value or {}

            # Compare amcompany_custom_attributes deeply
                   if "amcompany_custom_attributes" in new_ext:
                        existing_custom_attrs = existing_ext.get("amcompany_custom_attributes", {})
                        for attr_key, attr_val in new_ext["amcompany_custom_attributes"].items():
                            if existing_custom_attrs.get(attr_key) != attr_val:
                               return 1
                elif key == "street":
                    existing_street = existing_data.get("street", [])
            # Clean up empty strings for fair comparison
                    if [line for line in value if line] != [line for line in existing_street if line]:
                       return 1
                else:
                    if existing_data.get(key) != value:
                       return 1

            return 0

        else:
            raise ValueError(f"Unknown payload type: {payload_type}")

    @staticmethod
    def clear_cache():
        ApiClientHelper.customer_id_cache.clear()
        ApiClientHelper.group_id_cache.clear()
        ApiClientHelper.company_id_cache.clear()
        ApiClientHelper.address_id_cache.clear()