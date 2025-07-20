# DAG2 – Magento to ERP Synchronization

## GOAL

Sync the following Magento entities into ERP (via CSVs):

| Magento Entity   | ERP Entity         | Output CSV               |
|------------------|--------------------|---------------------------|
| Customer Group   | CustomerSubFamily  | `CustomerSubFamily.csv`   |
| Company          | Customer           | `Customer.csv`            |
| Customer         | Contact            | `Contact.csv`             |
| Address          | Address            | `Address.csv`             |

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
    status = SMBHelper.check_payload_status("Customer Group", "CustomerSubFamily", payload)

    if status == -1:
        SMB.create_customersubfamily(payload)
    if status == 1:
        SMB.update_customersubfamily(payload)
```

---

## Step 2 – Sync Company → Customer

```python
companies = MagentoAPIClient.get_all_companies()

for payload in companies:
    status = SMBHelper.check_payload_status("Company", "Customer", payload)

    if status == -1:
        SMB.create_customer(payload)
    if status == 1:
        SMB.update_customer(payload)
```

---

## Step 3 – Sync Customer → Customer and Customer → Contact

```python
customers = MagentoAPIClient.get_all_customers()

for payload in customers:
    # Customer → Customer
    customer_status = SMBHelper.check_payload_status("Customer", "Customer", payload)
    if customer_status == -1:
        SMB.create_customer(payload)
    if customer_status == 1:
        SMB.update_customer(payload)

    # Customer → Contact
    contact_status = SMBHelper.check_payload_status("Customer", "Contact", payload)
    if contact_status == -1:
        SMB.create_contact(payload)
    if contact_status == 1:
        SMB.update_contact(payload)
```

---

## Step 4 – Sync Address → Customer and Address → Address

```python
addresses = MagentoAPIClient.get_all_addresses()

for payload in addresses:

    # Address → Customer
    customer_status = SMBHelper.check_payload_status("Address", "Customer", payload)
    if customer_status == -1:
        SMB.create_customer(payload)
    if customer_status == 1:
        SMB.update_customer(payload)

    # Address → Address
    address_status = SMBHelper.check_payload_status("Address", "Address", payload)
    if address_status == -1:
        SMB.create_address(payload)
    if address_status == 1:
        SMB.update_address(payload)
```

---

