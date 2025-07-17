import requests
import logging
import os
from dotenv import load_dotenv

# Load .env file
load_dotenv()

def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']

def setup_logger(log_file='logs/magento_api_client_wrapper.log'):
    logger = logging.getLogger("APIClientWrapper")
    logger.setLevel(logging.DEBUG)

    # Prevent multiple handlers in repeated runs
    if logger.hasHandlers():
        logger.handlers.clear()

    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    logging_enabled = str_to_bool(os.getenv("LOGGING", "false"))
    console_enabled = str_to_bool(os.getenv("CONSOLELOGGING", "false"))

    if logging_enabled:
        # File handler (always if LOGGING is true)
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


class Apiclient_wrapper:
    def __init__(self):
        self.logger = setup_logger()
        self.logger.info("Initializing Apiclient_wrapper")

        self.customer_id_cache = {}
        self.group_id_cache = {}
        self.company_id_cache = {}
        self.address_id_cache = {}

        self.base_url = os.getenv("BASE_URL")
        self.token = os.getenv("TOKEN")
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

    def contact_email_to_customer_id(self, email):
        self.logger.info(f"Looking up customer ID for email: {email}")

        if email in self.customer_id_cache:
            self.logger.debug("Found in cache")
            return self.customer_id_cache[email]

        url = f"{self.base_url}/rest/V1/customers/search"
        params = [
            ("searchCriteria[filter_groups][0][filters][0][field]", "email"),
            ("searchCriteria[filter_groups][0][filters][0][value]", email),
            ("searchCriteria[filter_groups][0][filters][0][condition_type]", "eq")
        ]

        try:
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            data = response.json()
            items = data.get("items", [])
            if items:
                customer_id = items[0].get("id")
                self.customer_id_cache[email] = customer_id
                self.logger.info(f"Customer ID for {email}: {customer_id}")
                return customer_id
            else:
                self.logger.warning(f"No customer found for email: {email}")
                return None
        except requests.exceptions.RequestException as e:
            self.logger.error(f"API error: {e}")
            return None

    def CustomerSubFamily_caption_to_CustomerGroup_id(self, group_name):
        self.logger.info(f"Looking up group ID for caption: {group_name}")

        if group_name in self.group_id_cache:
            self.logger.debug("Found in cache")
            return self.group_id_cache[group_name]

        url = f"{self.base_url}/rest/V1/customerGroups/search"
        params = {
            "searchCriteria[filter_groups][0][filters][0][field]": "code",
            "searchCriteria[filter_groups][0][filters][0][value]": group_name,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq"
        }

        try:
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            items = response.json().get("items", [])
            if items:
                group_id = items[0].get("id")
                self.group_id_cache[group_name] = group_id
                self.logger.info(f"Group ID for '{group_name}': {group_id}")
                return group_id
            else:
                self.logger.warning(f"No customer group found for '{group_name}'")
                return None
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Error fetching customer group ID: {e}")
            return None

    def customer_siren_to_company_id(self, siren):
        self.logger.info(f"Looking up company ID for SIREN: {siren}")

        if siren in self.company_id_cache:
            self.logger.debug("Found in cache")
            return self.company_id_cache[siren]

        company_id = None  # TODO: Replace with real API logic
        if company_id:
            self.company_id_cache[siren] = company_id
            self.logger.info(f"Company ID: {company_id}")
        else:
            self.logger.warning(f"No company found for SIREN: {siren}")
        return company_id

    def address_default_to_address_id(self, email, default_type):
        self.logger.info(f"Looking up {default_type} address ID for: {email}")
        key = (email, default_type)

        if key in self.address_id_cache:
            self.logger.debug("Found in cache")
            return self.address_id_cache[key]

        customer_id = self.contact_email_to_customer_id(email)
        if not customer_id:
            self.logger.warning(f"No customer found for email: {email}")
            return None

        url = f"{self.base_url}/rest/V1/customers/{customer_id}"
        try:
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            customer_data = response.json()
            addresses = customer_data.get("addresses", [])

            for address in addresses:
                if address.get("default_" + default_type):
                    address_id = address.get("id")
                    self.address_id_cache[key] = address_id
                    self.logger.info(f"Address ID found: {address_id}")
                    return address_id

            self.logger.warning(f"No default '{default_type}' address found for {email}")
            return None
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Error fetching customer data: {e}")
            return None

    def clear_cache(self):
        self.logger.info("Clearing all caches")
        self.customer_id_cache.clear()
        self.group_id_cache.clear()
        self.company_id_cache.clear()
        self.address_id_cache.clear()


if __name__ == "__main__":
    client = Apiclient_wrapper()
    customer_id = client.contact_email_to_customer_id("quenting@6tematik.fr")
    group_id = client.CustomerSubFamily_caption_to_CustomerGroup_id("Wholesale")
    address_id = client.address_default_to_address_id("quenting@6tematik.fr", "shipping")

