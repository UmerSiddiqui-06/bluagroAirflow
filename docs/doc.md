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
  - On **create/update**, the Magento API returns the **full Classification Group object**, including the generated or updated `id`.
  - Store the following mappings in an auxiliary structure called `auxillaryData`:
    - `CustomerSubFamily.id` → `Classification Group.id`

- **Purpose:**  
  This mapping will be reused during contact/customer creation to associate Magento Customers with the correct Classification Group.

- **Status:** _In progress_  
  _(Detailed field mappings and payload shape to be defined.)_

---

## Step 1: Process ERP Contacts

For each contact in the ERP `Contact` table, the integration will:

1. Loop through all ERP `Contact` entries.
2. For each contact, generate three payloads:
   - **Customer Payload** (Magento Customer)
   - **Address Payload 1** (Primary Address)
   - **Address Payload 2** (Secondary/Other Address)
---

## Field Mapping and Payload Construction

### A. Customer Payload

| ERP Field                   | Payload Field     | Notes/Transformation                                      |
|-----------------------------|--------------------|------------------------------------------------------------|
| `ContactFields_Civility`   | `gender`           | Infer from civility:<br>• Male → `1`<br>• Female → `2`<br>• Not set / Unknown → `0` or leave it out |
| `ContactFields_Civility`   | `prefix`           | Direct mapping                                             |
| `ContactFields_Name`       | `lastname`         | Direct mapping                                             |
| `ContactFields_FirstName`  | `firstname`        | Direct mapping                                             |
| `ContactFields_Fax`        | `Fax`              | Direct mapping                                             |
| `ContactFields_Email`      | `email`            | Direct mapping                                             |
| `AssociatedCustomerId`     | `company`          | Lookup ERP `Customer.Name`                                 |
| `AssociatedCustomerId`     | `group_id`         | **Set only if** `IsMainDelivery` is `true` in any associated address for the contact.<br>Steps:<br>1. Find `Customer` where `Customer.Id == Contact.AssociatedCustomerId`<br>2. Get `Customer.SubFamilyId`<br>3. Lookup `Classification Group.id` using `auxillaryData[Customer.SubFamilyId]`<br>4. Set `group_id = Classification Group.id` |
| `AssociatedCustomerId`               | `Modalité de paiement`     | Lookup ERP `Customer.SettlementModeId`   |
| `AssociatedCustomerId`               | `Franco de port`           | Lookup ERP <br>`Customer.xx_Seuil_frais_de_port_gratuit_web`|

---

### B. Address Payload 1 (Primary Address)

| ERP Field                       | Payload Field         | Notes/Transformation                                      |
|---------------------------------|------------------------|------------------------------------------------------------|
| `ContactFields_Civility`       | `Name Prefix`          | Direct mapping                                             |
| `ContactFields_Name`           | `Last Name`            | Direct mapping                                             |
| `ContactFields_FirstName`      | `First Name`           | Direct mapping                                             |
| `ContactFields_Phone`          | `Phone Number`         | Direct mapping                                             |
| `ContactFields_CellPhone`      | `Mobile Number`        | Direct mapping                                             |
| `ContactFields_Email`          | `Email Contact`        | Direct mapping                                             |
| `AddressFields_Address1`       | `Street Address[0]`    | Direct mapping                                             |
| `AddressFields_Address2`       | `Street Address[1]`    | Direct mapping                                             |
| `AddressFields_Address3`       | `Street Address[2]`    | Direct mapping                                             |
| `AddressFields_Address4`       | `Street Address[3]`    | Direct mapping                                             |
| `AddressFields_ZipCode`        | `Postal Code`          | Direct mapping                                             |
| `AddressFields_City`           | `City`                 | Direct mapping                                             |
| `AddressFields_State`          | `State/Province`       | Direct mapping                                             |
| `AddressFields_CountryIsoCode` | `Country`              | Direct mapping                                             |
| `AssociatedCustomerId`         | `Company`              | Lookup ERP `Customer.Name`                                 |
| `AssociatedCustomerId`         | `VAT Number`           | Lookup ERP `Customer.IntracommunityVATNumber`              |

---

### C. Address Payload 2 (Secondary Address)

| ERP Field                            | Payload Field         | Notes/Transformation                                      |
|--------------------------------------|------------------------|------------------------------------------------------------|
| `ContactFields_Civility`            | `Name Prefix`          | Direct mapping                                             |
| `ContactFields_Name`                | `Last Name`            | Direct mapping                                             |
| `ContactFields_FirstName`           | `First Name`           | Direct mapping                                             |
| `ContactFields_Phone`               | `Phone Number`         | Direct mapping                                             |
| `ContactFields_CellPhone`           | `Mobile Number`        | Direct mapping                                             |
| `ContactFields_Email`               | `Email Contact`        | Direct mapping                                             |
| `OtherAddressFields_Address1`       | `Street Address[0]`    | Direct mapping                                             |
| `OtherAddressFields_Address2`       | `Street Address[1]`    | Direct mapping                                             |
| `OtherAddressFields_Address3`       | `Street Address[2]`    | Direct mapping                                             |
| `OtherAddressFields_Address4`       | `Street Address[3]`    | Direct mapping                                             |
| `OtherAddressFields_ZipCode`        | `Postal Code`          | Direct mapping                                             |
| `OtherAddressFields_City`           | `City`                 | Direct mapping                                             |
| `OtherAddressFields_State`          | `State/Province`       | Direct mapping                                             |
| `OtherAddressFields_CountryIsoCode` | `Country`              | Direct mapping                                             |
| `AssociatedCustomerId`              | `company_name`         | Lookup ERP `Customer.Name`                                 |
| `AssociatedCustomerId`              | `VAT Number`           | Lookup ERP `Customer.IntracommunityVATNumber`              |

---

## Step 2: Send Customer Payload to Magento

- **Action:** Create or update Magento customer.
- **API:** `POST` or `PUT` to `/V1/customers/`
- **Post-action:** Store in `auxillaryData`:
  - `Contact.Id` → `Magento Customer.Id`
- **Note:** Logic to determine **unique identifier** between ERP `Contact` and Magento `Customer` is pending.  
  _(e.g., based on email, external_id, or custom attribute.)_

---

## Step 3: Send Address Payloads to Magento

- **Prerequisite:** Magento `customerID` obtained from Step 2.
- **API:** `POST` or `PUT` to `/V1/addresses/{customerID}`
- **Payloads:**
  - Address Payload 1 (Primary)
  - Address Payload 2 (Secondary)

- **Condition:**  
  Send address payload **only if all three fields** are filled:
  - `Street Address[0]`
  - `City`
  - `Country`  
  If any of these fields are missing or empty, **skip creation or update** for that address payload.

- **Note:** Logic to determine **unique identifier** between ERP Address and Magento Address is still pending.  

---

## Step 4: Process ERP Addresses

1. Loop through all entries in the ERP `Address` table.
2. For each address, generate a **Base Address Payload** using the following mappings:

### A. Base Address Payload (From Address Table)

| ERP Field                       | Payload Field         | Notes/Transformation        |
|--------------------------------|------------------------|------------------------------|
| `AddressFields_Address1`       | `Street Address[0]`    | Direct mapping               |
| `AddressFields_Address2`       | `Street Address[1]`    | Direct mapping               |
| `AddressFields_Address3`       | `Street Address[2]`    | Direct mapping               |
| `AddressFields_Address4`       | `Street Address[3]`    | Direct mapping               |
| `AddressFields_ZipCode`        | `Postal Code`          | Direct mapping               |
| `AddressFields_City`           | `City`                 | Direct mapping               |
| `AddressFields_State`          | `State/Province`       | Direct mapping               |
| `AddressFields_CountryIsoCode` | `Country`              | Direct mapping               |
| `IsMainInvoicing`              | `Default Billing`      | Direct mapping               |
| `IsMainDelivery`               | `Default Shipping`     | Direct mapping               |

3. For each `Address`, find all `Contact` rows where `Contact.AssociatedCustomerId == Address.AssociatedCustomerId`.

4. For each matching contact, create a **copy of the base address payload** and enrich it with customer-related fields, based on `AssociatedCustomerId`.

### B. Enriched Fields (From **Contact** and **Customer** Tables via `AssociatedCustomerId`)

| ERP Field (via `AssociatedCustomerId`) | Payload Field   | Notes/Transformation                              |
|----------------------------------------|------------------|----------------------------------------------------|
| `AssociatedCustomerId`                 | `Name Prefix`    | Lookup `Contact.ContactFields_Civility`         |
| `AssociatedCustomerId`                 | `Last Name`      | Lookup `Contact.ContactFields_Name`             |
| `AssociatedCustomerId`                 | `First Name`     | Lookup `Contact.ContactFields_FirstName`        |
| `AssociatedCustomerId`                 | `Company`        | Lookup `Customer.Name`                          |
| `AssociatedCustomerId`                 | `Phone Number`   | Lookup `Contact.ContactFields_Phone`            |
| `AssociatedCustomerId`                 | `VAT Number`     | Lookup `Customer.IntracommunityVATNumber`       |
| `AssociatedCustomerId`                 | `Email Contact`  | Lookup `Contact.ContactFields_Email`            |

- **Note:** Each **Address** will generate **as many payloads as there are matching Contacts** with the same `AssociatedCustomerId`.

---

## Step 5: Send Address Payloads to Magento

- **Prerequisite:** Magento `customerID` obtained from Step 2 for each corresponding contact.
- **API:** `POST` or `PUT` to `/V1/addresses/{customerID}`
- **Payloads:** All generated address payloads from Step 4

- **Condition:**  
  Send an address payload **only if** the following fields are present:
  - `Street Address[0]`
  - `City`
  - `Country`

- **Note:** Logic to determine **unique identifier** between ERP Address and Magento Address is still pending.
