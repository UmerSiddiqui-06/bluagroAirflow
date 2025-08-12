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
        company_id = existing_company.get("company_id") or existing_company.get("id")
        if not company_id:
            raise Exception("Company ID not found from matching company.")

        for key, value in updated_payload.items():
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

                    existing_inner.update(new_inner)
                    existing_ext["amcompany_custom_attributes"] = json.dumps(existing_inner)

                existing_company["extension_attributes"] = existing_ext

            elif key == "street":
                # Replace street entirely with provided string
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

        # Remove 'id' if present to avoid Magento treating this as update
        if "id" in customer_payload:
            del customer_payload["id"]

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
        magento_id = updated_payload.get("id")  # Magento customer ID if present
        existing_customer_data = None
        customer_id = None

        # Try to fetch Magento customer by id if available
        if magento_id is not None:
            try:
                existing_customer_data = MagentoAPIClient.Customer.get_by_id(magento_id)
                customer_id = magento_id if existing_customer_data else None
            except Exception:
                existing_customer_data = None

        # Fallback to contact_id lookup if Magento customer not found by id
        if existing_customer_data is None:
            contact_id = cls._get_contact_id(updated_payload)
            if not contact_id:
                raise Exception("id_contact_ebp not found in customer payload.")

            existing_customer_data = cls.get_by_id_contact_ebp(contact_id)
            if not existing_customer_data:
                raise Exception(f"No customer found for id_contact_ebp: {contact_id}")

            customer_id = existing_customer_data.get("id")
            if not customer_id:
                raise Exception("Customer ID missing in returned customer data.")

        # Merge custom_attributes if present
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
                {"attribute_code": k, "value": v} for k, v in existing_custom_attrs.items()
            ]
            updated_payload.pop("custom_attributes", None)

        # Update all other fields except 'id'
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
            customer_data = Customer.get_by_id(customer_id)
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
    def get_by_id_subfamily_ebp(cls, id_subfamily_ebp):
        """
        Fetch the first customer group whose code starts with '{id_subfamily_ebp}-'.
        """
        all_groups = cls.get_all()  # Assuming this returns a list of groups with 'code' key
        for group in all_groups:
            group_code = group.get("code", "")
            if group_code.startswith(f"{id_subfamily_ebp}-"):
                return group
        return None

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


class MagentoAPIClient(MagentoAPIBase):
    Company = Company
    Customer = Customer
    Address = Address
    CustomerGroup = CustomerGroup
    CustomReference = CustomReference

    @classmethod
    def check_payload_status(cls, payload_type, payload):
        if not payload_type:
            raise ValueError("Payload type cannot be empty")
        if not payload:
            raise ValueError("Payload cannot be empty")

        if payload_type == "customer":
            def has_differences(existing_data, payload):
                for key, value in payload.items():
                    if key == "custom_attributes":
                        existing_attrs = {attr["attribute_code"]: attr["value"]
                                        for attr in existing_data.get("custom_attributes", [])}
                        for attr in value:
                            code = attr.get("attribute_code")
                            val = attr.get("value")
                            if existing_attrs.get(code) != val:
                                logger.warning(f"Custom attribute {code} has different value: {existing_attrs.get(code)} vs {val}")
                                return True
                    else:
                        if key != 'id' and existing_data.get(key) != value:
                            logger.warning(f"Field {key} has different value: {existing_data.get(key)} vs {value}")
                            return True
                return False

            def fallback_compare_by_contact_id(payload):
                try:
                    contact_id = Customer._get_contact_id(payload)
                except Exception:
                    return -1

                try:
                    existing_data = Customer.get_by_id_contact_ebp(contact_id)
                except Exception:
                    return -1

                if has_differences(existing_data, payload):
                    return 1
                else:
                    return 0

            magento_id = payload.get("id")  # changed from "xx_customer_magento" to "id"

            if magento_id:
                try:
                    magento_customer = MagentoAPIClient.Customer.get_by_id(magento_id)
                except Exception:
                    magento_customer = None

                if magento_customer:
                    if has_differences(magento_customer, payload):
                        return 1
                    else:
                        return 0
                else:
                    return fallback_compare_by_contact_id(payload)
            else:
                return fallback_compare_by_contact_id(payload)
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
                        # Handle Magento's region format
                        existing_region_field = existing_data.get("region", {})
                        if isinstance(existing_region_field, dict):
                            existing_region = existing_region_field.get("region")
                        else:
                            existing_region = existing_region_field  # string fallback

                        # Handle payload's region format
                        if isinstance(value, dict):
                            incoming_region = value.get("region")
                        else:
                            incoming_region = value  # string fallback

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

            all_groups = CustomerGroup.get_all()  # [{'id': ..., 'code': '123-ABC', 'tax_class_id': ...}, ...]

            for group in all_groups:
                group_code = group.get("code", "")
                if "-" not in group_code:
                    continue

                group_id_part, _ = group_code.split("-", 1)
                if group_id_part == id_part:
                    # Compare all keys in payload with the matched group
                    for key, value in payload.items():
                        if key not in group:
                            return 1
                        if group[key] != value:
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
                            if isinstance(existing_str, str):
                                existing_custom_attrs = json.loads(existing_str) if existing_str else {}
                            else:
                                existing_custom_attrs = existing_str or {}
                        except json.JSONDecodeError:
                            logger.error("Existing custom attributes JSON is corrupt or incompatible.")
                            return 1

                        new_attrs_val = new_ext.get("amcompany_custom_attributes", {})
                        if isinstance(new_attrs_val, str):
                            try:
                                new_custom_attrs = json.loads(new_attrs_val)
                            except json.JSONDecodeError:
                                new_custom_attrs = {}
                        else:
                            new_custom_attrs = new_attrs_val or {}

                        for attr_key, attr_val in new_custom_attrs.items():
                            if existing_custom_attrs.get(attr_key) != attr_val:
                                logger.info(f"Custom attribute mismatch for {attr_key}: existing={existing_custom_attrs.get(attr_key)}, new={attr_val}")
                                return 1  # Mismatch found in custom attributes

                elif key == "street":
                    def normalize_street(val):
                        if isinstance(val, list):
                            return [line.strip() for line in val if line and line.strip()]
                        elif isinstance(val, str):
                            parts = [p.strip() for p in val.replace("\r", "").replace("\n", "\n").split("\n") if p.strip()]
                            if len(parts) == 1 and "," in parts[0]:
                                parts = [p.strip() for p in parts[0].split(",") if p.strip()]
                            return parts
                        return []

                    existing_street = normalize_street(existing_data.get("street", []))
                    new_street = normalize_street(value)
                    if existing_street != new_street:
                        logger.info(f"Street mismatch: existing={existing_street}, new={new_street}")
                        return 1  # Street mismatch

                else:
                    if key == "customer_ids":
                        existing_ids = sorted(existing_data.get("customer_ids", []))
                        new_ids = sorted(value)
                        if existing_ids != new_ids:
                            logger.info(f"Customer IDs mismatch: existing={existing_ids}, new={new_ids}")
                            return 1
                    else:
                        if existing_data.get(key) != value:
                            logger.info(f"Field mismatch for {key}: existing={existing_data.get(key)}, new={value}")
                            return 1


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
        

    