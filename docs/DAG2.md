# DAG2 – Magento to ERP Synchronization

## GOAL

Sync the following Magento entities into ERP (via CSVs):

| Magento Entity   | ERP Entity         | Output CSV               |
|------------------|--------------------|---------------------------|
| Customer Group   | CustomerSubFamily  | `CustomerSubFamily.csv`   |
| Company          | Customer           | `Customer.csv`            |
| Customer         | Customer & Contact | `Customer.csv`, `Contact.csv` |
| Address          | Customer & Address | `Customer.csv`, `Address.csv` |

---

## Cross-Platform Identifier Strategy

| Magento → ERP Entity           | Unique Cross-Platform Identifier       | Notes                                                  |
|--------------------------------|----------------------------------------|--------------------------------------------------------|
| `Company` → `Customer`         | `SIREN`                                | Used to match and deduplicate customers                |
| `Customer` → `Contact`         | `email`                                | Used as the unique identifier for contact sync         |
| `Customer Address` → `Address` | `default_billing`, `default_shipping`  | Only main delivery and invoicing addresses are synced  |
| `Customer Group` → `CustomerSubFamily` | `name` ↔ `caption`         | Used to cross-reference Magento and ERP groups         |

---

## Step 1 – Sync Customer Group → CustomerSubFamily

```python
groups = MagentoAPIClient.get_all_customer_groups()

for payload in groups:
    customer_group_entry = SMB.generate_customersubfamily_entry(payload)
    status = SMBHelper.check_entry_status("Customer Group", "CustomerSubFamily", customer_group_entry)

    if status == -1:
        SMB.create_customersubfamily(customer_group_entry)
    if status == 1:
        SMB.update_customersubfamily(customer_group_entry)
```

---

## Step 2 – Sync Company → Customer

```python
companies = MagentoAPIClient.get_all_companies()

for payload in companies:
    company_entry = SMB.generate_customer_entry(payload)
    status = SMBHelper.check_entry_status("Company", "Customer", company_entry)

    if status == -1:
        SMB.create_customer(company_entry)
    if status == 1:
        SMB.update_customer(company_entry)
```

---

## Step 3 – Sync Customer → Customer and Customer → Contact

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
    contact_entry = SMB.generate_contact_entry(payload)
    contact_status = SMBHelper.check_entry_status("Customer", "Contact", contact_entry)
    if contact_status == -1:
        SMB.create_contact(contact_entry)
    if contact_status == 1:
        SMB.update_contact(contact_entry)
```

---

## Step 4 – Sync Address → Customer and Address → Address

```python
addresses = MagentoAPIClient.get_all_addresses()

for payload in addresses:
    # Address → Customer
    customer_entry = SMB.generate_customer_entry(payload)
    customer_status = SMBHelper.check_entry_status("Address", "Customer", customer_entry)
    if customer_status == -1:
        SMB.create_customer(customer_entry)
    if customer_status == 1:
        SMB.update_customer(customer_entry)

    # Address → Address
    address_entry = SMB.generate_address_entry(payload)
    address_status = SMBHelper.check_entry_status("Address", "Address", address_entry)
    if address_status == -1:
        SMB.create_address(address_entry)
    if address_status == 1:
        SMB.update_address(address_entry)
```
