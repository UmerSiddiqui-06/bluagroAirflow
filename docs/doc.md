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

### 0.1: Generate Customer Group Payloads from ERP CustomerSubFamily

- **Action:** Loop through ERP `CustomerSubFamily` records and generate Magento payloads.
- **Behavior:** After generating each payload, **append it to a list of `customer_group_payloads`**.

| ERP Field | Payload Field | Notes          |
|-----------|---------------|----------------|
| `caption` | `group.code`  | Direct mapping |

---

### 0.2: Generate Customer Payloads from ERP Contacts

1. Loop through all ERP `Contact` entries.
2. Skip contact if the associated ERP `Customer` has `isCustomerAccount == false`.
3. If `Contact.IsMainDelivery == true`:
   - Generate **Customer Payload**
   - **Append it to list `customer_payloads`**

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
  - Generate full address payload with enriched fields
  - **Append it to list `address_payloads`**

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
| `AssociatedCustomerId`         | `prefix`              | **Lookup ERP** `Contact.ContactFields_Civility` where `IsMainDelivery == true` |
| `AssociatedCustomerId`         | `firstname`           | **Lookup ERP** `Contact.ContactFields_FirstName` where `IsMainDelivery == true` |
| `AssociatedCustomerId`         | `lastname`            | **Lookup ERP** `Contact.ContactFields_Name` where `IsMainDelivery == true`     |
| `AssociatedCustomerId`         | `telephone`           | **Lookup ERP** `Contact.ContactFields_Phone` where `IsMainDelivery == true`; if not present, use `Contact.ContactFields_CellPhone` |
| `AssociatedCustomerId`         | `email`               | **Lookup ERP** `Contact.ContactFields_Email` where `IsMainDelivery == true`    |
| `AssociatedCustomerId`         | `company_name`        | **Lookup ERP** `Customer.Name`                                                 |
| `AssociatedCustomerId`         | `vat_tax_id`          | **Lookup ERP** `Customer.IntracommunityVATNumber`                              |

---

### 0.4: Generate Company Payloads from ERP Customers

- For each ERP `Customer`, generate Magento Company payload
- **Append each to list `company_payloads`**

| ERP Field                          | Payload Field        | Notes                                                    |
|------------------------------------|-----------------------|-----------------------------------------------------------|
| `Id`                               | `super_user_id`       | **Lookup ERP** `Contact` with `IsMainDelivery == true`, then use their `email` to fetch Magento ID |
| `Name`                             | `company_name`        | Direct mapping                                            |
| `Name`                             | `legal_name`          | Direct mapping                                            |
| `MainInvoicingAddress_Address1`    | `street[0]`           | Direct mapping                                            |
| `MainInvoicingAddress_ZipCode`     | `postcode`            | Direct mapping                                            |
| `MainInvoicingAddress_City`        | `city`                | Direct mapping                                            |
| `MainInvoicingAddress_Country`     | `country_id`          | Direct mapping                                            |
| `MainInvoicingContact_Phone`       | `telephone`           | Direct mapping                                            |
| `MainInvoicingContact_Email`       | `company_email`       | Direct mapping                                            |
| `SubFamilyId`                      | `customer_group_id`   | **Use** `CustomerSubFamily.caption` to find Magento Group |
| `IntracommunityVATNumber`          | `vat_id`              | Direct mapping                                            |
| `SIREN`                            | custom attribute      | Add under `extension_attributes.amcompany_custom_attributes._1747233074347_347` as JSON |

---

## Step 1: Send All Payloads

### 1.1: Send Customer Group Payloads to Magento

- **Send all `customer_group_payloads`**
- **API Endpoint:** `POST /V1/customerGroups`
- **Behavior:**
  - On success, the Magento API returns the created `Customer Group` object.
  - Magento-side references can later be retrieved using `caption` (group.code).

---

### 1.2: Send Customer Payloads to Magento

- **Send all `customer_payloads`**
- **API:** `POST` or `PUT` to `/V1/customers/`
- **Identifier:** `email` (unique per contact)
- **Post-action:**  
  Use `email` to look up the `Customer Id` later if needed.

---

### 1.3: Send ERP Address Payloads to Magento

- **Send all `address_payloads`**
- **API:** `POST` or `PUT` to `/V1/customers/addresses/{addressId}`
- **Magento Address Identification Strategy:**
  - Since only `IsMainDelivery` or `IsMainInvoicing` addresses are synced:
    - Use the customer `email` (from main delivery contact) to retrieve the Magento Customer.
    - Identify existing addresses via `default_billing` and `default_shipping` flags.
    - If matching address exists for that flag, **update** it.
    - Else, **create** new.

---

### 1.4: Send Company Payloads to Magento

- **Send all `company_payloads`**
- **Create:** `POST /V1/amcompany/company/`
- **Update:** `PUT /V1/amcompany/company/{CompanyId}`
- **Customer Lookup:** Use `SIREN` as unique identifier to find or match Magento company
