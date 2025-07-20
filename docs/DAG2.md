# DAG2 – Magento to ERP Synchronization

## GOAL

Sync the following Magento entities into ERP (via CSVs):

| Magento Entity   | ERP Entity         | Output CSV               |
|------------------|--------------------|---------------------------|
| Customer Group   | CustomerSubFamily  | `CustomerSubFamily.csv`   |
| Company          | Customer           | `Customer.csv`            |
| Customer         | Contact            | `Contact.csv`             |
| Address          | Address            | `Address.csv`             |

> **Note:** No ERP DB write is performed directly — only CSV output.

---

## Cross-Platform Identifier Strategy

| Magento → ERP Entity           | Unique Cross-Platform Identifier       | Notes                                                                 |
|--------------------------------|----------------------------------------|-----------------------------------------------------------------------|
| `Company` → `Customer`         | `SIREN`                                | Used to match and deduplicate customers across Magento and ERP        |
| `Customer` → `Contact`         | `email`                                | Used as the unique identifier for contact sync and updates            |
| `Customer Address` → `Address` | `default_billing`, `default_shipping`  | Only main delivery and invoicing addresses are synced                 |
| `Customer Group` → `CustomerSubFamily` | `name` ↔ `caption`         | Used to cross-reference Magento Customer Groups with ERP SubFamilies  |

---

## Step 0 – Sync Customer Groups → CustomerSubFamily

```python
groups = MagentoAPIClient.get_all_customer_groups()

for group in groups:
    payload = transform_to_customersubfamily_payload(group)
    status = ApiHelper.check_magento_payload_status("CustomerGroup", payload)

    if status == -1:
        SMB.create_customer_group(payload)
    elif status == 1:
        SMB.update_customer_group(payload)
```

---

## Step 1 – Sync Companies → Customer

```python
companies = MagentoAPIClient.get_all_companies()

for company in companies:
    payload = transform_to_customer_payload(company)
    status = ApiHelper.check_magento_payload_status("Customer", payload)

    if status == -1:
        SMB.create_customer(payload)
    elif status == 1:
        SMB.update_customer(payload)
```

---

## Step 2 – Sync Customers → Contact

```python
customers = MagentoAPIClient.get_all_customers()

for customer in customers:
    payload = transform_to_contact_payload(customer)
    status = ApiHelper.check_magento_payload_status("Contact", payload)

    if status == -1:
        SMB.create_contact(payload)
    elif status == 1:
        SMB.update_contact(payload)
```

---

## Step 3 – Sync Addresses → Address

```python
addresses = MagentoAPIClient.get_all_addresses()

for address in addresses:
    payload = transform_to_address_payload(address)
    status = ApiHelper.check_magento_payload_status("Address", payload)

    if status == -1:
        SMB.create_address(payload)
    elif status == 1:
        SMB.update_address(payload)
```
