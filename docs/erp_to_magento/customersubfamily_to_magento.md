### ERP to Magento: CustomerSubFamily → Customer Group (DAG1 Step)

#### Source ERP Entity
- CustomerSubFamily

#### Target Magento Entity
- Customer Group

---

### Source Data
- Fetched via:  
  `ERPDatabaseClient.CustomerSubFamily.get_all(last_run_date)`
- Each `record` is an ERP CustomerSubFamily object with field:
  - `Caption`

---

### Mapping Logic

#### Magento Customer Group Payload
Generated via: `generate_customer_group_payload(record)`

| Magento Field     | Source (ERP CustomerSubFamily) |
|-------------------|---------------------------------|
| `code`            | `Caption`                      |
| `tax_class_id`    | `3` (static value; typically used for customer tax class) |

---

### Sync Logic

- Determined via `MagentoAPIClient.check_payload_status("customer_group", payload)`
- Sync decision:
  - If status is `-1`: Create via `MagentoAPIClient.CustomerGroup.create(payload)`
  - If status is `1`: Update via `MagentoAPIClient.CustomerGroup.update(payload)`

Executed via:  
```python
send_customer_group_payload(payload)
