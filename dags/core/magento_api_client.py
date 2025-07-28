import os
import json
import requests
from dotenv import load_dotenv
from utils.list_utils import remove_none
# Load environment variables
load_dotenv()

class MagentoAPIClient:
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

    # ----------------------------------------Company Methods ------------------------------------------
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
        company_ids = MagentoAPIClient.get_company_id_by_customer_group_id(customer_group_id)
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

    @staticmethod
    def get_company_id_by_customer_group_id(customer_group_id):
        if not customer_group_id:
            raise ValueError("Customer group ID cannot be empty")

        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company/all"
        params = {
        "searchCriteria[filterGroups][0][filters][0][field]": "customer_group_id",
        "searchCriteria[filterGroups][0][filters][0][value]": str(customer_group_id),
        "searchCriteria[filterGroups][0][filters][0][conditionType]": "eq",
        "withExtensions": "true"
         }

        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)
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
    def get_companies(time: str = None):
        """
        Fetch all companies with specific fields if no time filter is passed.
        If `time` is passed, returns None (filtering not implemented yet).

        Args:
            time (str, optional): Timestamp string to filter modified companies. Currently unused.

        Returns:
            List[Dict] | None: Each dict contains 'customer_group_id', 'legal_name', 'vat_id', 'siren' or None if time is passed.
        """
        if time:
            return None

        # Step 1: Fetch all company IDs
        url = f"{MagentoAPIClient.base_url}/rest/V1/amcompany/company/all"
        params = {
            "searchCriteria[filter_groups]": ""
        }

        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)
        if response.status_code != 200:
            raise Exception(f"❌ Failed to fetch company list: {response.status_code} - {response.text}")

        data = response.json()
        company_ids = [item.get("company_id") for item in data.get("items", []) if item.get("company_id")]

        companies = []

        # Step 2: Fetch full details for each company
        for company_id in company_ids:
            company_data = MagentoAPIClient.get_company(company_id)  # will raise Exception if fails

            # Step 3: Extract siren from amcompany_custom_attributes
            siren_value = ""
            custom_attr_str = company_data.get("extension_attributes", {}).get("amcompany_custom_attributes", "")
            if custom_attr_str:
                try:
                    custom_attrs = json.loads(custom_attr_str)
                    if isinstance(custom_attrs, dict):
                        siren_value = next(iter(custom_attrs.values()), "")
                except json.JSONDecodeError as e:
                    raise Exception(f"❌ Failed to parse amcompany_custom_attributes for company {company_id}: {e}")

            company_info = {
                "customer_group_id": str(company_data.get("customer_group_id", "")),
                "legal_name": company_data.get("legal_name", ""),
                "vat_id": company_data.get("vat_tax_id", ""),
                "siren": siren_value
            }

            companies.append(company_info)

        return companies


    # --------------------------------------- Customer Methods ------------------------------------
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
        # Step 1: Extract contact ID from payload's custom_attributes
        contact_id = MagentoAPIClient.get_customer_contact_id(updated_payload)
        if not contact_id:
            raise Exception("id_contact_ebp not found in customer payload.")

        # Step 2: Get full customer data using contact ID
        existing_customer_data = MagentoAPIClient.get_customer_data_by_contact_id(contact_id)
        if not existing_customer_data:
            raise Exception(f"No customer found for id_contact_ebp: {contact_id}")

        customer_id = existing_customer_data.get("id")
        if not customer_id:
            raise Exception("Customer ID missing in returned customer data.")

        # Step 3: Merge custom_attributes properly
        if "custom_attributes" in updated_payload:
            existing_custom_attrs = {
                attr["attribute_code"]: attr["value"]
                for attr in existing_customer_data.get("custom_attributes", [])
            }

            new_custom_attrs = {
                attr["attribute_code"]: attr["value"]
                for attr in updated_payload.get("custom_attributes", [])
            }

            # Merge and update
            existing_custom_attrs.update(new_custom_attrs)

            # Convert back to list of dicts
            existing_customer_data["custom_attributes"] = [
                {"attribute_code": k, "value": v}
                for k, v in existing_custom_attrs.items()
            ]

            updated_payload.pop("custom_attributes", None)

        # Step 4: Merge other fields (excluding id)
        for key, value in updated_payload.items():
            if key != "id":  # don't overwrite the ID
                existing_customer_data[key] = value

        # Step 5: Send update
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
    def get_customer_id_by_contact_id(contact_id):
        if not contact_id:
            raise ValueError("Contact ID (id_contact_ebp) cannot be empty")

        if contact_id in MagentoAPIClient.customer_id_cache:
            return MagentoAPIClient.customer_id_cache[contact_id]

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/search"
        params = [
            ("searchCriteria[filter_groups][0][filters][0][field]", "id_contact_ebp"),
            ("searchCriteria[filter_groups][0][filters][0][value]", contact_id),
            ("searchCriteria[filter_groups][0][filters][0][condition_type]", "eq")
        ]

        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)
        response.raise_for_status()

        data = response.json()
        items = data.get("items", [])

        if not items:
            raise ValueError(f"No customer found with id_contact_ebp = {contact_id}")

        customer_id = items[0].get("id")
        if not customer_id:
            raise ValueError("Customer ID not found in response")

        MagentoAPIClient.customer_id_cache[contact_id] = customer_id
        return customer_id
    

    @staticmethod
    def get_customer_data_by_contact_id(contact_id):
        if not contact_id:
            raise ValueError("Contact ID (id_contact_ebp) cannot be empty")

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/search"
        params = [
            ("searchCriteria[filter_groups][0][filters][0][field]", "id_contact_ebp"),
            ("searchCriteria[filter_groups][0][filters][0][value]", contact_id),
            ("searchCriteria[filter_groups][0][filters][0][condition_type]", "eq")
        ]

        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)
        response.raise_for_status()

        data = response.json()
        items = data.get("items", [])

        if not items:
            raise ValueError(f"No customer found with id_contact_ebp = {contact_id}")

        return items[0]  # Full customer data as dict



    @staticmethod
    def get_customer_contact_id(payload):
        if not payload:
            raise ValueError("Customer payload cannot be empty.")

        custom_attributes = payload.get("custom_attributes", [])
        for attr in custom_attributes:
            if attr.get("attribute_code") == "id_contact_ebp":
                return attr.get("value")

        raise ValueError("id_contact_ebp not found in customer payload.")


    @staticmethod
    def get_customers(updated_after: str = None):#done
        """
        Fetch customers. If `updated_after` is provided, fetch only those modified since that datetime.
        Otherwise, fetch all customers.

        Returns:
            List[Dict]: List of cleaned customer records
        """

        def extract_address(address):
            return {
                "street[0]": address.get("street", [""])[0] if len(address.get("street", [])) > 0 else "",
                "street[1]": address.get("street", ["", ""])[1] if len(address.get("street", [])) > 1 else "",
                "street[2]": address.get("street", ["", "", ""])[2] if len(address.get("street", [])) > 2 else "",
                "street[3]": address.get("street", ["", "", "", ""])[3] if len(address.get("street", [])) > 3 else "",
                "postcode": address.get("postcode", ""),
                "city": address.get("city", ""),
                "region": address.get("region", {}).get("region", ""),
                "country_id": address.get("country_id", ""),
                "telephone": address.get("telephone", "")
            }

        def extract_customer_fields(customer):
            shipping_address = {}
            billing_address = {}

            for addr in customer.get("addresses", []):
                extracted = extract_address(addr)
                if addr.get("default_shipping"):
                    shipping_address = extracted
                if addr.get("default_billing"):
                    billing_address = extracted

            custom_attrs = {
                attr["attribute_code"]: attr["value"]
                for attr in customer.get("custom_attributes", [])
            }

            return {
                "prefix": customer.get("prefix", ""),
                "firstname": customer.get("firstname", ""),
                "lastname": customer.get("lastname", ""),
                "fax": customer.get("fax", ""),
                "email": customer.get("email", ""),
                "modalite_paiement": custom_attrs.get("modalite_paiement", ""),
                "franco_port": custom_attrs.get("franco_port", ""),
                "isMainDelivery": shipping_address,
                "isMainInvoice": billing_address
            }

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/search"
        customers = []
        page = 1
        page_size = 100

        while True:
            params = [
                ("searchCriteria[pageSize]", page_size),
                ("searchCriteria[currentPage]", page)
            ]

            if updated_after:
                params.extend([
                    ("searchCriteria[filter_groups][0][filters][0][field]", "updated_at"),
                    ("searchCriteria[filter_groups][0][filters][0][value]", updated_after),
                    ("searchCriteria[filter_groups][0][filters][0][condition_type]", "gt")
                ])

            response = requests.get(url, headers=MagentoAPIClient.headers, params=params)
            if response.status_code != 200:
                raise Exception(f"❌ Failed to fetch customers on page {page}: {response.status_code} - {response.text}")

            data = response.json()
            items = data.get("items", [])
            if not items:
                break

            for customer in items:
                customers.append(extract_customer_fields(customer))

            if len(items) < page_size:
                break
            page += 1

        return customers
    
    @staticmethod
    def delete_customer(customer_id):
        
        if not customer_id:
            raise ValueError("Customer ID cannot be empty.")

        url = f"{MagentoAPIClient.base_url}/rest/V1/customers/{customer_id}"
        response = requests.delete(url, headers=MagentoAPIClient.headers)

        if response.status_code == 200:
            return {"message": f"✅ Customer with ID {customer_id} deleted successfully."}
        else:
            raise Exception(f"❌ Failed to delete customer: {response.status_code} - {response.text}")



# --------------------------------------------Address Methods -------------------------------

    @staticmethod
    def update_address_of_customer(updated_payload):###helper fucntion for create and update
        customer_id = updated_payload.get("id")

        if not customer_id:
            raise Exception("customer_id is required but missing in payload.")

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

        if not customer_id:
            raise Exception("Customer ID is required in the payload.")

        # Step 1: Get full customer profile using customer_id
        try:
            customer_data = MagentoAPIClient.get_customer(customer_id)
        except Exception as e:
            raise Exception(f"Failed to retrieve customer profile: {e}")

        # Step 2: Get default types to update
        default_types = []
        if updated_address_payload.get("default_shipping"):
            default_types.append("shipping")
        if updated_address_payload.get("default_billing"):
            default_types.append("billing")
        if not default_types:
            raise Exception("Address must be marked as either default_shipping or default_billing.")

        # Step 3: Get default address ID(s) using customer_id directly
        address_ids_to_update = []
        for default_type in default_types:
            try:
                addr_id = MagentoAPIClient.get_address_id_by_default_type(customer_id, default_type)
            except Exception as e:
                raise Exception(f"Could not find default {default_type} address for customer ID: {customer_id} — {e}")
            address_ids_to_update.append((default_type, addr_id))

        # Step 4: Update address(es) in-place
        found = False
        for default_type, addr_id in address_ids_to_update:
            for i, addr in enumerate(customer_data.get("addresses", [])):
                if addr.get("id") == addr_id:
                    updated_address = addr.copy()
                    updated_address.update(updated_address_payload)
                    updated_address.pop("customer_id", None)
                    updated_address["id"] = addr_id  # Ensure ID stays the same
                    customer_data["addresses"][i] = updated_address

                    # Set default reference in root customer object
                    if default_type == "billing":
                        customer_data["default_billing"] = addr_id
                    if default_type == "shipping":
                        customer_data["default_shipping"] = addr_id
                    found = True

        if not found:
            raise Exception(f"No matching default address found to update.")

        # Step 5: Update customer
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
    def get_address_id_by_default_type(customer_id, default_type):
        if not customer_id:
            raise ValueError("Customer ID cannot be empty")
        if default_type not in ["shipping", "billing"]:
            raise ValueError("Invalid address type, must be 'shipping' or 'billing'")

        key = (customer_id, default_type)
        if key in MagentoAPIClient.address_id_cache:
            return MagentoAPIClient.address_id_cache[key]

        # Fetch full customer data using customer ID
        customer_data = MagentoAPIClient.get_customer(customer_id)
        addresses = customer_data.get("addresses", [])

        for address in addresses:
            if address.get(f"default_{default_type}"):
                address_id = address.get("id")
                if not address_id:
                    raise ValueError("Address ID not found in response")

                MagentoAPIClient.address_id_cache[key] = address_id
                return address_id

        raise ValueError(f"No default {default_type} address found for customer_id: {customer_id}")

 
    # ------------------------------------- Customer Group Methods ----------------------------------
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
        group_id = MagentoAPIClient.get_customerGroup_id_by_name(group_code)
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
    def get_customerGroup_id_by_name(group_name):
        if not group_name:
            raise ValueError("Group name cannot be empty")

        if group_name in MagentoAPIClient.group_id_cache:
            return MagentoAPIClient.group_id_cache[group_name]

        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/search"
        params = {
            "searchCriteria[filter_groups][0][filters][0][field]": "code",
            "searchCriteria[filter_groups][0][filters][0][value]": group_name,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq"
        }

        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)
        response.raise_for_status()
        items = response.json().get("items", [])
        
        if not items:
            raise ValueError(f"No customer group found for '{group_name}'")

        group_id = items[0].get("id")
        if not group_id:
            raise ValueError("Group ID not found in response")

        MagentoAPIClient.group_id_cache[group_name] = group_id
        return group_id

    @staticmethod
    def get_customer_group_name(customer_group_id):
        if not customer_group_id:
            raise ValueError("Customer group ID cannot be empty")

        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/{customer_group_id}"
        response = requests.get(url, headers=MagentoAPIClient.headers)
        response.raise_for_status()
        group_data = response.json()
        
        group_name = group_data.get("code")
        if not group_name:
            raise ValueError("Group name not found in response")

        return group_name

    
    @staticmethod
    def get_customer_groups(time=None):
        """
        Fetch all customer groups (subfamilies) if no time filter is passed.
        If `time` is passed, returns None for now.

        Args:
            time (str, optional): Timestamp string to filter modified groups. Currently unused.

        Returns:
            List[Dict] | None: List of dicts with 'Caption' keys or None if time is passed.
        """
        if time:
            return None

        url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/search"
        params = {
            "searchCriteria[filter_groups]": ""
        }

        response = requests.get(url, headers=MagentoAPIClient.headers, params=params)
        if response.status_code != 200:
            raise Exception(f"❌ Failed to fetch customer groups: {response.status_code} - {response.text}")

        data = response.json()
        groups = data.get("items", [])
        return [{"Caption": group["code"]} for group in groups if "code" in group]



 # ------------------------------------ reference Methods ------------------------------------------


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
   
    @staticmethod
    def get_customer_reference(payload):
        """
        Retrieve a specific customer reference using id_client and sku_produit from the payload.

        Payload format:
        {
            "id_client": "123",
            "sku_produit": "ABC123",
            "value": "XYZ"  # optional, not used in lookup
        }
        """
        client_id = payload.get("id_client")
        product_sku = payload.get("sku_produit")

        if not client_id or not product_sku:
            raise ValueError("Payload must include both 'id_client' and 'sku_produit'.")

        handle = f"{client_id}-{product_sku}"
        url = f"{MagentoAPIClient.base_url}/rest/V1/bleuagro/reference/{handle}"

        response = requests.get(url, headers=MagentoAPIClient.headers)

        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return {"error": "Reference not found", "status_code": 404}
        else:
            raise Exception(f"Failed to fetch customer reference: {response.status_code} - {response.text}")


    @staticmethod
    def get_customer_references(updated_after=None):
        """
        Fetch customer product references.
        If `updated_after` is provided, fetch only those modified after that timestamp.
        Otherwise, fetch all references.

        Returns:
            List[Dict]: List of formatted customer reference entries
        """
        url = f"{MagentoAPIClient.base_url}/rest/V1/bleuagro/reference"
        references = []
        page = 1
        page_size = 100

        while True:
            params = [
                ("searchCriteria[pageSize]", page_size),
                ("searchCriteria[currentPage]", page)
            ]

            if updated_after:
                params.extend([
                    ("searchCriteria[filter_groups][0][filters][0][field]", "updated_at"),
                    ("searchCriteria[filter_groups][0][filters][0][value]", updated_after),
                    ("searchCriteria[filter_groups][0][filters][0][condition_type]", "gt")
                ])

            response = requests.get(url, headers=MagentoAPIClient.headers, params=params)

            if response.status_code != 200:
                raise Exception(f"❌ Failed to fetch references on page {page}: {response.status_code} - {response.text}")

            data = response.json()
            items = data.get("items", [])

            if not items:
                break

            for item in items:
                references.append({
                    "id_client": item.get("id_client"),
                    "sku_produit": item.get("sku_produit"),
                    "value": item.get("value")
                })

            if len(items) < page_size:
                break

            page += 1

        return references


 # ------------------------------------ status Methods -------------------------------------

    @staticmethod
    def check_payload_status(payload_type, payload):
        """
        Compare given payload with existing data in Magento.

        Returns:
            -1 → Payload does not exist in Magento (needs create)
            0 → Payload exists and is up-to-date (skip)
            1 → Payload exists but is different (needs update)
        """
        if not payload_type:
            raise ValueError("Payload type cannot be empty")
        if not payload:
            raise ValueError("Payload cannot be empty")

        if payload_type == "customer":
            try:
                contact_id = MagentoAPIClient.get_customer_contact_id(payload)
            except Exception:
                return -1

            try:
                existing_data = MagentoAPIClient.get_customer_data_by_contact_id(contact_id)
            except Exception:
                return -1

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

            customer_id = payload.get("customer_id")
            if not customer_id:
                raise ValueError(f"{payload_type} payload missing customer_id")

            try:
                address_id = MagentoAPIClient.get_address_id_by_default_type(customer_id, default_type)
            except ValueError:
                return -1

            url = f"{MagentoAPIClient.base_url}/rest/V1/customers/addresses/{address_id}"
            response = requests.get(url, headers=MagentoAPIClient.headers)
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
                elif key == "custom_attributes":
                    existing_attrs = {
                        attr["attribute_code"]: attr["value"]
                        for attr in existing_data.get("custom_attributes", [])
                    }
                    for attr in value:
                        code = attr.get("attribute_code")
                        val = attr.get("value")
                        if existing_attrs.get(code) != val:
                            return 1
                elif existing_data.get(key) != value:
                    return 1
            return 0



        elif payload_type == "customer_group":
            group_code = payload.get("code")
            if not group_code:
                raise ValueError("customer_group payload missing 'code'")

            try:
                group_id = MagentoAPIClient.get_customerGroup_id_by_name(group_code)
            except ValueError:
                return -1

            url = f"{MagentoAPIClient.base_url}/rest/V1/customerGroups/{group_id}"
            response = requests.get(url, headers=MagentoAPIClient.headers)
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
               company_id = MagentoAPIClient.get_company_id_by_customer_group_id(customer_group_id)
            except Exception:
                return -1  # Company not found

            try:
               from core.magento_api_client import MagentoAPIClient # Lazy import to avoid circular dependency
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
        
        elif payload_type == "thirdreferences":
            try:
                existing_data = MagentoAPIClient.get_customer_reference(payload)
                if "error" in existing_data and existing_data["status_code"] == 404:
                    return -1  # Reference not found, needs to be created
            except Exception:
                return -1  # Treat errors as missing reference

            # Compare only the relevant fields
            expected_handle = f"{payload.get('id_client')}-{payload.get('sku_produit')}"
            existing_handle = existing_data.get("handle")

            if existing_handle != expected_handle:
                return 1  # Unexpected mismatch

            if existing_data.get("value") != payload.get("value"):
                return 1  # Value is different → needs update

            return 0  # All good

        else:
            raise ValueError(f"Unknown payload type: {payload_type}")


 # --------------------------------- Cache Methods ---------------------------------------------
    @staticmethod
    def clear_cache():
        MagentoAPIClient.customer_id_cache.clear()
        MagentoAPIClient.group_id_cache.clear()
        MagentoAPIClient.company_id_cache.clear()
        MagentoAPIClient.address_id_cache.clear()
    