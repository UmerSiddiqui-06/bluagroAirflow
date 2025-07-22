# DAG2 – Magento to ERP Synchronization

## GOAL

Sync the following Magento entities into ERP (via CSVs):

| Magento Entity   | ERP Entity         | Output CSV                     |
|------------------|--------------------|---------------------------------|
| Customer Group   | CustomerSubFamily  | `CustomerSubFamily.csv`        |
| Company          | Customer           | `Customer.csv`                 |
| Customer         | Customer & Contact | `Customer.csv`, `Contact.csv`  |
| Address          | Customer & Address | `Customer.csv`, `Address.csv`  |

---

## Cross-Platform Identifier Strategy

| Magento → ERP Entity           | Unique Cross-Platform Identifier       |
|--------------------------------|----------------------------------------|
| `Company` → `Customer`         | `SIREN`                                |
| `Customer` → `Contact`         | `email`                                |
| `Customer Address` → `Address` | `default_billing`, `default_shipping`  |
| `Customer Group` → `CustomerSubFamily` | `name` ↔ `caption`         |

---
## Utility Functions

```python
# ---------------- Magento API Client ----------------
def generate_customersubfamily_entry(payload): 
    # Convert Magento CustomerGroup payload to ERP CustomerSubFamily entry
    ...
def generate_customer_entry(payload): 
    # Convert Magento Company payload to ERP Customer entry
    ...

def generate_contact_entry(payload): 
    # Convert Magento Customer payload to ERP Contact entry
    ...

def generate_shipping_address_entry(payload): 
    # Convert Magento Address payload to ERP Address entry
    ...
def generate_billing_address_entry(payload): 
    # Convert Magento Address payload to ERP Address entry
    ...    
class ApiClientHelper:
    @staticmethod
    def get_customer_email(super_user_id): 
        # Get customer email using Magento super user ID
        ...

    @staticmethod
    def get_CustomerGroup_name(customer_group_id): 
        # Get customer group name from group ID
        ...

    @staticmethod
    def get_Customer_id_by_email(email): 
        # Get Magento customer ID by email
        ...


class SMB:
    @staticmethod
    def create_customersubfamily(entry): 
        # Write CustomerSubFamily entry to ERP CSV
        ...
    
    @staticmethod
    def create_customer(entry): 
        # Write Customer entry to ERP CSV
        ...
    
    @staticmethod
    def create_delivery_contact(entry): 
        # Write Contact entry to ERP CSV
        ...
    
        
    @staticmethod
    def create_delivery_address(entry): 
        # Write Address entry to ERP CSV
        ...
        
    @staticmethod
    def create_invoicing_address(entry): 
        # Write Address entry to ERP CSV
        ...
        
    @staticmethod
    def update_customersubfamily(entry): 
        # Update CustomerSubFamily entry in ERP CSV
        ...
    
    @staticmethod
    def update_customer(entry): 
        # Update Customer entry in ERP CSV
        ...
        
    @staticmethod
    def update_delivery_contact(entry): 
        # Update Contact entry in ERP CSV
        ...
    
        
    @staticmethod
    def update_delivery_address(entry): 
        # Update Address entry in ERP CSV
        ...
        
    @staticmethod
    def update_invoicing_address(entry): 
        # Update Address entry in ERP CSV
        ...
    
class DatabaseHelper:
    @staticmethod
    def get_CustomerSubFamily_id_by_caption(caption): 
        # Get ERP CustomerSubFamily ID using caption
        ...
class SMBHelper:
    @staticmethod
    def check_entry_status(source_entity, target_entity, entry): 
        # Compare source vs target entry to decide create/update
        ...

```
## Step 1 – Sync Customer Group → CustomerSubFamily

### Mapping

| Payload Field | ERP Field  | Notes          |
|---------------|------------|----------------|
| `group.code`  | `caption`  | Direct mapping |

### Sync Logic

```python
groups = MagentoAPIClient.get_all_customer_groups()

for payload in groups:
    customer_group_entry = generate_customersubfamily_entry(payload)
    status = SMBHelper.check_entry_status("Customer Group", "CustomerSubFamily", customer_group_entry)

    if status == -1:
        SMB.create_customersubfamily(customer_group_entry)
    if status == 1:
        SMB.update_customersubfamily(customer_group_entry)
```

---

## Step 2 – Sync Company → Customer

### Mapping

| Payload Field                                             | ERP Field                          | Notes                                                                     |
|-----------------------------------------------------------|------------------------------------|----------------------------------------------------------------------------|
| `super_user_id`                                           | `MainDeliveryContact_Email`        | Use: `ApiClientHelper.get_customer_email(id)`                                 |
| `company_name`                                            | `Name`                             | Direct mapping                                                            |
| `legal_name`                                              | `Name`                             | Direct mapping                                                            |
| `street[0]`                                               | `MainInvoicingAddress_Address1`    | Direct mapping                                                            |
| `street[1]`                                               | `MainInvoicingAddress_Address2`    | Direct mapping                                                            |
| `street[2]`                                               | `MainInvoicingAddress_Address3`    | Direct mapping                                                            |
| `street[3]`                                               | `MainInvoicingAddress_Address4`    | Direct mapping                                                            |
| `postcode`                                                | `MainInvoicingAddress_ZipCode`     | Direct mapping                                                            |
| `city`                                                    | `MainInvoicingAddress_City`        | Direct mapping                                                            |
| `country_id`                                              | `MainInvoicingAddress_CountryIsoCode` | Direct mapping                                                         |
| `telephone`                                               | `MainInvoicingContact_Phone`       | Direct mapping                                                            |
| `telephone`                                               | `MainInvoicingContact_CellPhone`       | Direct mapping                                                            |
| `company_email`                                           | `MainInvoicingContact_Email`       | Direct mapping                                                            |
| `customer_group_id`                                       | `SubFamilyId`                      | Use: `SMB.get_CustomerSubFamily_id_by_caption( ApiClientHelper.get_CustomerGroup_name(customer_group_id) )`             |
| `vat_id`                                                  | `IntracommunityVATNumber`          | Direct mapping                                                            |
| `extension_attributes.amcompany_custom_attributes._1747233074347_347` | `SIREN` | Direct mapping |

### Sync Logic

```python
companies = MagentoAPIClient.get_all_companies()

for payload in companies:
    company_entry = generate_customer_entry(payload)
    status = SMBHelper.check_entry_status("Company", "Customer", company_entry)

    if status == -1:
        SMB.create_customer(company_entry)
    if status == 1:
        SMB.update_customer(company_entry)
```

---

## Step 3 – Sync Customer → Customer and Customer → Contact

### Mapping Customer → Customer

| Payload Field                              | ERP Field                             | Notes                                                  |
|--------------------------------------------|----------------------------------------|--------------------------------------------------------|
| `prefix`                                   | `MainDeliveryContact_Civility`              | Direct mapping                                         |
| `lastname`                                 | `MainDeliveryContact_Name`                  | Direct mapping                                         |
| `firstname`                                | `MainDeliveryContact_FirstName`             | Direct mapping                                         |
| `fax`                                       | `MainDeliveryContact_Fax`                   | Direct mapping                                         |
| `email`                                     | `MainDeliveryContact_Email`                 | Direct mapping                                         |
| `custom_attributes[].modalite_paiement`     | `SettlementModeId`                    | Direct mapping                                         |
| `custom_attributes[].franco_port`           | `xx_Seuil_frais_de_port_gratuit_web`  | Direct mapping                                         |

### Mapping Customer → Contact  

| Payload Field  | ERP Field               | Notes                                                        |
|----------------|--------------------------|--------------------------------------------------------------|
| `gender`       | `ContactFields_Civility` | Civility inferred from gender: 1 → Mr , 2 → Ms , 0 → unknown |
| `prefix`       | `ContactFields_Civility` | Direct mapping                                               |
| `lastname`     | `ContactFields_Name`     | Direct mapping                                               |
| `firstname`    | `ContactFields_FirstName`| Direct mapping                                               |
| `fax`          | `ContactFields_Fax`      | Direct mapping                                               |
| `email`        | `ContactFields_Email`    | Direct mapping                                               |

### Sync Logic

```python
customers = MagentoAPIClient.get_all_customers()

for payload in customers:
    # Customer → Customer
    customer_entry = SMB.generate_customer_entry(payload)
    customer_status = SMBHelper.check_entry_status("Customer", "Customer", customer_entry)
    if customer_status == -1:
        SMB.create_customer(customer_entry)
    if customer_status == 1:
        SMB.update_customer(customer_entry)

    # Customer → Contact
    contact_entry = generate_contact_entry(payload)
    contact_status = SMBHelper.check_entry_status("Customer", "Contact", contact_entry)
    if contact_status == -1:
        SMB.create_delivery_contact(contact_entry)
    if contact_status == 1:
        SMB.update_delivery_contact(contact_entry)
```

---

## Step 4 – Sync Shipping Address → Customer and Shipping Address → Address

### Mapping Shipping Address → Customer

| Payload Field                       | ERP Field Source                   | Notes                                                                 |
|------------------------------------|------------------------------------|-----------------------------------------------------------------------|
| `street[0]`                        | `MainDeliveryAddress_Address1`     | Direct mapping                                                        |
| `street[1]`                        | `MainDeliveryAddress_Address2`     | Direct mapping                                                        |
| `street[2]`                        | `MainDeliveryAddress_Address3`     | Direct mapping                                                        |
| `street[3]`                        | `MainDeliveryAddress_Address4`     | Direct mapping                                                        |
| `postcode`                         | `MainDeliveryAddress_ZipCode`      | Direct mapping                                                        |
| `city`                             | `MainDeliveryAddress_City`         | Direct mapping                                                        |
| `region`                           | `MainDeliveryAddress_State`        | Direct mapping                                                        |
| `country_id`                       | `MainDeliveryAddress_CountryIsoCode` | Direct mapping                                                      |
| `prefix`                           | `MainDeliveryContact_Civility`     | Direct mapping                                                        |
| `firstname`                        | `MainDeliveryContact_FirstName`    | Direct mapping                                                        |
| `lastname`                         | `MainDeliveryContact_Name`         | Direct mapping                                                        |
| `telephone`                        | `MainDeliveryContact_Phone`        | Direct mapping             |
| `telephone`                        | `MainDeliveryContact_CellPhone`        | Direct mapping            |
| `custom_attributes[].email_contact`| `MainDeliveryContact_Email`        | Direct mapping                               |
| `customer_id`                      | `MainDeliveryContact_Email`        | Use: `ApiClientHelper.get_Customer_id_by_email(email)`                            |
| `company_name`                     | `Name`                             | Direct mapping                                                        |
| `vat_tax_id`                       | `IntracommunityVATNumber`          | Direct mapping                                                        |
### Mapping Shipping Address →  Adrdress
| Payload Field     | ERP Field Source          | Notes                        |
|-------------------|---------------------------|-------------------------------|
| `street[0]`       | `AddressFields_Address1`  | Direct mapping                |
| `street[1]`       | `AddressFields_Address2`  | Direct mapping                |
| `street[2]`       | `AddressFields_Address3`  | Direct mapping                |
| `street[3]`       | `AddressFields_Address4`  | Direct mapping                |
| `postcode`        | `AddressFields_ZipCode`   | Direct mapping                |
| `city`            | `AddressFields_City`      | Direct mapping                |
| `region`          | `AddressFields_State`     | Direct mapping                |
| `country_id`      | `AddressFields_CountryIsoCode` | Direct mapping         |
| *Static Value*        | `IsMainDelivery`         | Set to `true`          |
### Sync Logic

```python
shipping_addresses = MagentoAPIClient.get_all_shipping_addresses()

for payload in shipping_addresses:
    # Shipping Address → Customer
    customer_entry = SMB.generate_customer_entry(payload)
    customer_status = SMBHelper.check_entry_status("shipping_address", "Customer", customer_entry)
    if customer_status == -1:
        SMB.create_customer(customer_entry)
    if customer_status == 1:
        SMB.update_customer(customer_entry)

    # Shipping Address → Address
    address_entry = generate_shipping_address_entry(payload)
    address_status = SMBHelper.check_entry_status("shipping_address", "Address", address_entry)
    if address_status == -1:
        SMB.create_delivery_address(address_entry)
    if address_status == 1:
        SMB.update_delivery_address(address_entry)
```

---

## Step 5 – Sync Billing Address → Customer and Billing Address → Address

### Mapping Billing Address → Customer

| Payload Field                       | ERP Field Source                   | Notes                                                                 |
|------------------------------------|------------------------------------|-----------------------------------------------------------------------|
| `street[0]`                        | `MainInvoicingAddress_Address1`    | Direct mapping                                                        |
| `street[1]`                        | `MainInvoicingAddress_Address2`    | Direct mapping                                                        |
| `street[2]`                        | `MainInvoicingAddress_Address3`    | Direct mapping                                                        |
| `street[3]`                        | `MainInvoicingAddress_Address4`    | Direct mapping                                                        |
| `postcode`                         | `MainInvoicingAddress_ZipCode`     | Direct mapping                                                        |
| `city`                             | `MainInvoicingAddress_City`        | Direct mapping                                                        |
| `region`                           | `MainInvoicingAddress_State`       | Direct mapping                                                        |
| `country_id`                       | `MainInvoicingAddress_CountryIsoCode` | Direct mapping                                                      |
| `prefix`                           | `MainDeliveryContact_Civility`    | Direct mapping                                                        |
| `firstname`                        | `MainDeliveryContact_FirstName`   | Direct mapping                                                        |
| `lastname`                         | `MainDeliveryContact_Name`        | Direct mapping                                                        |
| `telephone`                        | `MainDeliveryContact_Phone`       | Direct mapping                                                        |
| `telephone`                        | `MainDeliveryContact_CellPhone`   | Direct mapping (fallback)                                             |
| `custom_attributes[].email_contact`| `MainDeliveryContact_Email`       | Direct mapping                                                        |
| `customer_id`                      | `MainDeliveryContact_Email`       | Use: `ApiClientHelper.get_Customer_id_by_email(email)`                      |
| `company_name`                     | `Name`                             | Direct mapping                                                        |
| `vat_tax_id`                       | `IntracommunityVATNumber`          | Direct mapping                                                        |
### Mapping Billing Address →  Address
| Payload Field     | ERP Field Source          | Notes                        |
|-------------------|---------------------------|-------------------------------|
| `street[0]`       | `AddressFields_Address1`  | Direct mapping                |
| `street[1]`       | `AddressFields_Address2`  | Direct mapping                |
| `street[2]`       | `AddressFields_Address3`  | Direct mapping                |
| `street[3]`       | `AddressFields_Address4`  | Direct mapping                |
| `postcode`        | `AddressFields_ZipCode`   | Direct mapping                |
| `city`            | `AddressFields_City`      | Direct mapping                |
| `region`          | `AddressFields_State`     | Direct mapping                |
| `country_id`      | `AddressFields_CountryIsoCode` | Direct mapping         |
| *Static Value*        | `IsMainInvoicing`         | Set to `true`          |

### Sync Logic

```python
billing_addresses = MagentoAPIClient.get_all_billing_addresses()

for payload in billing_addresses:
    # Billing Address → Customer
    customer_entry = SMB.generate_customer_entry(payload)
    customer_status = SMBHelper.check_entry_status("billing_address", "Customer", customer_entry)
    if customer_status == -1:
        SMB.create_customer(customer_entry)
    if customer_status == 1:
        SMB.update_customer(customer_entry)

    # Billing Address → Address
    address_entry = SMB.generate_billing_address_entry(payload)
    address_status = SMBHelper.check_entry_status("billing_address", "Address", address_entry)
    if address_status == -1:
        SMB.create_invoicing_address(address_entry)
    if address_status == 1:
        SMB.update_invoicing_address(address_entry)

```
