import os
import json
import requests
from dotenv import load_dotenv
from app.utils.list_utils import remove_none
from app.utils.logger import logger
from airflow.configuration import conf
# Load environment variables

class MagentoAPIBase:
    @classmethod
    def _get_base_url(cls):
        # Get the base URL from the environment variable  AIRFLOW__API__BASE_URL
        base_url = os.getenv("BASE_URL", "")
        if not base_url:
            logger.error("BASE_URL environment variable is not set.")
            raise Exception()
        return base_url

    @classmethod
    def _get_headers(cls):
        # Get the token from the environment variable AIRFLOW__API__TOKEN
        token = os.getenv("TOKEN", "")
        if not token:
            logger.error("TOKEN environment variable is not set.")
            raise Exception()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

 # ----------------------------------------------Company ------------------------------------------
class Company(MagentoAPIBase):#will update later
    @classmethod
    def create(cls, company_payload):
        url = f"{cls._get_base_url()}/rest/V1/amcompany/company"
        payload = {"company": company_payload}
        response = requests.post(url, headers=cls._get_headers(), json=payload)
        if response.status_code in [200, 201]:
            return response.json()
        else:
            logger.error(f"Failed to create company: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def get_by_id(cls, company_id):
        url = f"{cls._get_base_url()}/rest/V1/amcompany/company/{company_id}"
        params = {"withExtensions": "true"}
        response = requests.get(url, headers=cls._get_headers(), params=params)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to fetch company: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def get_by_id_client_ebp(cls, id_client_ebp_value):#done
        if not id_client_ebp_value:
            logger.error("id_client_ebp_value cannot be empty.")
            raise Exception()

        url = f"{cls._get_base_url()}/rest/V1/amcompany/company/all"
        params = {
            "searchCriteria[filter_groups]": "",
            "withExtensions": "true"
        }
        response = requests.get(url, headers=cls._get_headers(), params=params)
        if response.status_code != 200:
            logger.error(f"Failed to fetch companies: {response.status_code} - {response.text}")
            raise Exception()

        companies = response.json().get("items", [])

        for company in companies:
            extracted_value = cls._extract_id_client_ebp(company)
            if str(extracted_value).strip().lower() == str(id_client_ebp_value).strip().lower():
                return company
        logger.error(f"No company found with id_client_ebp = {id_client_ebp_value}")
        raise Exception()




    @classmethod
    def _extract_id_client_ebp(cls, payload, field_name="_1754292691875_875"):#done
        ext_attrs = payload.get("extension_attributes", {})
        custom_attrs = ext_attrs.get("amcompany_custom_attributes")

        if custom_attrs is None:
            return None

        if isinstance(custom_attrs, str):
            try:
                custom_attrs = json.loads(custom_attrs)
            except json.JSONDecodeError:
                return None
            
        if not isinstance(custom_attrs, dict):
            return None

        return custom_attrs.get(field_name)



    @classmethod
    def update(cls, company_id, final_payload):
        """
        Sends the updated company payload to Magento without doing any comparison logic.
        """
        if not company_id:
            logger.error("company_id is required for update.")
            raise Exception()
        if not final_payload:
            logger.error("final_payload cannot be empty.")
            raise Exception()

        url = f"{cls._get_base_url()}/rest/V1/amcompany/company/{company_id}"
        payload = {"company": final_payload}

        response = requests.put(url, headers=cls._get_headers(), json=payload)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to update company: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def sync(cls, payload):
        try:
            id_client_ebp = cls._extract_id_client_ebp(payload)
            if not id_client_ebp:
                logger.error("Missing id_client_ebp in company payload.")
                raise Exception()
        except Exception:
            cls.create(payload)
            return "Created"

        try:
            existing_company = cls.get_by_id_client_ebp(id_client_ebp)
            company_id = existing_company.get("company_id") or existing_company.get("id")
            if not company_id:
                cls.create(payload)
                return "Created"
        except Exception:
            cls.create(payload)
            return "Created"

        needs_update = False

        for key, value in payload.items():
            if value is None:
                continue

            if key == "extension_attributes":
                existing_ext = existing_company.get("extension_attributes", {}) or {}
                new_ext = value or {}

                if "amcompany_custom_attributes" in new_ext:
                    existing_inner_str = existing_ext.get("amcompany_custom_attributes", "{}")
                    new_inner_str = new_ext.get("amcompany_custom_attributes", "{}")

                    try:
                        existing_inner = json.loads(existing_inner_str) if isinstance(existing_inner_str, str) else existing_inner_str
                    except Exception:
                        existing_inner = {}

                    try:
                        new_inner = json.loads(new_inner_str) if isinstance(new_inner_str, str) else new_inner_str
                    except Exception:
                        new_inner = {}

                    for attr_key, attr_val in new_inner.items():
                        if str(existing_inner.get(attr_key)) != str(attr_val):
                            logger.info(f"Data difference found for field {attr_key} - magento value: {existing_inner.get(attr_key)}, new value: {attr_val}")
                            needs_update = True
                        existing_inner[attr_key] = attr_val

                    existing_ext["amcompany_custom_attributes"] = json.dumps(existing_inner)

                existing_company["extension_attributes"] = existing_ext

            elif key == "street":
                # Convert existing street (which might be a list) to a normalized string for comparison
                existing_street = existing_company.get("street")
                if isinstance(existing_street, list):
                    # Convert list to string by joining non-empty lines with newlines
                    existing_street_normalized = "\n".join([line for line in existing_street if line is not None])                
                else:
                    # It's already a string, just normalize whitespace
                    existing_street_normalized = existing_street
                

                if str(existing_street_normalized) != str(value):
                    logger.info(f"Data difference found for field {key} - magento value: {existing_street_normalized}, new value: {value}")
                    needs_update = True
                    existing_company["street"] = value  # Store the original string value
                else:
                    # Ensure existing value is stored as a properly formatted string
                    if isinstance(existing_street, list):
                        existing_company["street"] = existing_street_normalized

            else:
                if key == "customer_ids":
                    existing_ids = sorted(existing_company.get("customer_ids", []))
                    new_ids = sorted(value)
                    if existing_ids != new_ids:
                        logger.info(f"Data difference found for field {key} - magento value: {existing_ids}, new value: {new_ids}")
                        needs_update = True
                        existing_company[key] = value
                else:
                    if str(existing_company.get(key)) != str(value):
                        logger.info(f"Data difference found for field {key} - magento value: {existing_company.get(key)}, new value: {value}")
                        needs_update = True
                        existing_company[key] = value

        # --- decision ---
        if not needs_update:
            return "Skipped"

        # Call minimal update
        cls.update(company_id, existing_company)
        return "Updated"

    @classmethod
    def get_all(cls, time: str = None):
        url = f"{cls._get_base_url()}/rest/V1/amcompany/company/all"
        params = [("withExtensions", "true")]

        if time:
            params.extend([
                ("searchCriteria[filterGroups][0][filters][0][field]", "updated_at"),
                ("searchCriteria[filterGroups][0][filters][0][value]", time),
                ("searchCriteria[filterGroups][0][filters][0][condition_type]", "gt")
            ])
        else:
            params.append(("searchCriteria[filter_groups]", ""))

        response = requests.get(url, headers=cls._get_headers(), params=params)
        if response.status_code != 200:
            logger.error(f"Failed to fetch company list: {response.status_code} - {response.text}")
            raise Exception()

        return response.json().get("items", [])


    @classmethod
    def delete(cls, company_id):
        if not company_id:
            logger.error("Company ID cannot be empty.")
            raise Exception()

        url = f"{cls._get_base_url()}/rest/V1/amcompany/company/{company_id}"
        response = requests.delete(url, headers=cls._get_headers())

        if response.status_code == 200:
            return {"message": f"Company with ID {company_id} deleted successfully."}
        else:
            logger.error(f"Failed to delete company: {response.status_code} - {response.text}")
            raise Exception()


# ---------------------------------------------- Customer------------------------------------
class Customer(MagentoAPIBase):
    @classmethod
    def create(cls, customer_payload):
        url = f"{cls._get_base_url()}/rest/V1/customers"

        # Remove 'id' if present to avoid Magento treating this as update
        if "id" in customer_payload:
            del customer_payload["id"]

        payload = {"customer": customer_payload}
        existing_attrs = {
            attr["attribute_code"]: attr["value"]
            for attr in payload["customer"].get("custom_attributes", [])
        }

        if "custom_attributes" not in payload["customer"]:
            payload["customer"]["custom_attributes"] = []
        response = requests.post(url, headers=cls._get_headers(), json=payload)
        if response.status_code in [200, 201]:
            return response.json()
        else:
            logger.error(f"Failed to create customer: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def update(cls, customer_id, final_payload):
        """
        Sends the updated customer payload to Magento without doing any comparison logic.
        """
        if not customer_id:
            logger.error("customer_id is required for update.")
            raise Exception()
        if not final_payload:
            logger.error("final_payload cannot be empty.")
            raise Exception()

        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}"
        payload = {"customer": final_payload}

        response = requests.put(url, headers=cls._get_headers(), json=payload)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to update customer: {response.status_code} - {response.text}")
            raise Exception()
    
    @classmethod
    def sync(cls, payload):
        """
        Syncs a customer with Magento.
        - If customer does not exist → create
        - If exists but no changes → skip
        - If exists and has changes → update directly
        """
        existing_customer_data = None
        customer_id = None

        # 1. Try fetch by Magento customer ID
        magento_id = payload.get("id")
        if magento_id is not None:
            try:
                existing_customer_data = cls.get_by_id(magento_id)
                customer_id = magento_id if existing_customer_data else None
            except Exception:
                existing_customer_data = None

        # 2. Fallback: fetch by id_contact_ebp
        if existing_customer_data is None:
            try:
                contact_id = cls._get_contact_id(payload)
            except Exception:
                cls.create(payload)
                return "Created"

            try:
                existing_customer_data = cls.get_by_id_contact_ebp(contact_id)
            except Exception:
                cls.create(payload)
                return "Created"

            customer_id = existing_customer_data.get("id")
            if not customer_id:
                cls.create(payload)
                return "Created"

        # 3. Compare & merge
        needs_update = False

        # Merge custom_attributes
        if "custom_attributes" in payload:
            existing_custom_attrs = {
                attr["attribute_code"]: attr["value"]
                for attr in existing_customer_data.get("custom_attributes", [])
            }
            new_custom_attrs = {
                attr["attribute_code"]: attr["value"]
                for attr in payload.get("custom_attributes", [])
            }

            for code, val in new_custom_attrs.items():
                if str(existing_custom_attrs.get(code)) != str(val):
                    logger.info(f"Data difference found for field: {code} - magento: {existing_custom_attrs.get(code)} - new: {val}")
                    needs_update = True
                existing_custom_attrs[code] = val

            existing_customer_data["custom_attributes"] = [
                {"attribute_code": k, "value": v} for k, v in existing_custom_attrs.items()
            ]

        # Merge other fields
        for key, value in payload.items():
            if key == "id":
                continue  # skip ID
            if key == "custom_attributes":
                continue  # already handled
            if str(existing_customer_data.get(key)) != str(value):
                logger.info(f"Data difference found for field: {key} - magento: {existing_customer_data.get(key)} - new: {value}")
                needs_update = True
                existing_customer_data[key] = value

        # 4. Decide
        if not needs_update:
            return "Skipped"
        if "extension_attributes" in existing_customer_data:
            if "amcompany_attributes" in existing_customer_data["extension_attributes"]:
                existing_customer_data["extension_attributes"].pop("amcompany_attributes")

        # 5. Perform update
        cls.update(customer_id, existing_customer_data)
        return "Updated"

    @classmethod
    def get_by_id(cls, customer_id):
        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}"
        response = requests.get(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to fetch customer: {response.status_code} - {response.text}")
            raise Exception()


    @classmethod
    def get_by_id_contact_ebp(cls, contact_id):
        if not contact_id:
            logger.error("Contact ID (id_contact_ebp) cannot be empty")
            raise Exception()
        url = f"{cls._get_base_url()}/rest/V1/customers/search"
        params = [
            ("searchCriteria[filter_groups][0][filters][0][field]", "id_contact_ebp"),
            ("searchCriteria[filter_groups][0][filters][0][value]", contact_id),
            ("searchCriteria[filter_groups][0][filters][0][condition_type]", "eq")
        ]
        response = requests.get(url, headers=cls._get_headers(), params=params)
        response.raise_for_status()
        data = response.json()
        items = data.get("items", [])
        if not items:
            logger.error(f"No customer found with id_contact_ebp = {contact_id}")
            raise Exception()
        return items[0]

    @classmethod
    def _get_contact_id(cls, payload):
        if not payload:
            logger.error("Customer payload cannot be empty.")
            raise Exception()
        custom_attributes = payload.get("custom_attributes", [])
        for attr in custom_attributes:
            if attr.get("attribute_code") == "id_contact_ebp":
                return attr.get("value")
        logger.error("id_contact_ebp not found in customer payload.")
        raise Exception()
    


    @classmethod
    def get_all(cls, updated_after: str = None):
        url = f"{cls._get_base_url()}/rest/V1/customers/search"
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

            response = requests.get(url, headers=cls._get_headers(), params=params)
            if response.status_code != 200:
                logger.error(f"Failed to fetch customers on page {page}: {response.status_code} - {response.text}")
                raise Exception()

            data = response.json()
            items = data.get("items", [])
            if not items:
                break

            customers.extend(items)

            if len(items) < page_size:
                break
            page += 1

        return customers


    @classmethod
    def delete(cls, customer_id):
        if not customer_id:
            logger.error("Customer ID cannot be empty.")
            raise Exception()
        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}"
        response = requests.delete(url, headers=cls._get_headers())
        if response.status_code == 200:
            return {"message": f"Customer with ID {customer_id} deleted successfully."}
        else:
            logger.error(f"Failed to delete customer: {response.status_code} - {response.text}")
            raise Exception()


# -------------------------------------------------------Address -------------------------------

class Address(MagentoAPIBase):

    @classmethod
    def create(cls, address_payload):
        customer_id = address_payload.get("customer_id")
        try:
            customer_data = Customer.get_by_id(customer_id)
        except Exception as e:
            logger.error(f"Failed to fetch customer details: {e}")
            raise Exception()
        if "addresses" not in customer_data:
            customer_data["addresses"] = []
        address_data = address_payload.copy()
        address_data.pop("customer_id", None)
        customer_data["addresses"].append(address_data)
        try:
            response = cls.update(customer_data)
            return response
        except Exception as e:
            logger.error(f"Failed to update customer with new address: {e}")
            raise Exception()

    @classmethod
    def sync(cls, updated_address_payload):
        customer_id = updated_address_payload.get("customer_id")
        if not customer_id:
            logger.error("Customer ID is required in the payload.")
            raise Exception()

        try:
            customer_data = Customer.get_by_id(customer_id)
        except Exception as e:
            logger.error(f"Failed to fetch customer data: {e}")
            raise Exception()

        if not customer_data:
            logger.error(f"No customer found with ID {customer_id}")
            raise Exception()

        default_types = []
        if updated_address_payload.get("default_shipping"):
            default_types.append("shipping")
        if updated_address_payload.get("default_billing"):
            default_types.append("billing")
        if not default_types:
            logger.error("Address must be marked as either default_shipping or default_billing.")
            raise Exception()

        addresses = customer_data.get("addresses", []) or []
        shipping_ids = [addr.get("id") for addr in addresses if addr.get("default_shipping")]
        billing_ids = [addr.get("id") for addr in addresses if addr.get("default_billing")]

        needs_update = False

        try:
            # CASE 1: Both shipping and billing in the same request
            if set(default_types) == {"shipping", "billing"}:
                if not shipping_ids and not billing_ids:
                    new_address = updated_address_payload.copy()
                    new_address.pop("customer_id", None)
                    new_address["default_shipping"] = True
                    new_address["default_billing"] = True
                    customer_data["addresses"].append(new_address)
                    needs_update = True
                elif shipping_ids and billing_ids and shipping_ids[0] == billing_ids[0]:
                    target_id = shipping_ids[0]
                    for i, addr in enumerate(addresses):
                        if addr.get("id") == target_id:
                            updated_address = addr.copy()
                            updated_address.update(updated_address_payload)
                            updated_address.pop("customer_id", None)
                            updated_address["default_shipping"] = True
                            updated_address["default_billing"] = True
                            customer_data["addresses"][i] = updated_address
                            customer_data["default_shipping"] = target_id
                            customer_data["default_billing"] = target_id
                            needs_update = True
                            break
                else:
                    # If only one exists, reuse it and make it both defaults
                    if not shipping_ids or not billing_ids:
                        target_id = (shipping_ids or billing_ids)[0]  # whichever exists
                        for i, addr in enumerate(addresses):
                            if addr.get("id") == target_id:
                                updated_address = addr.copy()
                                updated_address.update(updated_address_payload)
                                updated_address.pop("customer_id", None)
                                updated_address["default_shipping"] = True
                                updated_address["default_billing"] = True
                                customer_data["addresses"][i] = updated_address
                                customer_data["default_shipping"] = target_id
                                customer_data["default_billing"] = target_id
                                needs_update = True
                                break
                    else:
                        # Both exist but are different → merge into one and remove the other
                        target_id = shipping_ids[0]
                        customer_data["addresses"] = [
                            addr for addr in addresses if addr.get("id") != billing_ids[0]
                        ]
                        for i, addr in enumerate(customer_data["addresses"]):
                            if addr.get("id") == target_id:
                                updated_address = addr.copy()
                                updated_address.update(updated_address_payload)
                                updated_address.pop("customer_id", None)
                                updated_address["default_shipping"] = True
                                updated_address["default_billing"] = True
                                customer_data["addresses"][i] = updated_address
                                customer_data["default_shipping"] = target_id
                                customer_data["default_billing"] = target_id
                                needs_update = True
                                break

            # CASE 2: Only shipping OR only billing in the payload
            else:
                for default_type in default_types:
                    default_key = f"default_{default_type}"
                    match_ids = [addr.get("id") for addr in addresses if addr.get(default_key)]

                    if not match_ids:
                        new_address = updated_address_payload.copy()
                        new_address.pop("customer_id", None)
                        new_address[f"default_{default_type}"] = True
                        customer_data["addresses"].append(new_address)
                        needs_update = True
                    else:
                        target_id = match_ids[0]
                        existing_addr = next((a for a in customer_data["addresses"] if a.get("id") == target_id), None)

                        # SPECIAL CASE: Existing address is both defaults, but only one is requested
                        if existing_addr and existing_addr.get("default_shipping") and existing_addr.get("default_billing"):
                            if default_type == "shipping":
                                existing_addr.pop("default_shipping", None)
                                for i, addr in enumerate(customer_data["addresses"]):
                                    if addr.get("id") == target_id:
                                        customer_data["addresses"][i] = existing_addr
                                        break
                                new_address = updated_address_payload.copy()
                                new_address.pop("customer_id", None)
                                new_address["default_shipping"] = True
                                new_address.pop("default_billing", None)
                                customer_data["addresses"].append(new_address)
                                needs_update = True
                                continue
                            elif default_type == "billing":
                                existing_addr.pop("default_billing", None)
                                for i, addr in enumerate(customer_data["addresses"]):
                                    if addr.get("id") == target_id:
                                        customer_data["addresses"][i] = existing_addr
                                        break
                                new_address = updated_address_payload.copy()
                                new_address.pop("customer_id", None)
                                new_address["default_billing"] = True
                                new_address.pop("default_shipping", None)
                                customer_data["addresses"].append(new_address)
                                needs_update = True
                                continue

                        # Remove extra IDs if present
                        extra_ids = match_ids[1:]
                        if extra_ids:
                            customer_data["addresses"] = [
                                addr for addr in customer_data["addresses"] if addr.get("id") not in extra_ids
                            ]

                        # Update existing address
                        for i, addr in enumerate(customer_data["addresses"]):
                            if addr.get("id") == target_id:
                                updated_address = addr.copy()
                                updated_address.update(updated_address_payload)
                                updated_address.pop("customer_id", None)
                                updated_address[f"default_{default_type}"] = True
                                customer_data[f"default_{default_type}"] = target_id
                                customer_data["addresses"][i] = updated_address
                                needs_update = True
                                break

        except Exception as e:
            logger.error(f"Error while updating customer address: {e}")
            raise Exception()

        if not needs_update:
            return "Skipped"
        
        if "extension_attributes" in customer_data:
            if "amcompany_attributes" in customer_data["extension_attributes"]:
                customer_data["extension_attributes"].pop("amcompany_attributes")


        cls.update(customer_data)
        return "Updated"

    @classmethod
    def get_by_id(cls, address_id):
        url = f"{cls._get_base_url()}/rest/V1/customers/addresses/{address_id}"
        response = requests.get(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to fetch address: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def delete(cls, address_id):
        url = f"{cls._get_base_url()}/rest/V1/customers/addresses/{address_id}"
        response = requests.delete(url, headers=cls._get_headers())
        if response.status_code != 200:
            logger.error(f"Failed to delete address: {response.status_code} - {response.text}")
            raise Exception()
        
    @classmethod
    def update(cls, updated_payload):
        customer_id = updated_payload.get("id")
        if not customer_id:
            logger.error("customer_id is required but missing in payload.")
            raise Exception()
        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}"
        payload = {"customer": updated_payload}
        response = requests.put(url, headers=cls._get_headers(), json=payload)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to update customer: {response.status_code} - {response.text}")
            raise Exception()
        
    @classmethod
    def get_id_by_default_type(cls, customer_id, default_type):
        if not customer_id:
            logger.error("Customer ID cannot be empty")
            raise Exception()
        if default_type not in ["shipping", "billing"]:
            logger.error("Invalid address type, must be 'shipping' or 'billing'")
            raise Exception()
        customer_data = Customer.get_by_id(customer_id)
        addresses = customer_data.get("addresses", [])
        for address in addresses:
            if address.get(f"default_{default_type}"):
                address_id = address.get("id")
                if not address_id:
                    logger.error("Address ID not found in response")
                    raise Exception()
                return address_id
        logger.error(f"No default {default_type} address found for customer_id: {customer_id}")
        raise Exception()


    # ------------------------------------- Customer Group ----------------------------------

class CustomerGroup(MagentoAPIBase):

    @classmethod
    def create(cls, payload):
        url = f"{cls._get_base_url()}/rest/V1/customerGroups"
        wrapped_payload = {"group": payload}
        response = requests.post(url, headers=cls._get_headers(), json=wrapped_payload)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to create customer group: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def update(cls, group_id, final_payload):
        """
        Sends the updated customer group payload to Magento without any comparison logic.
        """
        if not group_id:
            logger.error("group_id is required for update.")
            raise Exception()
        if not final_payload:
            logger.error("final_payload cannot be empty.")
            raise Exception()

        url = f"{cls._get_base_url()}/rest/V1/customerGroups/{group_id}"
        wrapped_payload = {"group": final_payload}

        response = requests.put(url, headers=cls._get_headers(), json=wrapped_payload)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to update group: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def sync(cls, payload):
        """
        Syncs a customer group with Magento.
        - If no matching group exists → create
        - If exists but is identical → skip
        - If exists and different → update directly
        """
        full_code = payload.get("code")
        if not full_code or "\u0020-\u0020" not in full_code:
            logger.error("Customer group 'code' must be in 'id-name' format (e.g., '123\u0020-\u0020B2B').")
            raise Exception()

        id_part, _ = full_code.split("\u0020-\u0020", 1)

        # Fetch all customer groups once
        try:
            all_groups = cls.get_all()
        except Exception as e:
            logger.error(f"Failed to fetch customer groups: {e}")
            raise Exception()

        matched_group = None
        for group in all_groups:
            group_code = group.get("code", "")
            if "-" not in group_code:
                continue
            group_id_part, _ = group_code.split("\u0020-\u0020", 1)
            if group_id_part == id_part:
                matched_group = group
                break

        # No existing group → create
        if not matched_group:
            cls.create(payload)
            return "Created"

        group_id = matched_group["id"]

        # Compare fields
        needs_update = False
        for key, value in payload.items():
            if key not in matched_group or str(matched_group[key]) != str(value):
                logger.info(f"Data difference for key '{key}': {matched_group[key]} vs {value}")
                needs_update = True
                break

        if not needs_update:
            return "skipped"

        # Perform update
        cls.update(group_id, payload)
        return "Updated"
    
   

    @classmethod
    def get_by_id_subfamily_ebp(cls, id_subfamily_ebp):
        """
        Fetch the first customer group whose code starts with '{id_subfamily_ebp}\u0020-\u0020'.
        """
        all_groups = cls.get_all()  # Assuming this returns a list of groups with 'code' key
        for group in all_groups:
            group_code = group.get("code", "")
            if group_code.startswith(f"{id_subfamily_ebp}\u0020-\u0020"):
                return group
        return None

    @classmethod
    def get_all(cls, time=None):
        url = f"{cls._get_base_url()}/rest/V1/customerGroups/search"
        params = {"searchCriteria[filter_groups]": ""}
        response = requests.get(url, headers=cls._get_headers(), params=params)
        if response.status_code != 200:
            logger.error(f"Failed to fetch customer groups: {response.status_code} - {response.text}")
            raise Exception()
        
        data = response.json()
        return data.get("items", [])



 # ----------------------------------------- reference------------------------------------------

class CustomReference(MagentoAPIBase):
    @classmethod
    def create(cls, payload):
        product_sku = payload.get("sku_produit")
        client_id = payload.get("id_client")
        reference = payload.get("value")
        if not all([client_id, product_sku, reference]):
            logger.error("Payload must include 'sku_produit', 'id_client', and 'value'")
            raise Exception()
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference/add/{client_id}/{product_sku}/{reference}"
        response = requests.post(url, headers=cls._get_headers())
        if response.status_code in [200, 201]:
            return response.json()
        elif response.status_code == 409:
            logger.error("Reference already exists.")
            raise Exception()
        else:
            logger.error(f"Failed to create customer reference: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def update(cls, client_id, product_sku, reference_value):
        """
        Sends an update request for a customer reference to Magento.
        No comparison logic here — just the request.
        """
        if not all([client_id, product_sku, reference_value]):
            logger.error("'client_id', 'product_sku', and 'reference_value' are required for update.")
            raise Exception()

        handle = f"{client_id}-{product_sku}"
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference/update/{handle}/{reference_value}"

        response = requests.post(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            logger.error("Reference not found for update.")
            raise Exception()
        else:
            logger.error(f"Failed to update customer reference: {response.status_code} - {response.text}")
            raise Exception()
    
    @classmethod
    def sync(cls, payload):
        """
        Syncs a custom reference with Magento.
        - If no existing reference → create
        - If exists and identical → skip
        - If exists and different → update
        """
        client_id = payload.get("id_client")
        product_sku = payload.get("sku_produit")
        value = payload.get("value")

        if not all([client_id, product_sku, value]):
            logger.error("'id_client', 'sku_produit', and 'value' are required in payload.")
            raise Exception()

        # Try fetching the reference
        try:
            existing_data = cls.get(payload)
            if "error" in existing_data and existing_data.get("status_code") == 404:
                cls.create(payload)
                return "Created"
        except Exception:
            cls.create(payload)
            return "Created"

        # Compare
        expected_handle = f"{client_id}-{product_sku}"
        existing_handle = existing_data.get("handle")
        existing_value = existing_data.get("value")

        if existing_handle == expected_handle and existing_value == value:
            return "skipped"

        # Perform update
        cls.update(client_id, product_sku, value)
        return "Updated"


    @classmethod
    def delete(cls, payload):
        product_sku = payload.get("sku_produit")
        client_id = payload.get("id_client")
        if not all([client_id, product_sku]):
            logger.error("Payload must include 'sku_produit' and 'id_client'")
            raise Exception()
        handle = f"{client_id}-{product_sku}"
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference/delete/{handle}"
        response = requests.post(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            logger.error("Reference not found for deletion.")
            raise Exception()
        else:
            logger.error(f"Failed to delete customer reference: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def get(cls, payload):
        client_id = payload.get("id_client")
        product_sku = payload.get("sku_produit")
        if not client_id or not product_sku:
            logger.error("Payload must include both 'id_client' and 'sku_produit'.")
            raise Exception()
        handle = f"{client_id}-{product_sku}"
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference/{handle}"
        response = requests.get(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return {"error": "Reference not found", "status_code": 404}
        else:
            logger.error(f"Failed to fetch custom reference: {response.status_code} - {response.text}")
            raise Exception()

    @classmethod
    def get_all(cls, updated_after=None):
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference"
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
            response = requests.get(url, headers=cls._get_headers(), params=params)
            if response.status_code != 200:
                logger.error(f"Failed to fetch references on page {page}: {response.status_code} - {response.text}")
                raise Exception()
            
            data = response.json()
            items = data.get("items", [])
            if not items:
                break
            
            references.extend(items)  # ⬅️ Append full item dictionaries
            
            if len(items) < page_size:
                break
            page += 1

        return references

# ----------------------------- Customer Attributes -----------------------------
class CustomerAttributes(MagentoAPIBase):
    @classmethod
    def get_all_modalite_paiement(cls):
        """
        Returns two dictionaries for the 'modalite_paiement' customer attribute:
        - value_to_label: { "189": "VIR50N", "190": "VIR601", ... }
        - label_to_value: { "VIR50N": "189", "VIR601": "190", ... }
        """
        url = f"{cls._get_base_url()}/rest/V1/attributeMetadata/customer"
        response = requests.get(url, headers=cls._get_headers())
        response.raise_for_status()

        attributes = response.json()
        modalite = next((a for a in attributes if a.get("attribute_code") == "modalite_paiement"), None)

        if not modalite:
            return {}, {}

        options = modalite.get("options", []) or []
        filtered = [
            {"label": o.get("label", ""), "value": str(o.get("value", ""))}
            for o in options
            if o.get("label") and o.get("value")
        ]

        value_to_label = {item["value"]: item["label"] for item in filtered}
        label_to_value = {item["label"]: item["value"] for item in filtered}

        return value_to_label, label_to_value

class MagentoAPIClient(MagentoAPIBase):
    Company = Company
    Customer = Customer
    Address = Address
    CustomerGroup = CustomerGroup
    CustomReference = CustomReference
    CustomerAttributes=CustomerAttributes