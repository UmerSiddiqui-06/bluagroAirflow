### Magento to ERP: Customer → Customer, Contact, Address (DAG2 Step)

#### Source Magento Entity
- Customer (Magento B2B)
- DefaultShipping and DefaultBilling are used from associated Addresses

#### Target ERP Entities
- Customer
- Contact
- Address

---

### Source Data
- Fetched via:  
  `MagentoAPIClient.Customer.get_all(last_run_date)`
- Each `record` is a Magento Customer with associated:
  - `DefaultShipping`: Address dict
  - `DefaultBilling`: Address dict

---

### Mapping Logic

#### Customer Payload (→ ERP `Customer`)
Generated via: `generate_customer_entry(record)`

| ERP Field                                  | Source (Magento Customer)                                         |
|-------------------------------------------|--------------------------------------------------------------------|
| `Id`                                      | From ERP: Lookup by `id_customer_edp` in `custom_attributes` → Contact → AssociatedCustomerId |
| `SettlementModeId`                        | `modalite_paiement`                                                |
| `xx_Seuil_frais_de_port_gratuit_web`      | `franco_port`                                                      |
| `MainDeliveryContact_Civility`            | `DefaultShipping.prefix`                                           |
| `MainDeliveryContact_Name`                | `DefaultShipping.lastname`                                         |
| `MainDeliveryContact_FirstName`           | `DefaultShipping.firstname`                                        |
| `MainDeliveryContact_Fax`                 | `fax`                                                              |
| `MainDeliveryContact_Email`               | `DefaultShipping.email`                                            |
| `MainDeliveryContact_Phone`               | `DefaultShipping.telephone`                                        |
| `MainDeliveryContact_CellPhone`           | `DefaultShipping.telephone`                                        |
| `MainDeliveryAddress_Address1` → `4`      | `DefaultShipping.street[0-3]`                                      |
| `MainDeliveryAddress_ZipCode`             | `DefaultShipping.postcode`                                         |
| `MainDeliveryAddress_City`                | `DefaultShipping.city`                                             |
| `MainDeliveryAddress_State`               | `DefaultShipping.region`                                           |
| `MainDeliveryAddress_CountryIsoCode`      | `DefaultShipping.country_id`                                       |
| `MainInvoicingAddress_Address1` → `4`     | `DefaultBilling.street[0-3]`                                       |
| `MainInvoicingAddress_ZipCode`            | `DefaultBilling.postcode`                                          |
| `MainInvoicingAddress_City`               | `DefaultBilling.city`                                              |
| `MainInvoicingAddress_State`              | `DefaultBilling.region`                                            |
| `MainInvoicingAddress_CountryIsoCode`     | `DefaultBilling.country_id`                                        |
| `MainInvoicingContact_Civility`           | `DefaultBilling.prefix`                                            |
| `MainInvoicingContact_Name`               | `DefaultBilling.lastname`                                          |
| `MainInvoicingContact_FirstName`          | `DefaultBilling.firstname`                                         |
| `MainInvoicingContact_Email`              | `DefaultBilling.email`                                             |
| `MainInvoicingContact_Phone`              | `DefaultBilling.telephone`                                         |
| `MainInvoicingContact_CellPhone`          | `DefaultBilling.telephone`                                         |

---

#### Delivery Contact Payload (→ ERP `Contact`)
Generated via: `generate_delivery_contact_entry(record)`

| ERP Field               | Source (Magento Customer)      |
|------------------------|--------------------------------|
| `Id`                   | `id_contact_ebp`               |
| `ContactFields_Civility` | `DefaultShipping.prefix`     |
| `ContactFields_Name`     | `DefaultShipping.lastname`   |
| `ContactFields_FirstName`| `DefaultShipping.firstname` |
| `ContactFields_Fax`      | `fax`                        |
| `ContactFields_Email`    | `DefaultShipping.email`      |
| `ContactFields_Phone`    | `DefaultShipping.telephone`  |
| `ContactFields_CellPhone`| `DefaultShipping.telephone` |
| `IsMainDelivery`         | `"true"`                     |

---

#### Invoicing Contact Payload (→ ERP `Contact`)
Generated via: `generate_invoicing_contact_entry(record)`

| ERP Field               | Source (Magento Customer)      |
|------------------------|--------------------------------|
| `Id`                   | `id_contact_ebp`               |
| `ContactFields_Civility` | `DefaultBilling.prefix`      |
| `ContactFields_Name`     | `DefaultBilling.lastname`    |
| `ContactFields_FirstName`| `DefaultBilling.firstname`   |
| `ContactFields_Email`    | `DefaultBilling.email`       |
| `ContactFields_Phone`    | `DefaultBilling.telephone`   |
| `ContactFields_CellPhone`| `DefaultBilling.telephone`   |
| `IsMainInvoicing`        | `"true"`                     |

---

#### Delivery Address Payload (→ ERP `Address`)
Generated via: `generate_delivery_address_entry(record)`

| ERP Field                        | Source (Magento Customer)                   |
|---------------------------------|---------------------------------------------|
| `AssociatedCustomerId`          | ERP Lookup via Contact (`id_contact_ebp`)   |
| `AddressFields_Address1` → `4`  | `DefaultShipping.street[0-3]`               |
| `AddressFields_ZipCode`         | `DefaultShipping.postcode`                  |
| `AddressFields_City`            | `DefaultShipping.city`                      |
| `AddressFields_State`           | `DefaultShipping.region`                    |
| `AddressFields_CountryIsoCode`  | `DefaultShipping.country_id`                |
| `IsMainDelivery`                | `"true"`                                    |

---

#### Invoicing Address Payload (→ ERP `Address`)
Generated via: `generate_invoicing_address_entry(record)`

| ERP Field                        | Source (Magento Customer)                   |
|---------------------------------|---------------------------------------------|
| `AssociatedCustomerId`          | ERP Lookup via Contact (`id_contact_ebp`)   |
| `AddressFields_Address1` → `4`  | `DefaultBilling.street[0-3]`                |
| `AddressFields_ZipCode`         | `DefaultBilling.postcode`                   |
| `AddressFields_City`            | `DefaultBilling.city`                       |
| `AddressFields_State`           | `DefaultBilling.region`                     |
| `AddressFields_CountryIsoCode`  | `DefaultBilling.country_id`                 |
| `IsMainInvoicing`               | `"true"`                                    |

---

### Sync Flow

1. Fetch last DAG run timestamp via:  
   `get_last_dag_run_successful_date(dag_id)`
2. Fetch all Magento Customers updated since the last run using:  
   `MagentoAPIClient.Customer.get_all(last_run_date)`
3. For each Customer:
   - Generate all payloads:
     - `generate_customer_entry`
     - `generate_delivery_contact_entry`
     - `generate_invoicing_contact_entry`
     - `generate_delivery_address_entry`
     - `generate_invoicing_address_entry`
   - Sync to ERP via:
     - `SMBClient.sync_customer(payload)`
     - `SMBClient.sync_delivery_address(payload)`
     - `SMBClient.sync_invoicing_address(payload)`
     - `SMBClient.sync_delivery_contact(payload)`
     - `SMBClient.sync_invoicing_contact(payload)`

---
