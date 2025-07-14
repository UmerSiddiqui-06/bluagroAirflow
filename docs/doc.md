# DAG1 – ERP to Magento Synchronization

This document outlines the process of synchronizing data from the ERP system to Magento. It includes mappings between ERP and Magento data models, field-level transformations, and API interactions.

---

## ERP to Magento Table Mapping

| ERP Table           | Magento Entity        |
|---------------------|------------------------|
| `Customer`          | `Company`              |
| `Contact`           | `Customer`             |
| `Address`           | `Customer Address`     |
| `CustomerSubFamily` | `Classification Group` |

---

## Step 0: Sync CustomerSubFamily to Classification Group

- **Action:** Sync ERP `CustomerSubFamily` records to Magento `Classification Group` entities.

- **Behavior:**
  - On **create/update**, the Magento API returns the full `Classification Group` object including the generated or updated `id`.
  - Store the following mappings in `auxillaryData`:
    - `CustomerSubFamily.id` → `Classification Group.id`

- **Purpose:**  
  This mapping is reused during Contact/Customer creation to assign the correct Customer Group in Magento.

---

## Step 1: Process ERP Contacts

- **Action:**
  1. Loop through all ERP `Contact` entries.
  2. **Condition:**  
     - **Skip** processing if the associated ERP `Customer` has `isCustomerAccount == false`.

  3. For each **valid** contact (i.e. associated with a customer where `isCustomerAccount == true`), generate:
     - **Customer Payload** (Magento Customer)
     - **Address Payload 1** (Primary)
     - **Address Payload 2** (Secondary)

### A. Customer Payload Mapping

| ERP Field                   | Payload Field                                 | Notes/Transformation                                                                                                     |
|-----------------------------|-----------------------------------------------|--------------------------------------------------------------------------------------------------------------------------|
| `ContactFields_Civility`   | `gender`                                      | Infer from civility:<br>• Male → `1`<br>• Female → `2`<br>• Not set / Unknown → `0` or leave it out                     |
| `ContactFields_Civility`   | `prefix`                                      | Direct mapping                                                                                                           |
| `ContactFields_Name`       | `lastname`                                    | Direct mapping                                                                                                           |
| `ContactFields_FirstName`  | `firstname`                                   | Direct mapping                                                                                                           |
| `ContactFields_Fax`        | `fax`                                         | Direct mapping                                                                                                           |
| `ContactFields_Email`      | `email`                                       | Direct mapping                                                                                                           |
| `AssociatedCustomerId`     | `company`                                     | Lookup ERP `Customer.Name`                                                                                               |
| `AssociatedCustomerId`     | `group_id`                                    | If `isMainDelivery == true` in associated address:<br>1. Lookup `Customer.SubFamilyId`<br>2. Use `auxillaryData[SubFamilyId]` to get `group_id` |
| `AssociatedCustomerId`     | `custom_attributes[].modalite_paiement`       | Lookup `Customer.SettlementModeId`<br>Set as `{ "attribute_code": "modalite_paiement", "value": ... }`                  |
| `AssociatedCustomerId`     | `custom_attributes[].franco_port`             | Lookup `Customer.xx_Seuil_frais_de_port_gratuit_web`<br>Set as `{ "attribute_code": "franco_port", "value": ... }`       |
| `AssociatedCustomerId`     | `custom_attributes[].company_name`            | Lookup `Customer.Name`<br>Set as `{ "attribute_code": "company_name", "value": ... }`                                    |



### B. Address Payload 1 (Primary Address)

| ERP Field                       | Payload Field         | Notes/Transformation          |
|---------------------------------|------------------------|-------------------------------|
| `ContactFields_Civility`       | `Name Prefix`          | Direct mapping                |
| `ContactFields_Name`           | `Last Name`            | Direct mapping                |
| `ContactFields_FirstName`      | `First Name`           | Direct mapping                |
| `ContactFields_Phone`          | `Phone Number`         | Direct mapping                |
| `ContactFields_CellPhone`      | `Mobile Number`        | Direct mapping                |
| `ContactFields_Email`          | `Email Contact`        | Direct mapping                |
| `AddressFields_Address1`       | `Street Address[0]`    | Direct mapping                |
| `AddressFields_Address2`       | `Street Address[1]`    | Direct mapping                |
| `AddressFields_Address3`       | `Street Address[2]`    | Direct mapping                |
| `AddressFields_Address4`       | `Street Address[3]`    | Direct mapping                |
| `AddressFields_ZipCode`        | `Postal Code`          | Direct mapping                |
| `AddressFields_City`           | `City`                 | Direct mapping                |
| `AddressFields_State`          | `State/Province`       | Direct mapping                |
| `AddressFields_CountryIsoCode` | `Country`              | Direct mapping                |
| `AssociatedCustomerId`         | `Company`              | Lookup ERP `Customer.Name`    |
| `AssociatedCustomerId`         | `VAT Number`           | Lookup `Customer.IntracommunityVATNumber` |

### C. Address Payload 2 (Secondary Address)

| ERP Field                            | Payload Field         | Notes/Transformation           |
|--------------------------------------|------------------------|--------------------------------|
| `ContactFields_Civility`            | `Name Prefix`          | Direct mapping                 |
| `ContactFields_Name`                | `Last Name`            | Direct mapping                 |
| `ContactFields_FirstName`           | `First Name`           | Direct mapping                 |
| `ContactFields_Phone`               | `Phone Number`         | Direct mapping                 |
| `ContactFields_CellPhone`           | `Mobile Number`        | Direct mapping                 |
| `ContactFields_Email`               | `Email Contact`        | Direct mapping                 |
| `OtherAddressFields_Address1`       | `Street Address[0]`    | Direct mapping                 |
| `OtherAddressFields_Address2`       | `Street Address[1]`    | Direct mapping                 |
| `OtherAddressFields_Address3`       | `Street Address[2]`    | Direct mapping                 |
| `OtherAddressFields_Address4`       | `Street Address[3]`    | Direct mapping                 |
| `OtherAddressFields_ZipCode`        | `Postal Code`          | Direct mapping                 |
| `OtherAddressFields_City`           | `City`                 | Direct mapping                 |
| `OtherAddressFields_State`          | `State/Province`       | Direct mapping                 |
| `OtherAddressFields_CountryIsoCode` | `Country`              | Direct mapping                 |
| `AssociatedCustomerId`              | `company_name`         | Lookup `Customer.Name`         |
| `AssociatedCustomerId`              | `VAT Number`           | Lookup `Customer.IntracommunityVATNumber` |

---

## Step 2: Send Customer Payload to Magento

- **API:** `POST` or `PUT` to `/V1/customers/`
- **Post-action:** Store in `auxillaryData`:
-  - `Contact.Id` → `Magento Customer.Id`
- **Note:** Logic to determine **unique identifier** between ERP `Contact` and Magento `Customer` is pending.  
-  _(e.g., based on email, external_id, or custom attribute.)_

---

## Step 3: Send Address Payloads to Magento

- **API:** `POST` or `PUT` to `/V1/addresses/{customerID}`
- **Condition:** Only send payloads where:
  - `Street Address[0]`, `City`, and `Country` are present.
- **Note:** Unique matching logic for Magento Address is pending.

---

## Step 4: Process ERP Addresses

1. Loop through `Address` table.
2. For each address, build a **Base Address Payload**:

### A. Base Address Payload Mapping

| ERP Field                       | Payload Field         | Notes/Transformation      |
|--------------------------------|------------------------|----------------------------|
| `AddressFields_Address1`       | `Street Address[0]`    | Direct mapping             |
| `AddressFields_Address2`       | `Street Address[1]`    | Direct mapping             |
| `AddressFields_Address3`       | `Street Address[2]`    | Direct mapping             |
| `AddressFields_Address4`       | `Street Address[3]`    | Direct mapping             |
| `AddressFields_ZipCode`        | `Postal Code`          | Direct mapping             |
| `AddressFields_City`           | `City`                 | Direct mapping             |
| `AddressFields_State`          | `State/Province`       | Direct mapping             |
| `AddressFields_CountryIsoCode` | `Country`              | Direct mapping             |
| `IsMainInvoicing`              | `Default Billing`      | Direct mapping             |
| `IsMainDelivery`               | `Default Shipping`     | Direct mapping             |

3. For each address, find matching contacts via `AssociatedCustomerId`.
4. Enrich each payload with the following fields:

### B. Enriched Fields via Associated Contact

| ERP Field Source                 | Payload Field     | Notes                             |
|----------------------------------|--------------------|------------------------------------|
| `Contact.ContactFields_Civility` | `Name Prefix`      | From contact                       |
| `Contact.ContactFields_Name`     | `Last Name`        | From contact                       |
| `Contact.ContactFields_FirstName`| `First Name`       | From contact                       |
| `Contact.ContactFields_Phone`    | `Phone Number`     | From contact                       |
| `Contact.ContactFields_Email`    | `Email Contact`    | From contact                       |
| `Customer.Name`                  | `Company`          | From associated customer           |
| `Customer.IntracommunityVATNumber`| `VAT Number`     | From associated customer           |

---

## Step 5: Send Address Payloads to Magento

- **API:** `POST` or `PUT` to `/V1/addresses/{customerID}`
- **Condition:** `Street Address[0]`, `City`, and `Country` must be present.
- **Note:** Address deduplication or ID matching logic still pending.

---

## Step 6: Process ERP Customers

- **Action:** Generate and send Magento Company Payloads from ERP Customers.

### A. Company Payload Mapping

| ERP Field                          | Payload Field        | Notes/Transformation                                                                                   |
|------------------------------------|-----------------------|----------------------------------------------------------------------------------------------------------|
| `Id`                               | `super_user_id`       | Lookup `Contact.Id` where `IsMainDelivery == true`, then `auxillaryData[Contact.Id]`                    |
| `Name`                             | `company_name`        | Direct mapping                                                                                          |
| `Name`                             | `legal_name`          | Direct mapping                                                                                          |
| `MainInvoicingAddress_Address1`    | `street[0]`           | Direct mapping                                                                                          |
| `MainInvoicingAddress_Address2`    | `street[1]`           | Direct mapping                                                                                          |
| `MainInvoicingAddress_Address3`    | `street[2]`           | Direct mapping                                                                                          |
| `MainInvoicingAddress_Address4`    | `street[3]`           | Direct mapping                                                                                          |
| `MainInvoicingAddress_ZipCode`     | `postcode`            | Direct mapping                                                                                          |
| `MainInvoicingAddress_City`        | `city`                | Direct mapping                                                                                          |
| `MainInvoicingAddress_State`       | `state`               | Direct mapping                                                                                          |
| `MainInvoicingAddress_CountryIsoCode` | `country_id`      | Direct mapping                                                                                          |
| `MainInvoicingContact_Phone`       | `telephone`           | Direct mapping                                                                                          |
| `MainInvoicingContact_Email`       | `company_email`       | Direct mapping                                                                                          |
| `SubFamilyId`                      | `customer_group_id`   | Use `auxillaryData[SubFamilyId]` to retrieve Classification Group ID                                    |
| `IntracommunityVATNumber`          | `vat_id`              | Direct mapping                                                                                          |
| `SIREN`                            | `extension_attributes.amcompany_custom_attributes._1747233074347_347`| Add `SIREN` under `extension_attributes.amcompany_custom_attributes` as a JSON-encoded string           |
---

## Step 7: Send Company Payloads to Magento

- **API Endpoints:**
  - `POST /V1/amcompany/company/` – for new Company creation
  - `PUT /V1/amcompany/company/{CompanyId}` – for updating existing companies

- **Condition:**
  - Use `POST` if Company is new (no existing mapping).
  - Use `PUT` if Magento `CompanyId` is known or retrieved previously.

- **Note:**  
  Ensure that `super_user_id` refers to a valid Magento Customer created in **Step 2**.
