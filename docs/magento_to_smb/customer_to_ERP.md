# Task: Customer_to_ERP_Sync

## Objective
Synchronize all Magento Customers into ERP as:
- `Customer` records
- `Contact` records
- `Address` records (Main Delivery and Main Invoicing)

## Source
**Magento Entity**: Customer  
**API Call**: `MagentoAPIClient.get_all_customers()`

## Targets
| Magento → ERP Entity | ERP Output File         |
|----------------------|-------------------------|
| Customer → Customer  | `Customer.csv`          |
| Customer → Contact   | `Contact.csv`           |
| Customer → Address   | `Address.csv` (both delivery & invoicing) |

## Cross-Platform Identifier
| Magento Field | ERP Field              | Matching Strategy |
|----------------|------------------------|-------------------|
| `email`        | `MainDeliveryContact_Email` | Direct match |

---

## Field Mappings

### Customer → Customer

| Magento Field                          | ERP Field                               | Notes                                |
|----------------------------------------|------------------------------------------|--------------------------------------|
| `prefix`                               | `MainDeliveryContact_Civility`           | Direct mapping                       |
| `lastname`                             | `MainDeliveryContact_Name`               | Direct mapping                       |
| `firstname`                            | `MainDeliveryContact_FirstName`          | Direct mapping                       |
| `fax`                                  | `MainDeliveryContact_Fax`                | Direct mapping                       |
| `email`                                | `MainDeliveryContact_Email`              | Direct mapping                       |
| `modalite_paiement`       | `SettlementModeId`                       | Direct mapping                       |
| `franco_port`             | `xx_Seuil_frais_de_port_gratuit_web`     | Direct mapping                       |
| `isMainDelivery.street[0]`             | `MainDeliveryAddress_Address1`           | Direct mapping                       |
| `isMainDelivery.street[1]`             | `MainDeliveryAddress_Address2`           | Direct mapping                       |
| `isMainDelivery.street[2]`             | `MainDeliveryAddress_Address3`           | Direct mapping                       |
| `isMainDelivery.street[3]`             | `MainDeliveryAddress_Address4`           | Direct mapping                       |
| `isMainDelivery.postcode`              | `MainDeliveryAddress_ZipCode`            | Direct mapping                       |
| `isMainDelivery.city`                  | `MainDeliveryAddress_City`               | Direct mapping                       |
| `isMainDelivery.region`                | `MainDeliveryAddress_State`              | Direct mapping                       |
| `isMainDelivery.country_id`            | `MainDeliveryAddress_CountryIsoCode`     | Direct mapping                       |
| `isMainDelivery.telephone`             | `MainDeliveryContact_Phone`              | Direct mapping                       |
| `isMainDelivery.telephone`             | `MainDeliveryContact_CellPhone`          | Fallback if phone is missing         |
| `isMainInvoicing.street[0]`            | `MainInvoicingAddress_Address1`          | Direct mapping                       |
| `isMainInvoicing.street[1]`            | `MainInvoicingAddress_Address2`          | Direct mapping                       |
| `isMainInvoicing.street[2]`            | `MainInvoicingAddress_Address3`          | Direct mapping                       |
| `isMainInvoicing.street[3]`            | `MainInvoicingAddress_Address4`          | Direct mapping                       |
| `isMainInvoicing.postcode`             | `MainInvoicingAddress_ZipCode`           | Direct mapping                       |
| `isMainInvoicing.city`                 | `MainInvoicingAddress_City`              | Direct mapping                       |
| `isMainInvoicing.region`               | `MainInvoicingAddress_State`             | Direct mapping                       |
| `isMainInvoicing.country_id`           | `MainInvoicingAddress_CountryIsoCode`    | Direct mapping                       |
| `isMainInvoicing.telephone`            | `MainInvoicingContact_Phone`              | Direct mapping                       |
| `isMainInvoicing.telephone`            | `MainInvoicingContact_CellPhone`          | Fallback if phone is missing         |

---

### Customer → Contact

| Magento Field   | ERP Field                | Notes            |
|------------------|--------------------------|------------------|
| `prefix`         | `ContactFields_Civility` | Direct mapping   |
| `lastname`       | `ContactFields_Name`     | Direct mapping   |
| `firstname`      | `ContactFields_FirstName`| Direct mapping   |
| `fax`            | `ContactFields_Fax`      | Direct mapping   |
| `email`          | `ContactFields_Email`    | Direct mapping   |
| *Static Value*   | `IsMainDelivery`         | Set to `true`    |

---

### Customer → IsMainDelivery Address

| Magento Field               | ERP Field Source              | Notes             |
|-----------------------------|-------------------------------|-------------------|
| `isMainDelivery.street[0]`  | `AddressFields_Address1`      | Direct mapping    |
| `isMainDelivery.street[1]`  | `AddressFields_Address2`      | Direct mapping    |
| `isMainDelivery.street[2]`  | `AddressFields_Address3`      | Direct mapping    |
| `isMainDelivery.street[3]`  | `AddressFields_Address4`      | Direct mapping    |
| `isMainDelivery.postcode`   | `AddressFields_ZipCode`       | Direct mapping    |
| `isMainDelivery.city`       | `AddressFields_City`          | Direct mapping    |
| `isMainDelivery.region`     | `AddressFields_State`         | Direct mapping    |
| `isMainDelivery.country_id` | `AddressFields_CountryIsoCode`| Direct mapping    |
| *Static Value*              | `IsMainDelivery`              | Set to `true`     |

---

### Customer → IsMainInvoicing Address

| Magento Field                   | ERP Field Source              | Notes             |
|----------------------------------|-------------------------------|-------------------|
| `isMainInvoicing.street[0]`      | `AddressFields_Address1`      | Direct mapping    |
| `isMainInvoicing.street[1]`      | `AddressFields_Address2`      | Direct mapping    |
| `isMainInvoicing.street[2]`      | `AddressFields_Address3`      | Direct mapping    |
| `isMainInvoicing.street[3]`      | `AddressFields_Address4`      | Direct mapping    |
| `isMainInvoicing.postcode`       | `AddressFields_ZipCode`       | Direct mapping    |
| `isMainInvoicing.city`           | `AddressFields_City`          | Direct mapping    |
| `isMainInvoicing.region`         | `AddressFields_State`         | Direct mapping    |
| `isMainInvoicing.country_id`     | `AddressFields_CountryIsoCode`| Direct mapping    |
| *Static Value*                   | `IsMainInvoicing`             | Set to `true`     |

---

## Sync Logic

```python
customers = MagentoAPIClient.get_all_customers()

for payload in customers:
    # Customer → Customer
    customer_entry = generate_customer_entry(payload)
    SMB.sync_customer(customer_entry)

    # Customer → Contact
    contact_entry = generate_delivery_contact_entry(payload)
    SMB.sync_delivery_contact(contact_entry)

    # Customer → IsMainDelivery Address
    shipping_address_entry = generate_shipping_address_entry(payload)
    SMB.sync_delivery_address(shipping_address_entry)

    # Customer → IsMainInvoicing Address
    billing_address_entry = generate_billing_address_entry(payload)
    SMB.sync_invoicing_address(billing_address_entry)
