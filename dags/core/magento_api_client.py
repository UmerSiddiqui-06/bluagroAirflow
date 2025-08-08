import os
import json
import requests
from dotenv import load_dotenv
from utils.list_utils import remove_none
from utils.logger import logger
# Load environment variables
load_dotenv()

class MagentoAPIBase:
    @classmethod
    def _get_base_url(cls):
        base_url = os.getenv("BASE_URL")
        if not base_url:
            raise ValueError("BASE_URL must be set in the environment variables")
        return base_url

    @classmethod
    def _get_headers(cls):
        token = os.getenv("TOKEN")
        if not token:
            raise ValueError("TOKEN must be set in the environment variables")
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
            raise Exception(f"Failed to create company: {response.status_code} - {response.text}")

    @classmethod
    def get_by_id(cls, company_id):
        url = f"{cls._get_base_url()}/rest/V1/amcompany/company/{company_id}"
        params = {"withExtensions": "true"}
        response = requests.get(url, headers=cls._get_headers(), params=params)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch company: {response.status_code} - {response.text}")

    @classmethod
    def get_by_id_client_ebp(cls, id_client_ebp_value):#done
        if not id_client_ebp_value:
            raise ValueError("id_client_ebp_value cannot be empty.")

        url = f"{cls._get_base_url()}/rest/V1/amcompany/company/all"
        params = {
            "searchCriteria[filter_groups]": "",
            "withExtensions": "true"
        }
        response = requests.get(url, headers=cls._get_headers(), params=params)
        if response.status_code != 200:
            raise Exception(f"Failed to fetch companies: {response.status_code} - {response.text}")

        companies = response.json().get("items", [])

        for company in companies:
            extracted_value = cls._extract_id_client_ebp(company)
            if extracted_value == id_client_ebp_value:
                return company

        raise Exception(f"No company found with id_client_ebp = {id_client_ebp_value}")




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
    def update(cls, updated_payload):
        id_client_ebp = cls._extract_id_client_ebp(updated_payload)
        if not id_client_ebp:
            raise Exception("id_client_ebp is required in extension_attributes to locate the company.")

        existing_company = cls.get_by_id_client_ebp(id_client_ebp)
        company_id = existing_company.get("id")
        if not company_id:
            raise Exception("Company ID not found from matching company.")

        # Now update the matching fields
        for key, value in updated_payload.items():
            if value is None:
                continue
            if key == "extension_attributes":
                existing_ext = existing_company.get("extension_attributes", {})
                new_ext = value or {}
                if "amcompany_custom_attributes" in new_ext:
                    existing_inner = existing_ext.get("amcompany_custom_attributes", {})
                    new_inner = new_ext.get("amcompany_custom_attributes", {})
                    existing_inner.update(new_inner)
                    existing_ext["amcompany_custom_attributes"] = existing_inner
                existing_company["extension_attributes"] = existing_ext
            elif key == "street":
                if isinstance(value, list) and any(value):
                    existing_company["street"] = value
            else:
                existing_company[key] = value

        url = f"{cls._get_base_url()}/rest/V1/amcompany/company/{company_id}"
        payload = {"company": existing_company}
        response = requests.put(url, headers=cls._get_headers(), json=payload)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update company: {response.status_code} - {response.text}")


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
            raise Exception(f"❌ Failed to fetch company list: {response.status_code} - {response.text}")

        return response.json().get("items", [])





# ---------------------------------------------- Customer------------------------------------
class Customer(MagentoAPIBase):
    @classmethod
    def create(cls, customer_payload):
        url = f"{cls._get_base_url()}/rest/V1/customers"
        defaults = {
            "confirmed_email": os.getenv("CONFIRMED_EMAIL"),
            "created_in": os.getenv("CREATED_IN"),
            "login_type": os.getenv("LOGIN_TYPE"),
            "account_lock": os.getenv("ACCOUNT_LOCK"),
        }
        payload = {"customer": customer_payload}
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
        response = requests.post(url, headers=cls._get_headers(), json=payload)
        if response.status_code in [200, 201]:
            return response.json()
        else:
            raise Exception(f"Failed to create customer: {response.status_code} - {response.text}")

    @classmethod
    def update(cls, updated_payload):
        contact_id = cls._get_contact_id(updated_payload)
        if not contact_id:
            raise Exception("id_contact_ebp not found in customer payload.")
        existing_customer_data = cls.get_by_id_contact_ebp(contact_id)
        if not existing_customer_data:
            raise Exception(f"No customer found for id_contact_ebp: {contact_id}")
        customer_id = existing_customer_data.get("id")
        if not customer_id:
            raise Exception("Customer ID missing in returned customer data.")
        if "custom_attributes" in updated_payload:
            existing_custom_attrs = {
                attr["attribute_code"]: attr["value"]
                for attr in existing_customer_data.get("custom_attributes", [])
            }
            new_custom_attrs = {
                attr["attribute_code"]: attr["value"]
                for attr in updated_payload.get("custom_attributes", [])
            }
            existing_custom_attrs.update(new_custom_attrs)
            existing_customer_data["custom_attributes"] = [
                {"attribute_code": k, "value": v}
                for k, v in existing_custom_attrs.items()
            ]
            updated_payload.pop("custom_attributes", None)
        for key, value in updated_payload.items():
            if key != "id":
                existing_customer_data[key] = value
        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}"
        payload = {"customer": existing_customer_data}
        response = requests.put(url, headers=cls._get_headers(), json=payload)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update customer: {response.status_code} - {response.text}")

    @classmethod
    def get_by_id(cls, customer_id):
        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}"
        response = requests.get(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch customer: {response.status_code} - {response.text}")


    @classmethod
    def get_by_id_contact_ebp(cls, contact_id):
        if not contact_id:
            raise ValueError("Contact ID (id_contact_ebp) cannot be empty")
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
            raise ValueError(f"No customer found with id_contact_ebp = {contact_id}")
        return items[0]

    @classmethod
    def _get_contact_id(cls, payload):
        if not payload:
            raise ValueError("Customer payload cannot be empty.")
        custom_attributes = payload.get("custom_attributes", [])
        for attr in custom_attributes:
            if attr.get("attribute_code") == "id_contact_ebp":
                return attr.get("value")
        raise ValueError("id_contact_ebp not found in customer payload.")
    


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
                raise Exception(f"❌ Failed to fetch customers on page {page}: {response.status_code} - {response.text}")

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
            raise ValueError("Customer ID cannot be empty.")
        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}"
        response = requests.delete(url, headers=cls._get_headers())
        if response.status_code == 200:
            return {"message": f"✅ Customer with ID {customer_id} deleted successfully."}
        else:
            raise Exception(f"❌ Failed to delete customer: {response.status_code} - {response.text}")


# -------------------------------------------------------Address -------------------------------

class Address(MagentoAPIBase):

    @classmethod
    def create(cls, address_payload):
        customer_id = address_payload.get("customer_id")
        try:
            customer_data = Customer.get_by_id(customer_id)
        except Exception as e:
            raise Exception(f"Failed to fetch customer details: {e}")
        if "addresses" not in customer_data:
            customer_data["addresses"] = []
        address_data = address_payload.copy()
        address_data.pop("customer_id", None)
        customer_data["addresses"].append(address_data)
        try:
            response = cls._update_helper(customer_data)
            return response
        except Exception as e:
            raise Exception(f"Failed to update customer with new address: {e}")

    @classmethod
    def update(cls, updated_address_payload):
        customer_id = updated_address_payload.get("customer_id")
        if not customer_id:
            raise Exception("Customer ID is required in the payload.")

        try:
            customer_data = cls.get_by_id(customer_id)
        except Exception as e:
            raise Exception(f"Failed to retrieve customer profile: {e}")

        if not customer_data:
            raise Exception(f"Customer with ID {customer_id} not found.")

        default_types = []
        if updated_address_payload.get("default_shipping"):
            default_types.append("shipping")
        if updated_address_payload.get("default_billing"):
            default_types.append("billing")
        if not default_types:
            raise Exception("Address must be marked as either default_shipping or default_billing.")

        addresses = customer_data.get("addresses", []) or []
        shipping_ids = [addr.get("id") for addr in addresses if addr.get("default_shipping")]
        billing_ids = [addr.get("id") for addr in addresses if addr.get("default_billing")]

        try:
            # CASE 1: Both shipping and billing in the same request
            if set(default_types) == {"shipping", "billing"}:
                if not shipping_ids and not billing_ids:
                    new_address = updated_address_payload.copy()
                    new_address.pop("customer_id", None)
                    new_address["default_shipping"] = True
                    new_address["default_billing"] = True
                    customer_data["addresses"].append(new_address)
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
                            break
                else:
                    if not shipping_ids or not billing_ids:
                        raise Exception("One of the default addresses is missing, cannot merge.")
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
                                break

        except Exception as e:
            raise Exception(f"Error while updating customer address: {e}")

        return cls._update_helper(customer_data)

    @classmethod
    def get_by_id(cls, address_id):
        url = f"{cls._get_base_url()}/rest/V1/customers/addresses/{address_id}"
        response = requests.get(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch address: {response.status_code} - {response.text}")

    @classmethod
    def delete(cls, address_id):
        url = f"{cls._get_base_url()}/rest/V1/customers/addresses/{address_id}"
        response = requests.delete(url, headers=cls._get_headers())
        if response.status_code != 200:
            raise Exception(f"Failed to delete address: {response.status_code} - {response.text}")
        
    @classmethod
    def _update_helper(cls, updated_payload):
        customer_id = updated_payload.get("id")
        if not customer_id:
            raise Exception("customer_id is required but missing in payload.")
        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}"
        payload = {"customer": updated_payload}
        response = requests.put(url, headers=cls._get_headers(), json=payload)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update customer: {response.status_code} - {response.text}")
        
    @classmethod
    def get_id_by_default_type(cls, customer_id, default_type):
        if not customer_id:
            raise ValueError("Customer ID cannot be empty")
        if default_type not in ["shipping", "billing"]:
            raise ValueError("Invalid address type, must be 'shipping' or 'billing'")
        customer_data = Customer.get_by_id(customer_id)
        addresses = customer_data.get("addresses", [])
        for address in addresses:
            if address.get(f"default_{default_type}"):
                address_id = address.get("id")
                if not address_id:
                    raise ValueError("Address ID not found in response")
                return address_id
        raise ValueError(f"No default {default_type} address found for customer_id: {customer_id}")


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
            raise Exception(f"Failed to create customer group: {response.status_code} - {response.text}")

    @classmethod
    def update(cls, updated_payload):
        full_code = updated_payload["code"]
        if not full_code or "-" not in full_code:
            raise Exception("Customer group 'code' must be in 'id-name' format (e.g., '123-B2B').")

        id_part, _ = full_code.split("-", 1)

        # Find the group where code starts with "id_part-"
        all_groups = cls.get_all()  # [{'id': ..., 'code': '123-B2B'}, ...]

        matched_group = None
        for group in all_groups:
            group_code = group["code"]
            if group_code.startswith(f"{id_part}-"):
                matched_group = group
                break

        if not matched_group:
            raise Exception(f"No customer group found with ID part '{id_part}'.")

        group_id = matched_group["id"]
        updated_payload["id"] = group_id

        url = f"{cls._get_base_url()}/rest/V1/customerGroups/{group_id}"
        wrapped_payload = {"group": updated_payload}

        response = requests.put(url, headers=cls._get_headers(), json=wrapped_payload)

        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update group: {response.status_code} - {response.text}")

    

    @classmethod
    def get_by_name(cls, group_code):
        url = f"{cls._get_base_url()}/rest/V1/customerGroups/search"
        params = {
            "searchCriteria[filter_groups][0][filters][0][field]": "code",
            "searchCriteria[filter_groups][0][filters][0][value]": group_code,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq"
        }
        response = requests.get(url, headers=cls._get_headers(), params=params)
        if response.status_code == 200:
            items = response.json().get("items", [])
            return items[0] if items else None
        else:
            raise Exception(f"Failed to fetch customer group: {response.status_code} - {response.text}")


    @classmethod
    def get_id_by_name(cls, group_name):
        if not group_name:
            raise ValueError("Group name cannot be empty")
        url = f"{cls._get_base_url()}/rest/V1/customerGroups/search"
        params = {
            "searchCriteria[filter_groups][0][filters][0][field]": "code",
            "searchCriteria[filter_groups][0][filters][0][value]": group_name,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq"
        }
        response = requests.get(url, headers=cls._get_headers(), params=params)
        response.raise_for_status()
        items = response.json().get("items", [])
        if not items:
            raise ValueError(f"No customer group found for '{group_name}'")
        group_id = items[0].get("id")
        if not group_id:
            raise ValueError("Group ID not found in response")
        return group_id


    @classmethod
    def get_all(cls, time=None):
        url = f"{cls._get_base_url()}/rest/V1/customerGroups/search"
        params = {"searchCriteria[filter_groups]": ""}
        response = requests.get(url, headers=cls._get_headers(), params=params)
        if response.status_code != 200:
            raise Exception(f"❌ Failed to fetch customer groups: {response.status_code} - {response.text}")
        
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
            raise ValueError("Payload must include 'sku_produit', 'id_client', and 'value'")
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference/add/{client_id}/{product_sku}/{reference}"
        response = requests.post(url, headers=cls._get_headers())
        if response.status_code in [200, 201]:
            return response.json()
        elif response.status_code == 409:
            raise Exception("Reference already exists.")
        else:
            raise Exception(f"Failed to create customer reference: {response.status_code} - {response.text}")

    @classmethod
    def update(cls, payload):
        product_sku = payload.get("sku_produit")
        client_id = payload.get("id_client")
        reference = payload.get("value")
        if not all([client_id, product_sku, reference]):
            raise ValueError("Payload must include 'sku_produit', 'id_client', and 'value'")
        handle = f"{client_id}-{product_sku}"
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference/update/{handle}/{reference}"
        response = requests.post(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            raise Exception("Reference not found for update.")
        else:
            raise Exception(f"Failed to update customer reference: {response.status_code} - {response.text}")

    @classmethod
    def delete(cls, payload):
        product_sku = payload.get("sku_produit")
        client_id = payload.get("id_client")
        if not all([client_id, product_sku]):
            raise ValueError("Payload must include 'sku_produit' and 'id_client'")
        handle = f"{client_id}-{product_sku}"
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference/delete/{handle}"
        response = requests.post(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            raise Exception("Reference not found for deletion.")
        else:
            raise Exception(f"Failed to delete customer reference: {response.status_code} - {response.text}")

    @classmethod
    def get(cls, payload):
        client_id = payload.get("id_client")
        product_sku = payload.get("sku_produit")
        if not client_id or not product_sku:
            raise ValueError("Payload must include both 'id_client' and 'sku_produit'.")
        handle = f"{client_id}-{product_sku}"
        url = f"{cls._get_base_url()}/rest/V1/bleuagro/reference/{handle}"
        response = requests.get(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return {"error": "Reference not found", "status_code": 404}
        else:
            raise Exception(f"Failed to fetch custom reference: {response.status_code} - {response.text}")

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
                raise Exception(f"❌ Failed to fetch references on page {page}: {response.status_code} - {response.text}")
            
            data = response.json()
            items = data.get("items", [])
            if not items:
                break
            
            references.extend(items)  # ⬅️ Append full item dictionaries
            
            if len(items) < page_size:
                break
            page += 1

        return references

# ------------------------------------------------------ Delivery ----------------------------------------

class Delivery(MagentoAPIBase):
    @classmethod
    def create(cls, order_id):
        try:
            if not order_id:
                raise ValueError("order_id is required to create shipment.")

            url = f"{cls._get_base_url()}/rest/V1/order/{order_id}/ship"
            response = requests.post(url, headers=cls._get_headers())

            if response.status_code in [200, 201]:
                return {
                    "success": True,
                    "order_id": order_id,
                    "shipment": response.json()
                }
            else:
                raise Exception(f"Failed to create shipment: {response.status_code} - {response.text}")

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    @classmethod
    def upload_pdf(cls, order_id, delivery_url):
        return cls._send_request("POST", order_id, delivery_url)

    @classmethod
    def update_pdf(cls, order_id, delivery_url):
        return cls._send_request("PUT", order_id, delivery_url)

    @classmethod
    def delete_pdf(cls, order_id):
        return cls._send_request("DELETE", order_id)

    @classmethod
    def _send_request(cls, method, order_id, delivery_url=None):
        if not order_id:
            raise ValueError("order_id is required.")
        if method != "DELETE" and not delivery_url:
            raise ValueError("delivery_url is required for POST/PUT.")

        url = f"{cls._get_base_url()}/rest/V1/orders/{order_id}/delivery-url"
        headers = cls._get_headers()

        if method == "POST":
            response = requests.post(url, headers=headers, json={"url": delivery_url})
        elif method == "PUT":
            response = requests.put(url, headers=headers, json={"url": delivery_url})
        elif method == "DELETE":
            response = requests.delete(url, headers=headers)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        if response.status_code in [200, 201]:
            return response.json()
        else:
            raise Exception(f"❌ Failed to {method} delivery PDF: {response.status_code} - {response.text}")
        
        
# ------------------------------------------------------ Invoice ----------------------------------------

class Invoice(MagentoAPIBase):

    @classmethod
    def create(cls, payload):
        try:
            order_id = payload.get("order_id")
            if not order_id:
                order_result = Order.create(payload)

                if not order_result.get("success"):
                    raise Exception(f"Order creation failed: {order_result.get('error')}")

                order_id = order_result.get("order_id")
                if not order_id:
                    raise Exception("No order_id returned after order creation.")
            url = f"{cls._get_base_url()}/rest/V1/order/{order_id}/invoice"
            response = requests.post(url, headers=cls._get_headers())

            if response.status_code in [200, 201]:
                return {
                    "success": True,
                    "order_id": order_id,
                    "invoice": response.json()
                }
            else:
                raise Exception(f"Failed to create invoice: {response.status_code} - {response.text}")

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    @classmethod
    def upload_pdf(cls, order_id, invoice_url):
        return cls._send_request("POST", order_id, invoice_url)

    @classmethod
    def update_pdf(cls, order_id, invoice_url):
        return cls._send_request("PUT", order_id, invoice_url)

    @classmethod
    def delete_pdf(cls, order_id):
        return cls._send_request("DELETE", order_id)

    @classmethod
    def _send_request(cls, method, order_id, invoice_url=None):
        if not order_id:
            raise ValueError("order_id is required.")
        if method != "DELETE" and not invoice_url:
            raise ValueError("invoice_url is required for POST/PUT.")

        url = f"{cls._get_base_url()}/rest/V1/orders/{order_id}/invoice-url"
        headers = cls._get_headers()

        if method == "POST":
            response = requests.post(url, headers=headers, json={"url": invoice_url})
        elif method == "PUT":
            response = requests.put(url, headers=headers, json={"url": invoice_url})
        elif method == "DELETE":
            response = requests.delete(url, headers=headers)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        if response.status_code in [200, 201]:
            return response.json()
        else:
            raise Exception(f"❌ Failed to {method} invoice PDF: {response.status_code} - {response.text}")

# ------------------------------------------------------ Order ----------------------------------------

class Order(MagentoAPIBase):

    @classmethod
    def create(cls, payload):
        try:
            customer_id = payload.get("customer_id")
            payment_method = payload.get("payment_method") or "checkmo"  
            shipping_method_code = payload.get("shipping_method_code") or "classic"  
            shipping_carrier_code = payload.get("shipping_carrier_code") or "dpd"     
            items = payload.get("items", [])

            if not customer_id or not items:
                raise ValueError("Payload must include customer_id and at least one item.")

            customer_data = Customer.get_by_id(customer_id)

            shipping_address = cls._find_default_address(customer_data, 'default_shipping')
            billing_address = cls._find_default_address(customer_data, 'default_billing')

            if not shipping_address or not billing_address:
                raise Exception("Missing default shipping or billing address")

            cart_id = cls._create_cart(customer_id)

            for item in items:
                sku = item.get("sku")
                qty = item.get("quantity", 1)

                if not cls._is_web_enabled(sku):
                    raise Exception(f"Product {sku} is not web-enabled")

                cls._add_product_to_cart(cart_id, sku, qty)

            cls._set_shipping_information(cart_id, shipping_address, billing_address, shipping_method_code, shipping_carrier_code) 

            order_id = cls._place_order(cart_id, payment_method)

            return {
                'success': True,
                'cart_id': cart_id,
                'order_id': order_id
            }

        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    @classmethod
    def _find_default_address(cls, customer_data, address_type):
        address_id = customer_data.get(address_type)
        return next((addr for addr in customer_data.get("addresses", []) if str(addr.get("id")) == str(address_id)), None)

    @classmethod
    def _create_cart(cls, customer_id):
        url = f"{cls._get_base_url()}/rest/V1/customers/{customer_id}/carts"
        response = requests.post(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        raise Exception(f"Failed to create cart: {response.status_code} - {response.text}")

    @classmethod
    def _is_web_enabled(cls, sku):
        url = f"{cls._get_base_url()}/rest/V1/products/{sku}"
        response = requests.get(url, headers=cls._get_headers())
        if response.status_code != 200:
            return False
        product = response.json()
        return product.get("status") == 1 and product.get("visibility") != 1

    @classmethod
    def _add_product_to_cart(cls, cart_id, sku, qty):
        url = f"{cls._get_base_url()}/rest/V1/carts/{cart_id}/items"
        payload = {
            "cartItem": {
                "sku": sku,
                "qty": qty,
                "quote_id": cart_id
            }
        }
        response = requests.post(url, headers=cls._get_headers(), json=payload)
        if response.status_code != 200:
            raise Exception(f"Failed to add product {sku}: {response.status_code} - {response.text}")

    @classmethod
    def _format_address(cls, address):
        return {
            "region": address.get('region', {}).get('region'),
            "region_id": address.get("region_id", 0),
            "country_id": address.get("country_id"),
            "street": address.get("street", [""]),
            "postcode": address.get("postcode"),
            "city": address.get("city"),
            "firstname": address.get("firstname"),
            "lastname": address.get("lastname"),
            "email": address.get("email"),
            "telephone": address.get("telephone"),
            "customAttributes": [
                {
                    "attribute_code": attr.get("attribute_code"),
                    "value": attr.get("value")
                } for attr in address.get("custom_attributes", [])
            ]
        }

    @classmethod
    def _set_shipping_information(cls, cart_id, shipping_address, billing_address, shipping_method_code="classic", shipping_carrier_code="dpd"):
        url = f"{cls._get_base_url()}/rest/V1/carts/{cart_id}/shipping-information"
        payload = {
            "addressInformation": {
                "shipping_address": cls._format_address(shipping_address),
                "billing_address": cls._format_address(billing_address),
                "shipping_method_code": shipping_method_code,
                "shipping_carrier_code": shipping_carrier_code
            }
        }
        response = requests.post(url, headers=cls._get_headers(), json=payload)
        if response.status_code != 200:
            raise Exception(f"Failed to set shipping info: {response.status_code} - {response.text}")

    @classmethod
    def _place_order(cls, cart_id, payment_method="checkmo"):
        url = f"{cls._get_base_url()}/rest/V1/carts/{cart_id}/order"
        payload = {
            "paymentMethod": {
                "method": payment_method
            }
        }
        response = requests.put(url, headers=cls._get_headers(), json=payload)
        if response.status_code == 200:
            return response.json()
        raise Exception(f"Failed to place order: {response.status_code} - {response.text}")

    @classmethod
    def get_order_by_id(cls, order_id):
        url = f"{cls._get_base_url()}/rest/V1/orders/{order_id}"
        response = requests.get(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        raise Exception(f"Failed to fetch order: {response.status_code} - {response.text}")

    @classmethod
    def cancel_order_by_id(cls, order_id):
        url = f"{cls._get_base_url()}/rest/V1/orders/{order_id}/cancel"
        response = requests.post(url, headers=cls._get_headers())
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 400 and "cannot cancel" in response.text.lower():
            return {
                "success": False,
                "message": f"Order {order_id} cannot be canceled. Possibly not in a cancelable state."
            }
        else:
            raise Exception(f"Failed to cancel order: {response.status_code} - {response.text}")

    @classmethod
    def update_order(cls, order_id, payload):
        try:
            order_data = cls.get_order_by_id(order_id)
            state = order_data.get("state")
            status = order_data.get("status")

            if state != "new" or status != "pending":
                raise Exception(f"Order {order_id} is not in a cancelable state: {state}/{status}")

            cancel_result = cls.cancel_order_by_id(order_id)
            if not cancel_result.get("success", True):
                raise Exception(f"Failed to cancel order: {cancel_result.get('message')}")

            return cls.create(payload)

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


class MagentoAPIClient(MagentoAPIBase):
    Company = Company
    Customer = Customer
    Address = Address
    CustomerGroup = CustomerGroup
    CustomReference = CustomReference
    Delivery = Delivery
    Invoice = Invoice
    Order = Order

    @classmethod
    def check_payload_status(cls, payload_type, payload):
        if not payload_type:
            raise ValueError("Payload type cannot be empty")
        if not payload:
            raise ValueError("Payload cannot be empty")

        if payload_type == "customer":
            try:
                contact_id = Customer._get_contact_id(payload)
            except Exception:
                return -1
            try:
                existing_data = Customer.get_by_id_contact_ebp(contact_id)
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

        elif payload_type == "address":
            customer_id = payload.get("customer_id")
            if not customer_id:
                raise ValueError("Address payload missing customer_id")

            try:
                customer_data = Customer.get_by_id(customer_id)
            except Exception:
                return -1

            # Detect address type(s)
            types = []
            if payload.get("default_shipping"):
                types.append("default_shipping")
            if payload.get("default_billing"):
                types.append("default_billing")

            if not types:
                raise ValueError("Address must specify at least default_shipping or default_billing")

            # Collect matching default addresses
            matching_addresses = []
            for addr in customer_data.get("addresses", []):
                for t in types:
                    if addr.get(t):
                        matching_addresses.append(addr)
                        break  # avoid duplicates if address is both shipping and billing

            if not matching_addresses:
                return -1  # No matching default address found

            # Compare with each matching address; if any is exactly equal → return 0
            def addresses_match(existing_data, payload):
                for key, value in payload.items():
                    if key == "customer_id":
                        continue  # Not part of address object
                    if isinstance(value, list):
                        value = remove_none(value)
                    if key == "region":
                        existing_region = existing_data.get("region", {}).get("region")
                        incoming_region = value.get("region", {}).get("region") if isinstance(value, dict) else value
                        if existing_region != incoming_region:
                            return False
                    elif key == "email":
                        continue  # skip
                    elif key == "custom_attributes":
                        existing_attrs = {
                            attr["attribute_code"]: attr["value"]
                            for attr in existing_data.get("custom_attributes", [])
                        }
                        for attr in value:
                            code = attr.get("attribute_code")
                            val = attr.get("value")
                            if existing_attrs.get(code) != val:
                                return False
                    elif existing_data.get(key) != value:
                        return False
                return True

            for addr in matching_addresses:
                if addresses_match(addr, payload):
                    return 0  # Match found

            return 1  # Found address(es), but none matched exactly


        elif payload_type == "customer_group":
            full_code = payload.get("code")
            if not full_code or "-" not in full_code:
                raise ValueError("customer_group payload 'code' must be in 'id-code' format")

            id_part, _ = full_code.split("-", 1)
            logger.info(f"Checking customer group with ID part: {id_part}")

            all_groups = CustomerGroup.get_all()  # [{'id': ..., 'code': '123-ABC', 'tax_class_id': ...}, ...]

            for group in all_groups:
                group_code = group.get("code", "")
                if "-" not in group_code:
                    continue

                group_id_part, _ = group_code.split("-", 1)
                if group_id_part == id_part:
                    logger.info(f"Found matching group: {group}")

                    # Compare all keys in payload with the matched group
                    for key, value in payload.items():
                        if key not in group:
                            logger.info(f"Key '{key}' not found in existing group")
                            return 1
                        if group[key] != value:
                            logger.info(f"Field mismatch: key='{key}', payload='{value}' vs group='{group[key]}'")
                            return 1

                    return 0  # All fields match exactly

            return -1  # No matching ID part found

        elif payload_type == "company":
            try:
                id_client_ebp = Company._extract_id_client_ebp(payload)
                if not id_client_ebp:
                    raise ValueError("Missing id_client_ebp in company payload.")
            except Exception:
                return -1  # Payload is not valid or id_client_ebp is missing

            try:
                existing_data = Company.get_by_id_client_ebp(id_client_ebp)
            except Exception:
                return -1  # Company not found in Magento

            for key, value in payload.items():
                if value is None:
                    continue

                if key == "extension_attributes":
                    existing_ext = existing_data.get("extension_attributes", {})
                    new_ext = value or {}

                    if "amcompany_custom_attributes" in new_ext:
                        existing_str = existing_ext.get("amcompany_custom_attributes", "")
                        try:
                            existing_custom_attrs = json.loads(existing_str) if existing_str else {}
                        except json.JSONDecodeError:
                            return 1  # Existing data is corrupt or incompatible

                        new_custom_attrs = new_ext.get("amcompany_custom_attributes", {})
                        for attr_key, attr_val in new_custom_attrs.items():
                            if existing_custom_attrs.get(attr_key) != attr_val:
                                return 1  # Mismatch found in custom attributes

                elif key == "street":
                    existing_street = existing_data.get("street", [])
                    if [line for line in value if line] != [line for line in existing_street if line]:
                        return 1  # Street mismatch

                else:
                    if existing_data.get(key) != value:
                        return 1  # Other field mismatch

            return 0  # No differences found

        elif payload_type == "custom_references":
            try:
                existing_data = CustomReference.get(payload)
                if "error" in existing_data and existing_data["status_code"] == 404:
                    return -1
            except Exception:
                return -1
            expected_handle = f"{payload.get('id_client')}-{payload.get('sku_produit')}"
            existing_handle = existing_data.get("handle")
            if existing_handle != expected_handle:
                return 1
            if existing_data.get("value") != payload.get("value"):
                return 1
            return 0

        else:
            raise ValueError(f"Unknown payload type: {payload_type}")
        

    