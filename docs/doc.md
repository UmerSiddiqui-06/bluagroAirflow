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

| ERP → Magento Entity           | Unique Cross-Platform Identifier   | Notes                                                                 |
|--------------------------------|------------------------------------|-----------------------------------------------------------------------|
| `Customer` → `Company`         | `SIRET`                            | Used to match and deduplicate companies across ERP and Magento         |
| `Contact` → `Customer`         | `email`                            | Used as the unique identifier for customer sync and updates            |
| `Address` → `Customer Address` | Union of ERP and Magento addresses | Deduplicated using normalized address fields (e.g., street, zip, city) |
| `CustomerSubFamily` → `Customer Group` | `caption` ↔ `name`          | Used to cross-reference ERP `CustomerSubFamily` with Magento Customer Groups |

> ⚠️ For addresses, a **union** will be computed between existing addresses in ERP and Magento. Only **unique addresses** (after deduplication) will be retained and synced to Magento.

---

## Step 0.1: Generate Customer Group Payloads from ERP CustomerSubFamily

- **Action:** Loop through ERP `CustomerSubFamily` records and generate Magento payloads.
- **Mapping:**

| ERP Field | Payload Field | Notes          |
|-----------|---------------|----------------|
| `caption` | `group.code`        | Direct mapping |

---

## Step 0.2: Send Customer Group Payloads to Magento

- **API Endpoint:** `POST /V1/customerGroups`
- **Behavior:**
  - On success, the Magento API returns the created `Customer Group` object with its `id`.
  - Store mapping:
    - `CustomerSubFamily.id` → `CustomerGroup.id` in `auxillaryData`

---

## Step 1.1: Generate Payloads from ERP Contacts

1. Loop through all ERP `Contact` entries.
2. Skip contact if the associated ERP `Customer` has `isCustomerAccount == false`.

- If `Contact.IsMainDelivery == true`:
  - Generate **Customer Payload**
  - Generate **Primary Address Payload**
  - Generate **Secondary Address Payload**

- Else:
  - Generate **Primary Address Payload**
  - Generate **Secondary Address Payload**
  - **Lookup ERP** contact where:
    - `AssociatedCustomerId` is the same
    - `IsMainDelivery == true`
  - Retrieve that contact’s `Contact.Id`
  - Use `auxillaryData[Contact.Id]` to determine corresponding Magento `CustomerId`
  - Save all generated address payloads for use in Step 1.3

---

### A. Customer Payload (Only for `IsMainDelivery == true`)

| ERP Field                   | Payload Field                                 | Notes                                                                                                     |
|-----------------------------|-----------------------------------------------|------------------------------------------------------------------------------------------------------------|
| `ContactFields_Civility`   | `gender`                                      | Male → `1`, Female → `2`, Unknown → `0` or omitted                                                        |
| `ContactFields_Civility`   | `prefix`                                      | Direct mapping                                                                                             |
| `ContactFields_Name`       | `lastname`                                    | Direct mapping                                                                                             |
| `ContactFields_FirstName`  | `firstname`                                   | Direct mapping                                                                                             |
| `ContactFields_Fax`        | `fax`                                         | Direct mapping                                                                                             |
| `ContactFields_Email`      | `email`                                       | Direct mapping (unique)                                                                                    |
| `AssociatedCustomerId`     | `company`                                     | **Lookup ERP** `Customer.Name`                                                                             |
| `AssociatedCustomerId`     | `group_id`                                    | **Lookup ERP** `Customer.SubFamilyId` → `auxillaryData[SubFamilyId]`                                       |
| `AssociatedCustomerId`     | `custom_attributes[].modalite_paiement`       | **Lookup ERP** `Customer.SettlementModeId`                                                                 |
| `AssociatedCustomerId`     | `custom_attributes[].franco_port`             | **Lookup ERP** `Customer.xx_Seuil_frais_de_port_gratuit_web`                                               |
| `AssociatedCustomerId`     | `custom_attributes[].company_name`            | **Lookup ERP** `Customer.Name`                                                                             |

---

### B. Address Payloads (Primary and Secondary – Always Generated)

| ERP Field                       | Payload Field         | Notes                        |
|--------------------------------|------------------------|-------------------------------|
| `ContactFields_Civility`       | `prefix`              | Direct mapping                |
| `ContactFields_Name`           | `lastname`            | Direct mapping                |
| `ContactFields_FirstName`      | `firstname`           | Direct mapping                |
| `ContactFields_Phone`          | `Phone Number`        | Direct mapping                |
| `ContactFields_CellPhone`      | `telephone`           | Direct mapping                |
| `ContactFields_Email`          | `email`               | Direct mapping                |
| `AddressFields_Address1`       | `street[0]`           | Direct mapping                |
| `AddressFields_Address2`       | `street[1]`           | Direct mapping                |
| `AddressFields_Address3`       | `street[2]`           | Direct mapping                |
| `AddressFields_Address4`       | `street[3]`           | Direct mapping                |
| `AddressFields_ZipCode`        | `postcode`            | Direct mapping                |
| `AddressFields_City`           | `city`                | Direct mapping                |
| `AddressFields_State`          | `region`              | Direct mapping                |
| `AddressFields_CountryIsoCode` | `country_id`          | Direct mapping                |
| `AssociatedCustomerId`         | `company_name`        | **Lookup ERP** `Customer.Name` |
| `AssociatedCustomerId`         | `vat_tax_id`          | **Lookup ERP** `Customer.IntracommunityVATNumber` |

*(Repeat similar mapping for Secondary Address using `OtherAddressFields_*`)*

---

## Step 1.2: Send Customer Payloads to Magento

- **API:** `POST` or `PUT` to `/V1/customers/`
- **Identifier:** `email` (unique per contact)
- **Post-action:**  
  Store:
  - `Contact.Id` → `Magento Customer.Id`

---

## Step 1.3: Send Contact Address Payloads to Magento

- **API:** `POST` or `PUT` to `/V1/customers/addresses/{addressId}`
- **Magento Address ID resolution:**
  - Create a **union** of ERP-generated and Magento-stored addresses.
  - Deduplicate using normalized combination of:
    - Street Address
    - Zip Code
    - City
- **CustomerId Resolution:**
  - For `IsMainDelivery == true`: use Magento CustomerId from Step 1.2
  - For others: **Lookup ERP** `Contact` where `IsMainDelivery == true` and same `AssociatedCustomerId`, then use `auxillaryData[Contact.Id]`

---

## Step 2.1: Generate ERP Address Payloads

- Loop through entries in the ERP `Address` table.
- For each address, generate the full address payload with enriched fields.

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
| `AssociatedCustomerId`         | `Phone Number`        | **Lookup ERP** `Contact.ContactFields_Phone` where `IsMainDelivery == true`    |
| `AssociatedCustomerId`         | `telephone`           | **Lookup ERP** `Contact.ContactFields_CellPhone` where `IsMainDelivery == true` |
| `AssociatedCustomerId`         | `email`               | **Lookup ERP** `Contact.ContactFields_Email` where `IsMainDelivery == true`    |
| `AssociatedCustomerId`         | `company_name`        | **Lookup ERP** `Customer.Name`                                                 |
| `AssociatedCustomerId`         | `vat_tax_id`          | **Lookup ERP** `Customer.IntracommunityVATNumber`                              |

---

## Step 2.2: Send ERP Address Payloads to Magento

- **API:** `POST` or `PUT` to `/V1/customers/addresses/{addressId}`
- Deduplication is handled by union logic (see Step 1.3)

---

## Step 3.1: Generate Company Payloads from ERP Customers

| ERP Field                          | Payload Field        | Notes                                                    |
|------------------------------------|-----------------------|-----------------------------------------------------------|
| `Id`                               | `super_user_id`       | **Lookup ERP** `Contact.Id` with `IsMainDelivery == true`, then `auxillaryData[Contact.Id]` |
| `Name`                             | `company_name`        | Direct mapping                                            |
| `Name`                             | `legal_name`          | Direct mapping                                            |
| `MainInvoicingAddress_Address1`    | `street[0]`           | Direct mapping                                            |
| `MainInvoicingAddress_ZipCode`     | `postcode`            | Direct mapping                                            |
| `MainInvoicingAddress_City`        | `city`                | Direct mapping                                            |
| `MainInvoicingAddress_Country`     | `country_id`          | Direct mapping                                            |
| `MainInvoicingContact_Phone`       | `telephone`           | Direct mapping                                            |
| `MainInvoicingContact_Email`       | `company_email`       | Direct mapping                                            |
| `SubFamilyId`                      | `customer_group_id`   | **Lookup ERP** `auxillaryData[SubFamilyId]`              |
| `IntracommunityVATNumber`          | `vat_id`              | Direct mapping                                            |
| `SIREN`                            | custom attribute      | Add under `extension_attributes.amcompany_custom_attributes._1747233074347_347` as JSON |

---

## Step 3.2: Send Company Payloads to Magento

- **Create:** `POST /V1/amcompany/company/`
- **Update:** `PUT /V1/amcompany/company/{CompanyId}`
