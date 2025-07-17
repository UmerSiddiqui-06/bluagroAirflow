import os
import requests
from dotenv import load_dotenv
from utils.logger import setup_logger

# Load .env variables
load_dotenv()

class ApiHelper:
    logger = setup_logger('magento_api_helper.log')
    logger.info("Initializing ApiHelper")

    base_url = os.getenv("BASE_URL")
    token = os.getenv("TOKEN")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    # Class-level caches
    customer_id_cache = {}
    group_id_cache = {}
    company_id_cache = {}
    address_id_cache = {}

    @staticmethod
    def contact_email_to_customer_id(email):
        ApiHelper.logger.info(f"Looking up customer ID for email: {email}")

        if email in ApiHelper.customer_id_cache:
            ApiHelper.logger.debug("Found in cache")
            return ApiHelper.customer_id_cache[email]

        url = f"{ApiHelper.base_url}/rest/V1/customers/search"
        params = [
            ("searchCriteria[filter_groups][0][filters][0][field]", "email"),
            ("searchCriteria[filter_groups][0][filters][0][value]", email),
            ("searchCriteria[filter_groups][0][filters][0][condition_type]", "eq")
        ]

        try:
            response = requests.get(url, headers=ApiHelper.headers, params=params)
            response.raise_for_status()
            data = response.json()
            items = data.get("items", [])
            if items:
                customer_id = items[0].get("id")
                ApiHelper.customer_id_cache[email] = customer_id
                ApiHelper.logger.info(f"Customer ID for {email}: {customer_id}")
                return customer_id
            else:
                ApiHelper.logger.warning(f"No customer found for email: {email}")
                return None
        except requests.exceptions.RequestException as e:
            ApiHelper.logger.error(f"API error: {e}")
            return None

    @staticmethod
    def CustomerSubFamily_caption_to_CustomerGroup_id(group_name):
        ApiHelper.logger.info(f"Looking up group ID for caption: {group_name}")

        if group_name in ApiHelper.group_id_cache:
            ApiHelper.logger.debug("Found in cache")
            return ApiHelper.group_id_cache[group_name]

        url = f"{ApiHelper.base_url}/rest/V1/customerGroups/search"
        params = {
            "searchCriteria[filter_groups][0][filters][0][field]": "code",
            "searchCriteria[filter_groups][0][filters][0][value]": group_name,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq"
        }

        try:
            response = requests.get(url, headers=ApiHelper.headers, params=params)
            response.raise_for_status()
            items = response.json().get("items", [])
            if items:
                group_id = items[0].get("id")
                ApiHelper.group_id_cache[group_name] = group_id
                ApiHelper.logger.info(f"Group ID for '{group_name}': {group_id}")
                return group_id
            else:
                ApiHelper.logger.warning(f"No customer group found for '{group_name}'")
                return None
        except requests.exceptions.RequestException as e:
            ApiHelper.logger.error(f"Error fetching customer group ID: {e}")
            return None

    @staticmethod
    def customer_siren_to_company_id(siren):
        ApiHelper.logger.info(f"Looking up company ID for SIREN: {siren}")

        if siren in ApiHelper.company_id_cache:
            ApiHelper.logger.debug("Found in cache")
            return ApiHelper.company_id_cache[siren]

        # TODO: Replace this with real API logic for company lookup
        company_id = None
        if company_id:
            ApiHelper.company_id_cache[siren] = company_id
            ApiHelper.logger.info(f"Company ID: {company_id}")
        else:
            ApiHelper.logger.warning(f"No company found for SIREN: {siren}")
        return company_id

    @staticmethod
    def address_default_to_address_id(email, default_type):
        ApiHelper.logger.info(f"Looking up {default_type} address ID for: {email}")
        key = (email, default_type)

        if key in ApiHelper.address_id_cache:
            ApiHelper.logger.debug("Found in cache")
            return ApiHelper.address_id_cache[key]

        customer_id = ApiHelper.contact_email_to_customer_id(email)
        if not customer_id:
            ApiHelper.logger.warning(f"No customer found for email: {email}")
            return None

        url = f"{ApiHelper.base_url}/rest/V1/customers/{customer_id}"
        try:
            response = requests.get(url, headers=ApiHelper.headers)
            response.raise_for_status()
            customer_data = response.json()
            addresses = customer_data.get("addresses", [])

            for address in addresses:
                if address.get("default_" + default_type):
                    address_id = address.get("id")
                    ApiHelper.address_id_cache[key] = address_id
                    ApiHelper.logger.info(f"Address ID found: {address_id}")
                    return address_id

            ApiHelper.logger.warning(f"No default '{default_type}' address found for {email}")
            return None
        except requests.exceptions.RequestException as e:
            ApiHelper.logger.error(f"Error fetching customer data: {e}")
            return None
    

    @staticmethod
    def check_payload_status(payload_type, payload):
        """
        Compare given payload with existing data in Magento.

        Returns:
            -1 → Payload does not exist in Magento (needs create)
             0 → Payload exists and is up-to-date (skip)
             1 → Payload exists but is different (needs update)
        """
        try:
            if payload_type == "customer":
                email = payload.get("email")
                if not email:
                    ApiHelper.logger.error("Customer payload missing email.")
                    return -1

                customer_id = ApiHelper.contact_email_to_customer_id(email)
                if not customer_id:
                    return -1

                url = f"{ApiHelper.base_url}/rest/V1/customers/{customer_id}"
                response = requests.get(url, headers=ApiHelper.headers)
                if response.status_code != 200:
                    ApiHelper.logger.warning(f"Customer ID {customer_id} not found.")
                    return -1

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
                email = payload.get("email")
                if not email:
                    ApiHelper.logger.error(f"{payload_type} payload missing email.")
                    return -1

                address_id = ApiHelper.address_default_to_address_id(email, default_type)
                if not address_id:
                    return -1

                url = f"{ApiHelper.base_url}/rest/V1/customers/addresses/{address_id}"
                response = requests.get(url, headers=ApiHelper.headers)
                if response.status_code != 200:
                    ApiHelper.logger.warning(f"Address ID {address_id} not found.")
                    return -1

                existing_data = response.json()

                for key, value in payload.items():
                    if key == "email":  # skip email used for lookup
                        continue
                    if existing_data.get(key) != value:
                        return 1
                return 0

            elif payload_type == "group":
                group_code = payload.get("code")
                if not group_code:
                    ApiHelper.logger.error("Group payload missing 'code'.")
                    return -1

                group_id = ApiHelper.CustomerSubFamily_caption_to_CustomerGroup_id(group_code)
                if not group_id:
                    return -1

                url = f"{ApiHelper.base_url}/rest/V1/customerGroups/{group_id}"
                response = requests.get(url, headers=ApiHelper.headers)
                if response.status_code != 200:
                    ApiHelper.logger.warning(f"Group ID {group_id} not found.")
                    return -1

                existing_data = response.json()

                for key, value in payload.items():
                    if existing_data.get(key) != value:
                        return 1
                return 0

            elif payload_type == "company":
                ApiHelper.logger.info("Company payload comparison not yet implemented.")
                return -1

            else:
                ApiHelper.logger.error(f"Unknown payload type: {payload_type}")
                return -1

        except Exception as e:
            ApiHelper.logger.error(f"Error in check_payload_status: {e}")
            return -1



    @staticmethod
    def clear_cache():
        ApiHelper.logger.info("Clearing all caches")
        ApiHelper.customer_id_cache.clear()
        ApiHelper.group_id_cache.clear()
        ApiHelper.company_id_cache.clear()
        ApiHelper.address_id_cache.clear()


#to call this 
# from api_helper import ApiHelper

# if __name__ == "__main__":
#     email = "quenting@6tematik.fr"
#     group = "Wholesale"

#     customer_id = ApiHelper.contact_email_to_customer_id(email)
#     group_id = ApiHelper.CustomerSubFamily_caption_to_CustomerGroup_id(group)
#     address_id = ApiHelper.address_default_to_address_id(email, "shipping")

#     print(f"Customer ID: {customer_id}")
#     print(f"Group ID: {group_id}")
#     print(f"Shipping Address ID: {address_id}")
