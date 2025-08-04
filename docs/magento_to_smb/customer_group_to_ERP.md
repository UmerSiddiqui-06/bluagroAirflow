### Magento to ERP: Customer Group → CustomerSubFamily (DAG2 Step)

#### Source Magento Entity
- Customer Group

#### Target ERP Entity
- CustomerSubFamily

#### Source Data
- Fetched via `MagentoAPIClient.CustomerGroup.get_all(last_run_date)`
- Each record is a Magento **Customer Group**

#### Mapping Logic

| ERP Field     | Source (Magento Customer Group) |
|---------------|----------------------------------|
| `Caption`     | `code`                           |

#### Sync Flow

1. Fetch last DAG run timestamp via `get_last_dag_run_successful_date(dag_id)`
2. Fetch all Magento Customer Groups updated since the last run.
3. For each Customer Group:
   - Transform the record using `generate_customer_subfamily_entry(record)`
   - Call `SMBClient.sync_customer_group()` with the transformed payload.

#### Important Notes
- Only the `code` field of Magento Customer Group is mapped.
- The result is used to populate the `Caption` field of ERP CustomerSubFamily.
