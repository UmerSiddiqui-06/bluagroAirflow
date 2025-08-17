# Magento → ERP (SMB) Sync: Customer Group → CustomerSubFamily (DAG2)

## Source Magento Entity
- **Customer Group**

## Target ERP Entity
- **CustomerSubFamily** (stored in SMB as CSV)

---

## Source Data
- Fetched via `MagentoAPIClient.CustomerGroup.get_all(last_run_date)`
- Each record is a Magento **Customer Group** object with fields such as:
  - `code` (string in format `"Id-Caption"` or just `"Caption"`)

---

## Transformation Logic
The function `generate_customer_subfamily_entry(record)` splits the Magento `code` field into two parts:

```python
parts = record["code"].split("-", 1)
if len(parts) == 2:
    id_part, caption_part = parts
else:
    id_part, caption_part = None, parts[0]
```

- If `code` contains a dash (`-`), the first part becomes `Id` and the second part becomes `Caption`.
- If no dash exists, `Id` is `None` and the entire code is treated as `Caption`.

---

## Mapping Logic

| ERP Field | Source (Magento Customer Group `code`)        |
|-----------|-----------------------------------------------|
| `Id`      | Part before the dash (or `None` if no dash)   |
| `Caption` | Part after the dash (or full code if no dash) |

---

## Sync Flow

1. Fetch last DAG run timestamp via `get_last_dag_run_successful_date(dag_id)`.
2. Fetch all Magento Customer Groups updated since the last run.
3. For each Customer Group:
   - Transform the record using `generate_customer_subfamily_entry(record)`.
   - Call `SMBClient.CustomerSubFamily.sync(payload)`, which writes the data to the ERP **CSV store**.
   - Log success or failure per record.
4. At the end, log a summary of successes and failures.

---

## Imports Explanation

- `from core.magento_api_client import MagentoAPIClient`  
  Handles API calls to **Magento** (fetching Customer Group data).  

- `from core.smb_client import SMBClient`  
  Handles saving data into **SMB (ERP system)**, specifically writing ERP entities as CSV files.  

- `from utils.dag_run_time import get_last_dag_run_successful_date`  
  Retrieves the timestamp of the **last successful DAG run**, ensuring only incremental updates are fetched.  

- `from utils.logger import logger`  
  Centralized **logging utility** for tracking sync progress, warnings, and errors.  

---

## Important Notes
- The `code` field in Magento is assumed to store both ERP `Id` and `Caption` in the format `"Id-Caption"`.  
- If the format does not include a dash, only the `Caption` is used and `Id` remains `None`.  
- The target system is **SMB**, where the `CustomerSubFamily` data is persisted as **CSV files**.  
- This ensures compatibility with ERP’s expected file-based integration.
