# DAG1 – ERP to Magento Synchronization

This document outlines the process of synchronizing data from the ERP system to Magento. It includes mappings between ERP and Magento data models, field-level transformations, API interactions, and helper functions.

---

## ERP to Magento Table Mapping

| ERP Table           | Magento Entity        |
|---------------------|------------------------|
| `Customer`          | `Company`              |
| `Contact`           | `Customer`             |
| `Address`           | `Customer Address`     |
| `CustomerSubFamily` | `Customer Group`       |

---

## Cross-Platform Identifier Strategy

| ERP → Magento Entity           | Unique Cross-Platform Identifier       | Notes                                                                 |
|--------------------------------|----------------------------------------|-----------------------------------------------------------------------|
| `Customer` → `Company`         | `SIREN`                                | Used to match and deduplicate companies across ERP and Magento         |
| `Contact` → `Customer`         | `email`                                | Used as the unique identifier for customer sync and updates            |
| `Address` → `Customer Address` | `default_billing`, `default_shipping`  | Only main delivery and main invoicing addresses are synced             |
| `CustomerSubFamily` → `Customer Group` | `caption` ↔ `name`           | Used to cross-reference ERP `CustomerSubFamily` with Magento Customer Groups |

---

## Utility Functions

```python
# ---------------- Magento API Client ----------------

class MagentoAPIClient:
    @staticmethod
    def create_company(payload):
        """POST /V1/amcompany/company/"""
        pass

    @staticmethod
    def update_company(payload):
        """PUT /V1/amcompany/company/{company_id}"""
        pass

    @staticmethod
    def get_company(payload):
        """Check if company exists using SIREN, return current Magento company data."""
        pass

    @staticmethod
    def create_customer(payload):
        """POST /V1/customers/"""
        pass

    @staticmethod
    def get_customer(payload):
        """Look up customer by email"""
        pass

    @staticmethod
    def update_customer(payload):
        """PUT /V1/customers/{customer_id}"""
        pass

    @staticmethod
    def create_customer_address(payload):
        """POST /V1/customers/addresses/"""
        pass

    @staticmethod
    def update_customer_address(payload):
        """PUT /V1/customers/addresses/{address_id}"""
        pass

    @staticmethod
    def get_customer_address(payload):
        """Find address by email and default type"""
        pass

    @staticmethod
    def create_customer_group(payload):
        """POST /V1/customerGroups"""
        pass

    @staticmethod
    def update_customer_group(payload):
        """PUT /V1/customerGroups/{group_id}"""
        pass

    @staticmethod
    def get_customer_group(payload):
        """Look up group by caption (group.code == caption)"""
        pass


# ---------------- Magento API Helper Functions ----------------

class MagentoAPIClient:
    @staticmethod
    def get_customer_id_by_email(email):
        """Look up Magento customer ID by contact email."""
        pass

    @staticmethod
    def get_customerGroup_id_by_name(caption):
        """Look up Magento customer group ID by caption."""
        pass

    @staticmethod
    def get_company_id_by_siren(siren):
        """Look up Magento company ID by SIREN."""
        pass

    @staticmethod
    def get_address_id_by_default_type(email, default_type):
        """Look up address ID by customer email and default flag."""
        pass

    @staticmethod
    def check_payload_status(payload_type, payload):
        """
        Check whether payload needs to be created, skipped, or updated.

        Returns:
        -1 → Payload does not exist (should create)
         0 → Payload exists and is up-to-date (skip)
         1 → Payload exists but differs (should update)
        """
        pass
```

---

## Step 0: Generate and Send Customer Group Payloads

| ERP Field | Payload Field | Notes                                                   |
|-----------|---------------|---------------------------------------------------------|
| `caption` | `group.code`  | Direct mapping                                          |

### Send APIs (with status check)

```python
status = MagentoAPIClient.check_payload_status("customer_group", payload)
if status == -1:
    MagentoAPIClient.create_customer_group(payload)
elif status == 1:
    MagentoAPIClient.update_customer_group(payload)
# else skip
```

---

## Step 1: Sync per ERP Customer (in order)

---

### Step 1.1: Customer Payload (from MainDeliveryContact)

| ERP Field                             | Payload Field                              | Notes                                                  |
|---------------------------------------|--------------------------------------------|--------------------------------------------------------|
| `MainDeliveryContact_Civility`             | `gender`                                   | Male → `1`, Female → `2`, Unknown → `0` or omitted     |
| `MainDeliveryContact_Civility`             | `prefix`                                   | Direct mapping                                         |
| `MainDeliveryContact_Name`                 | `lastname`                                 | Direct mapping                                         |
| `MainDeliveryContact_FirstName`            | `firstname`                                | Direct mapping                                         |
| `MainDeliveryContact_Fax`                  | `fax`                                      | Direct mapping                                         |
| `MainDeliveryContact_Email`                | `email`                                    | Direct mapping                                         |
| `SettlementModeId`                   | `custom_attributes[].modalite_paiement`    | Direct mapping                                         |
| `xx_Seuil_frais_de_port_gratuit_web` | `custom_attributes[].franco_port`          | Direct mapping                                         |

### Send APIs (with status check)

```python
status = MagentoAPIClient.check_payload_status("customer", payload)
if status == -1:
    MagentoAPIClient.create_customer(payload)
elif status == 1:
    MagentoAPIClient.update_customer(payload)
# else skip
```

---

### Step 1.2: Default Shipping Address Payload

| ERP Field Source                      | Payload Field     | Notes                                                                 |
|---------------------------------------|-------------------|-----------------------------------------------------------------------|
| `MainDeliveryAddress_Address1`        | `street[0]`       | Direct mapping                                                        |
| `MainDeliveryAddress_Address2`        | `street[1]`       | Direct mapping                                                        |
| `MainDeliveryAddress_Address3`        | `street[2]`       | Direct mapping                                                        |
| `MainDeliveryAddress_Address4`        | `street[3]`       | Direct mapping                                                        |
| `MainDeliveryAddress_ZipCode`         | `postcode`        | Direct mapping                                                        |
| `MainDeliveryAddress_City`            | `city`            | Direct mapping                                                        |
| `MainDeliveryAddress_State`           | `region.region`          | Direct mapping                                                        |
| `MainDeliveryAddress_CountryIsoCode`  | `country_id`      | Direct mapping                                                        |
| `MainDeliveryContact_Civility`        | `prefix`          | Direct mapping                                                        |
| `MainDeliveryContact_FirstName`       | `firstname`       | Direct mapping                                                        |
| `MainDeliveryContact_Name`            | `lastname`        | Direct mapping                                                        |
| `MainDeliveryContact_Phone`           | `telephone`       | Use fallback to `MainDeliveryContact_CellPhone` if needed             |
| `MainDeliveryContact_Email`           | `custom_attributes[].email_contact`           | Added in `custom_attributes` array                                                        |
| `MainDeliveryContact_Email`           | `customer_id`     | Use: `get_customer_id_by_email(email)`                            |
| `Name`                                | `company_name`    | Direct mapping                                                        |
| `IntracommunityVATNumber`             | `vat_tax_id`      | Direct mapping                                                        |
| _Static Value_                        | `default_shipping`| Set to `true`                                                         |

### Send APIs (with status check)

```python
status = MagentoAPIClient.check_payload_status("address_shipping", payload)
if status == -1:
    MagentoAPIClient.create_customer_address(payload)
elif status == 1:
    MagentoAPIClient.update_customer_address(payload)
# else skip
```

---

### Step 1.3: Default Billing Address Payload

| ERP Field Source                         | Payload Field     | Notes                                                                 |
|------------------------------------------|-------------------|-----------------------------------------------------------------------|
| `MainInvoicingAddress_Address1`          | `street[0]`       | Direct mapping                                                        |
| `MainInvoicingAddress_Address2`          | `street[1]`       | Direct mapping                                                        |
| `MainInvoicingAddress_Address3`          | `street[2]`       | Direct mapping                                                        |
| `MainInvoicingAddress_Address4`          | `street[3]`       | Direct mapping                                                        |
| `MainInvoicingAddress_ZipCode`           | `postcode`        | Direct mapping                                                        |
| `MainInvoicingAddress_City`              | `city`            | Direct mapping                                                        |
| `MainInvoicingAddress_State`             | `region.region`          | Direct mapping                                                        |
| `MainInvoicingAddress_CountryIsoCode`    | `country_id`      | Direct mapping                                                        |
| `MainDeliveryContact_Civility`           | `prefix`          | Direct mapping                                                        |
| `MainDeliveryContact_FirstName`          | `firstname`       | Direct mapping                                                        |
| `MainDeliveryContact_Name`               | `lastname`        | Direct mapping                                                        |
| `MainDeliveryContact_Phone`              | `telephone`       | Use fallback to `MainDeliveryContact_CellPhone` if needed             |
| `MainDeliveryContact_Email`              | `custom_attributes[].email_contact`           | Added in `custom_attributes` array                                                        |
| `MainDeliveryContact_Email`              | `customer_id`     | Use: `get_customer_id_by_email(email)`                            |
| `Name`                                   | `company_name`    | Direct mapping                                                        |
| `IntracommunityVATNumber`                | `vat_tax_id`      | Direct mapping                                                        |
| _Static Value_                           | `default_billing` | Set to `true`                                                         |

### Send APIs (with status check)

```python
status = MagentoAPIClient.check_payload_status("address_billing", payload)
if status == -1:
    MagentoAPIClient.create_customer_address(payload)
elif status == 1:
    MagentoAPIClient.update_customer_address(payload)
# else skip
```

---

### Step 1.4: Company Payload

| ERP Field                          | Payload Field        | Notes                                                                     |
|------------------------------------|-----------------------|----------------------------------------------------------------------------|
| `MainDeliveryContact_Email`        | `super_user_id`       | Use: `get_customer_id_by_email(email)`                                 |
| `Name`                             | `company_name`        | Direct mapping                                                            |
| `Name`                             | `legal_name`          | Direct mapping                                                            |
| `MainInvoicingAddress_Address1`    | `street[0]`           | Direct mapping                                                            |
| `MainInvoicingAddress_Address2`    | `street[1]`           | Direct mapping                                                            |
| `MainInvoicingAddress_Address3`    | `street[2]`           | Direct mapping                                                            |
| `MainInvoicingAddress_Address4`    | `street[3]`           | Direct mapping                                                            |
| `MainInvoicingAddress_ZipCode`     | `postcode`            | Direct mapping                                                            |
| `MainInvoicingAddress_City`        | `city`                | Direct mapping                                                            |
| `MainInvoicingAddress_CountryIsoCode` | `country_id`       | Direct mapping                                                            |
| `MainInvoicingContact_Phone`       | `telephone`           | Fallback to `MainInvoicingContact_CellPhone` if needed mapping                                                            |
| `MainInvoicingContact_Email`       | `company_email`       | Direct mapping                                                            |
| `SubFamilyId`                      | `customer_group_id`   | Use: `get_customerGroup_id_by_name(caption)`             |
| `IntracommunityVATNumber`          | `vat_id`              | Direct mapping                                                            |
| `SIREN`                            | `extension_attributes.amcompany_custom_attributes._1747233074347_347` | Direct mapping |

### Send APIs (with status check)

```python
status = MagentoAPIClient.check_payload_status("company", payload)
if status == -1:
    MagentoAPIClient.create_company(payload)
elif status == 1:
    MagentoAPIClient.update_company(payload)
# else skip
```

---
