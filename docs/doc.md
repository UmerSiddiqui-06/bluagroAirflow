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
def contact_email_to_customer_id(email):
    """ Look up Magento customer ID by contact email. """
    pass

def CustomerSubFamily_caption_to_CustomerGroup_id(caption):
    """ Look up Magento customer group ID by caption. """
    pass

def customer_siren_to_company_id(siren):
    """ Look up Magento company ID by SIREN. """
    pass

def address_default_to_address_id(email, default_type):
    """ Look up address ID by customer email and default flag. """
    pass
```

---

## Step 0: Generate and Send Customer Group Payloads

| ERP Field | Payload Field | Notes                                                   |
|-----------|---------------|---------------------------------------------------------|
| `caption` | `group.code`  | Direct mapping                                          |

### Send APIs

- **POST** `/V1/customerGroups`
- **PUT** `/V1/customerGroups/{id}`  
  → **Use**: `CustomerSubFamily_caption_to_CustomerGroup_id(caption)`

---

## Step 1: Sync per ERP Customer (in order)

---

### Step 1.1: Customer Payload (from MainDeliveryContact)

| ERP Field                             | Payload Field                              | Notes                                                  |
|---------------------------------------|--------------------------------------------|--------------------------------------------------------|
| `ContactFields_Civility`             | `gender`                                   | Male → `1`, Female → `2`, Unknown → `0` or omitted     |
| `ContactFields_Civility`             | `prefix`                                   | Direct mapping                                         |
| `ContactFields_Name`                 | `lastname`                                 | Direct mapping                                         |
| `ContactFields_FirstName`            | `firstname`                                | Direct mapping                                         |
| `ContactFields_Fax`                  | `fax`                                      | Direct mapping                                         |
| `ContactFields_Email`                | `email`                                    | Direct mapping               |
| `SettlementModeId`                   | `custom_attributes[].modalite_paiement`    | Direct mapping                                         |
| `xx_Seuil_frais_de_port_gratuit_web` | `custom_attributes[].franco_port`          | Direct mapping                                         |

### Send APIs

- **POST** `/V1/customers/`
- **PUT** `/V1/customers/{id}`  
  → **Use**: `contact_email_to_customer_id(email)`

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
| `MainDeliveryAddress_State`           | `region`          | Direct mapping                                                        |
| `MainDeliveryAddress_CountryIsoCode`  | `country_id`      | Direct mapping                                                        |
| `MainDeliveryContact_Civility`        | `prefix`          | Direct mapping                                                        |
| `MainDeliveryContact_FirstName`       | `firstname`       | Direct mapping                                                        |
| `MainDeliveryContact_Name`            | `lastname`        | Direct mapping                                                        |
| `MainDeliveryContact_Phone`           | `telephone`       | Use fallback to `MainDeliveryContact_CellPhone` if needed            |
| `MainDeliveryContact_Email`           | `email`           | Direct mapping                                                        |
| `MainDeliveryContact_Email`           | `customer_id`     | **Use**: `contact_email_to_customer_id(email)`                        |
| `Name`                                | `company_name`    | Direct mapping                                                        |
| `IntracommunityVATNumber`             | `vat_tax_id`      | Direct mapping                                                        |
| _Static Value_                        | `default_shipping`| Set to `true`                                                         |

### Send APIs

- **POST** `/V1/customers/addresses/`
- **PUT** `/V1/customers/addresses/{id}`  
  → **Use**: `address_default_to_address_id(email, "shipping")`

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
| `MainInvoicingAddress_State`             | `region`          | Direct mapping                                                        |
| `MainInvoicingAddress_CountryIsoCode`    | `country_id`      | Direct mapping                                                        |
| `MainDeliveryContact_Civility`           | `prefix`          | Direct mapping                                                        |
| `MainDeliveryContact_FirstName`          | `firstname`       | Direct mapping                                                        |
| `MainDeliveryContact_Name`               | `lastname`        | Direct mapping                                                        |
| `MainDeliveryContact_Phone`              | `telephone`       | Use fallback to `MainDeliveryContact_CellPhone` if needed            |
| `MainDeliveryContact_Email`              | `email`           | Direct mapping                                                        |
| `MainDeliveryContact_Email`              | `customer_id`     | **Use**: `contact_email_to_customer_id(email)`                        |
| `Name`                                   | `company_name`    | Direct mapping                                                        |
| `IntracommunityVATNumber`                | `vat_tax_id`      | Direct mapping                                                        |
| _Static Value_                           | `default_billing` | Set to `true`                                                         |

### Send APIs

- **POST** `/V1/customers/addresses/`
- **PUT** `/V1/customers/addresses/{id}`  
  → **Use**: `address_default_to_address_id(email, "billing")`

---

### Step 1.4: Company Payload

| ERP Field                          | Payload Field        | Notes                                                                     |
|------------------------------------|-----------------------|----------------------------------------------------------------------------|
| `MainDeliveryContact_Email`        | `super_user_id`       | **Use**: `contact_email_to_customer_id(email)`                             |
| `Name`                             | `company_name`        | Direct mapping                                                            |
| `Name`                             | `legal_name`          | Direct mapping                                                            |
| `MainInvoicingAddress_Address1`    | `street[0]`           | Direct mapping                                                            |
| `MainInvoicingAddress_Address2`    | `street[1]`           | Direct mapping                                                            |
| `MainInvoicingAddress_Address3`    | `street[2]`           | Direct mapping                                                            |
| `MainInvoicingAddress_Address4`    | `street[3]`           | Direct mapping                                                            |
| `MainInvoicingAddress_ZipCode`     | `postcode`            | Direct mapping                                                            |
| `MainInvoicingAddress_City`        | `city`                | Direct mapping                                                            |
| `MainInvoicingAddress_CountryIsoCode`     | `country_id`          | Direct mapping                                                            |
| `MainInvoicingContact_Phone`       | `telephone`           | Direct mapping                                                            |
| `MainInvoicingContact_Email`       | `company_email`       | Direct mapping                                                            |
| `SubFamilyId`                      | `customer_group_id`   | **Use**: `CustomerSubFamily_caption_to_CustomerGroup_id(caption)`         |
| `IntracommunityVATNumber`          | `vat_id`              | Direct mapping                                                            |
| `SIREN`                            | `extension_attributes.amcompany_custom_attributes._1747233074347_347`      | Direct mapping |

### Send APIs

- **POST** `/V1/amcompany/company/`
- **PUT** `/V1/amcompany/company/{CompanyId}`  
  → **Use**: `customer_siren_to_company_id(siren)`

---
