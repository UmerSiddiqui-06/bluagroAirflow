# DAG1 – ERP to Magento Synchronization

This document outlines the process of synchronizing data from the ERP system to Magento. It includes mappings between ERP and Magento data models, field-level transformations, and API interactions.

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
| `Address` → `Customer Address` | `default_billing`, `default_shipping`  | Since only `IsMainInvoicing` or `IsMainDelivery` addresses are synced, they can be uniquely resolved via these flags |
| `CustomerSubFamily` → `Customer Group` | `caption` ↔ `name`            | Used to cross-reference ERP `CustomerSubFamily` with Magento Customer Groups |

---

## Step 0: Generate All Payloads

Each generated payload must be passed to a **validation function**:

```python
def check_payload_status(payload_type, payload):
    # return:
    # -1 → payload does not exist in Magento (add to create list)
    #  0 → payload exists and is up-to-date (skip)
    #  1 → payload exists but is different (add to update list)
```

For each payload type, prepare two lists:
- `create_<type>_payloads`
- `update_<type>_payloads`

---

### 0.1: Generate Customer Group Payloads from ERP CustomerSubFamily

- **Action:** Loop through ERP `CustomerSubFamily` records and generate Magento payloads.
- **Behavior:** After generating each payload:
  - Call `check_payload_status("customer_group", payload)`
  - Add to:
    - `create_customer_group_payloads` if result is `-1`
    - `update_customer_group_payloads` if result is `1`
    - Skip if result is `0`

| ERP Field | Payload Field | Notes          |
|-----------|---------------|----------------|
| `caption` | `group.code`  | Direct mapping |

---

### 0.2: Generate Customer Payloads from ERP Contacts

1. Loop through all ERP `Contact` entries.
2. Skip contact if the associated ERP `Customer` has `isCustomerAccount == false`.
3. If `Contact.IsMainDelivery == true`:
   - Generate **Customer Payload**
   - Call `check_payload_status("customer", payload)`
   - Add to:
     - `create_customer_payloads` if result is `-1`
     - `update_customer_payloads` if result is `1`
     - Skip if result is `0`

| ERP Field                   | Payload Field                                 | Notes                                                                                                     |
|-----------------------------|-----------------------------------------------|------------------------------------------------------------------------------------------------------------|
| `ContactFields_Civility`   | `gender`                                      | Male → `1`, Female → `2`, Unknown → `0` or omitted                                                        |
| `ContactFields_Civility`   | `prefix`                                      | Direct mapping                                                                                             |
| `ContactFields_Name`       | `lastname`                                    | Direct mapping                                                                                             |
| `ContactFields_FirstName`  | `firstname`                                   | Direct mapping                                                                                             |
| `ContactFields_Fax`        | `fax`                                         | Direct mapping                                                                                             |
| `ContactFields_Email`      | `email`                                       | Direct mapping (unique)                                                                                    |
| `AssociatedCustomerId`     | `custom_attributes[].modalite_paiement`       | **Lookup ERP** `Customer.SettlementModeId`                                                                 |
| `AssociatedCustomerId`     | `custom_attributes[].franco_port`             | **Lookup ERP** `Customer.xx_Seuil_frais_de_port_gratuit_web`                                               |

---

### 0.3: Generate Customer Address Payloads from ERP Address Table

- Loop through entries in the ERP `Address` table.
- **Skip any address where _both_ `IsMainDelivery` and `IsMainInvoicing` are `false`.**
- For each valid address:
  - Generate full address payload
  - Call `check_payload_status("address", payload)`
  - Add to:
    - `create_address_payloads` if result is `-1`
    - `update_address_payloads` if result is `1`
    - Skip if result is `0`

| ERP Field Source                | Payload Field         | Notes                                                                 |
|--------------------------------|------------------------|-----------------------------------------------------------------------|
| `AddressFields_Address1`       | `street[0]`           | Direct mapping                                                        |
| `AddressFields_Address2`       | `street[1]`           | Direct mapping                                                        |
| `AddressFields_Address3`       | `street[2]`           | Direct mapping                                                        |
| `AddressFields_Address4`       | `street[3]`           | Direct mapping                                                        |
| `AddressFields_ZipCode`        | `postcode`            | Direct mapping                                                        |
| `AddressFields_City`           | `city`                | Direct mapping                                                        |
| `AddressFields_State`          | `region`              | Direct mapping                                                        |
| `AddressFields_CountryIsoCode` | `country_id`          | Direct mapping                                                        |
| `IsMainInvoicing`              | `default_billing`     | Direct mapping                                                        |
| `IsMainDelivery`               | `default_shipping`    | Direct mapping                                                        |
| `AssociatedCustomerId`         | `prefix`              | Lookup ERP `Contact.ContactFields_Civility` where `IsMainDelivery == true` |
| `AssociatedCustomerId`         | `firstname`           | Lookup ERP `Contact.ContactFields_FirstName` where `IsMainDelivery == true` |
| `AssociatedCustomerId`         | `lastname`            | Lookup ERP `Contact.ContactFields_Name` where `IsMainDelivery == true`     |
| `AssociatedCustomerId`         | `telephone`           | Lookup ERP `Contact.ContactFields_Phone` where `IsMainDelivery == true`; fallback: `ContactFields_CellPhone` |
| `AssociatedCustomerId`         | `email`               | Lookup ERP `Contact.ContactFields_Email` where `IsMainDelivery == true`    |
| `AssociatedCustomerId`         | `company_name`        | Lookup ERP `Customer.Name`                                                 |
| `AssociatedCustomerId`         | `vat_tax_id`          | Lookup ERP `Customer.IntracommunityVATNumber`                              |

---

### 0.4: Generate Company Payloads from ERP Customers

- For each ERP `Customer`, generate Magento Company payload
- Call `check_payload_status("company", payload)`
- Add to:
  - `create_company_payloads` if result is `-1`
  - `update_company_payloads` if result is `1`
  - Skip if result is `0`

| ERP Field                          | Payload Field        | Notes                                                    |
|------------------------------------|-----------------------|-----------------------------------------------------------|
| `Id`                               | `super_user_id`       | Lookup `Contact` with `IsMainDelivery == true`, use email to fetch Magento ID |
| `Name`                             | `company_name`        | Direct mapping                                            |
| `Name`                             | `legal_name`          | Direct mapping                                            |
| `MainInvoicingAddress_Address1`    | `street[0]`           | Direct mapping                                            |
| `MainInvoicingAddress_ZipCode`     | `postcode`            | Direct mapping                                            |
| `MainInvoicingAddress_City`        | `city`                | Direct mapping                                            |
| `MainInvoicingAddress_Country`     | `country_id`          | Direct mapping                                            |
| `MainInvoicingContact_Phone`       | `telephone`           | Direct mapping                                            |
| `MainInvoicingContact_Email`       | `company_email`       | Direct mapping                                            |
| `SubFamilyId`                      | `customer_group_id`   | Use `CustomerSubFamily.caption` to find Magento Group     |
| `IntracommunityVATNumber`          | `vat_id`              | Direct mapping                                            |
| `SIREN`                            | custom attribute      | Add under `extension_attributes.amcompany_custom_attributes._1747233074347_347` as JSON |

---

## Step 1: Send All Payloads

### 1.1: Send Customer Group Payloads

- **API:** `POST /V1/customerGroups` for `create_customer_group_payloads`
- **API:** `PUT /V1/customerGroups/{id}` for `update_customer_group_payloads`

---

### 1.2: Send Customer Payloads

- **API:** `POST /V1/customers/` for `create_customer_payloads`
- **API:** `PUT /V1/customers/{id}` for `update_customer_payloads`

---

### 1.3: Send Customer Address Payloads

- **API:** `POST /V1/customers/addresses/` for `create_address_payloads`
- **API:** `PUT /V1/customers/addresses/{id}` for `update_address_payloads`
- **Identification:** Use `email` and `default_billing/default_shipping` to find existing address

---

### 1.4: Send Company Payloads

- **API:** `POST /V1/amcompany/company/` for `create_company_payloads`
- **API:** `PUT /V1/amcompany/company/{CompanyId}` for `update_company_payloads`
- **Identification:** Use `SIREN` to find or match company
