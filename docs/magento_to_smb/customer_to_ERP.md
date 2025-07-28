# Task: `Customer_to_ERP_Sync`

## Objective  
Synchronize **Magento Customers** into the ERP system as **Customer**, **Contact**, and **Address** records via **CSV output**.

---

## Source  
- **Magento Entity**: `Customer`  
- **API Call**: `MagentoAPIClient.Customer.get_all(since_date)`

---

## Target  
- **ERP Entities**:
  - `Customer`
  - `Contact` (Main Delivery and Main Invoicing)
  - `Address` (Main Delivery and Main Invoicing)  
- **Output Method**: `SMB.sync_*` methods  
- **Output Files (if applicable)**:
  - `Customer.csv`
  - `Contact.csv`
  - `Address.csv`

---

## Cross-Platform Identifier

| Magento Field      | ERP Field             | Matching Strategy                                 |
|--------------------|-----------------------|--------------------------------------------------|
| `id_contact_ebp`   | `Id` (Contact)        | Direct match                                     |
| `id_contact_ebp`   | `AssociatedCustomerId` | Fetched via `ERPDatabaseClient.Contact.get_by_id()` |

---

## Field Mapping

### 1. **Customer**

| ERP Field                              | Source Field                        |
|----------------------------------------|-------------------------------------|
| `Id`                                   | `ERPDatabaseClient.Contact.get_by_id(record["id_contact_ebp"])["AssociatedCustomerId"]` |
| `SettlementModeId`                     | `record["modalite_paiement"]`       |
| `xx_Seuil_frais_de_port_gratuit_web`   | `record["franco_port"]`             |
| `MainDeliveryContact_Civility`         | `record["DefaultShipping"]["prefix"]`     |
| `MainDeliveryContact_Name`             | `record["DefaultShipping"]["lastname"]`   |
| `MainDeliveryContact_FirstName`        | `record["DefaultShipping"]["firstname"]`  |
| `MainDeliveryContact_Fax`              | `record["fax"]`                            |
| `MainDeliveryContact_Email`            | `record["DefaultShipping"]["email"]`      |
| `MainDeliveryContact_Phone`            | `record["DefaultShipping"]["telephone"]`  |
| `MainDeliveryContact_CellPhone`        | `record["DefaultShipping"]["telephone"]`  |
| `MainDeliveryAddress_Address1`         | `record["DefaultShipping"]["street"][0]`  |
| `MainDeliveryAddress_Address2`         | `record["DefaultShipping"]["street"][1]`  |
| `MainDeliveryAddress_Address3`         | `record["DefaultShipping"]["street"][2]`  |
| `MainDeliveryAddress_Address4`         | `record["DefaultShipping"]["street"][3]`  |
| `MainDeliveryAddress_ZipCode`          | `record["DefaultShipping"]["postcode"]`   |
| `MainDeliveryAddress_City`             | `record["DefaultShipping"]["city"]`       |
| `MainDeliveryAddress_State`            | `record["DefaultShipping"]["region"]`     |
| `MainDeliveryAddress_CountryIsoCode`   | `record["DefaultShipping"]["country_id"]` |
| `MainInvoicingAddress_Address1`        | `record["DefaultBilling"]["street"][0]`   |
| `MainInvoicingAddress_Address2`        | `record["DefaultBilling"]["street"][1]`   |
| `MainInvoicingAddress_Address3`        | `record["DefaultBilling"]["street"][2]`   |
| `MainInvoicingAddress_Address4`        | `record["DefaultBilling"]["street"][3]`   |
| `MainInvoicingAddress_ZipCode`         | `record["DefaultBilling"]["postcode"]`    |
| `MainInvoicingAddress_City`            | `record["DefaultBilling"]["city"]`        |
| `MainInvoicingAddress_State`           | `record["DefaultBilling"]["region"]`      |
| `MainInvoicingAddress_CountryIsoCode`  | `record["DefaultBilling"]["country_id"]`  |
| `MainInvoicingContact_Civility`        | `record["DefaultBilling"]["prefix"]`      |
| `MainInvoicingContact_Name`            | `record["DefaultBilling"]["lastname"]`    |
| `MainInvoicingContact_FirstName`       | `record["DefaultBilling"]["firstname"]`   |
| `MainInvoicingContact_Email`           | `record["DefaultBilling"]["email"]`       |
| `MainInvoicingContact_Phone`           | `record["DefaultBilling"]["telephone"]`   |
| `MainInvoicingContact_CellPhone`       | `record["DefaultBilling"]["telephone"]`   |

---

### 2. **Main Delivery Contact**

| ERP Field                  | Source Field                        |
|----------------------------|-------------------------------------|
| `Id`                       | `record["id_contact_ebp"]`          |
| `ContactFields_Civility`   | `record["DefaultShipping"]["prefix"]`     |
| `ContactFields_Name`       | `record["DefaultShipping"]["lastname"]`   |
| `ContactFields_FirstName`  | `record["DefaultShipping"]["firstname"]`  |
| `ContactFields_Fax`        | `record["fax"]`                            |
| `ContactFields_Email`      | `record["DefaultShipping"]["email"]`      |
| `ContactFields_Phone`      | `record["DefaultShipping"]["telephone"]`  |
| `ContactFields_CellPhone`  | `record["DefaultShipping"]["telephone"]`  |
| `IsMainDelivery`           | `"true"`                             |

---

### 3. **Main Invoicing Contact**

| ERP Field                   | Source Field                       |
|-----------------------------|------------------------------------|
| `Id`                        | `record["id_contact_ebp"]`         |
| `ContactFields_Civility`    | `record["DefaultBilling"]["prefix"]`     |
| `ContactFields_Name`        | `record["DefaultBilling"]["lastname"]`   |
| `ContactFields_FirstName`   | `record["DefaultBilling"]["firstname"]`  |
| `ContactFields_Email`       | `record["DefaultBilling"]["email"]`      |
| `ContactFields_Phone`       | `record["DefaultBilling"]["telephone"]`  |
| `ContactFields_CellPhone`   | `record["DefaultBilling"]["telephone"]`  |
| `IsMainInvoicing`           | `"true"`                            |

---

### 4. **Main Delivery Address**

| ERP Field                     | Source Field                         |
|-------------------------------|--------------------------------------|
| `AssociatedCustomerId`        | `ERPDatabaseClient.Contact.get_by_id(record["id_contact_ebp"])["AssociatedCustomerId"]` |
| `AddressFields_Address1`      | `record["DefaultShipping"]["street"][0]`  |
| `AddressFields_Address2`      | `record["DefaultShipping"]["street"][1]`  |
| `AddressFields_Address3`      | `record["DefaultShipping"]["street"][2]`  |
| `AddressFields_Address4`      | `record["DefaultShipping"]["street"][3]`  |
| `AddressFields_ZipCode`       | `record["DefaultShipping"]["postcode"]`   |
| `AddressFields_City`          | `record["DefaultShipping"]["city"]`       |
| `AddressFields_State`         | `record["DefaultShipping"]["region"]`     |
| `AddressFields_CountryIsoCode`| `record["DefaultShipping"]["country_id"]` |
| `IsMainDelivery`              | `"true"`                             |

---

### 5. **Main Invoicing Address**

| ERP Field                      | Source Field                         |
|--------------------------------|--------------------------------------|
| `AssociatedCustomerId`         | `ERPDatabaseClient.Contact.get_by_id(record["id_contact_ebp"])["AssociatedCustomerId"]` |
| `AddressFields_Address1`       | `record["DefaultBilling"]["street"][0]`   |
| `AddressFields_Address2`       | `record["DefaultBilling"]["street"][1]`   |
| `AddressFields_Address3`       | `record["DefaultBilling"]["street"][2]`   |
| `AddressFields_Address4`       | `record["DefaultBilling"]["street"][3]`   |
| `AddressFields_ZipCode`        | `record["DefaultBilling"]["postcode"]`    |
| `AddressFields_City`           | `record["DefaultBilling"]["city"]`        |
| `AddressFields_State`          | `record["DefaultBilling"]["region"]`      |
| `AddressFields_CountryIsoCode` | `record["DefaultBilling"]["country_id"]`  |
| `IsMainInvoicing`              | `"true"`                              |

---

## Logic Flow

1. Retrieve the last successful DAG run timestamp via `get_last_dag_run_successful_date(dag_id)`.
2. Fetch Magento Customers modified since that time using `MagentoAPIClient.Customer.get_all(last_run_date)`.
3. For each Customer:
   - Generate:
     - Customer payload
     - Main Delivery & Invoicing Contacts
     - Main Delivery & Invoicing Addresses
   - Sync them to ERP using `SMB.sync_*` methods.

---

## Function References

- `generate_customer_entry(record)`  
  → Builds the ERP `Customer` payload from contact + address data.

- `generate_delivery_contact_entry(record)`  
  → Builds `Contact` from shipping info.

- `generate_invoicing_contact_entry(record)`  
  → Builds `Contact` from billing info.

- `generate_delivery_address_entry(record)`  
  → Builds `Address` from shipping info.

- `generate_invoicing_address_entry(record)`  
  → Builds `Address` from billing info.

- `ERPDatabaseClient.Contact.get_by_id(id_contact_ebp)`  
  → Resolves `AssociatedCustomerId` for linking.

- `SMB.sync_customer(...)`, `SMB.sync_*_contact(...)`, `SMB.sync_*_address(...)`  
  → Push each entity to ERP or write to CSV.



---
