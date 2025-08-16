# ERP → Magento Sync: CustomerSubFamily → Customer Group (DAG1)

## Source ERP Entity
- **CustomerSubFamily**

## Target Magento Entity
- **Customer Group**

---

## Source Data
- Retrieved from ERP via:
  ```python
  ERPDatabaseClient.CustomerSubFamily.get_all(last_run_date)
  ```
- Each `record` contains (at minimum):
  - `Id`
  - `Caption`

---

## Mapping Logic

Magento **Customer Group** payload is built by:
```python
generate_customer_group_payload(record)
```

| Magento Field  | Source ERP Field       | Notes                                                              |
|----------------|------------------------|--------------------------------------------------------------------|
| `code`         | `Id` + "-" + `Caption` | Combines ERP ID and Caption to create a unique identifier.         |
| `tax_class_id` | `3` (static)           | Constant value; typically used for the default customer tax class. |

---

## Sync Logic: (For more explanation refer to end)
- The `sync` method internally decides whether to **create** or **update** the record in Magento.
- From a DAG perspective, it’s treated as a black box:
  ```python
  MagentoAPIClient.CustomerGroup.sync(payload)
  ```
---

## Imports & Their Use
- `ThreadPoolExecutor, as_completed`
  → Enables parallel processing of multiple sync operations.
- `MagentoAPIClient`
  → Handles communication with Magento APIs (`CustomerGroup.sync`, or `create/update` depending on chosen documentation style).
- `ERPDatabaseClient`
  → Reads CustomerSubFamily data from ERP.
- `get_last_dag_run_successful_date`
  → Ensures incremental sync (fetches only new/updated records since last run).
- `logger`
  → Provides structured logging for debugging, error tracking, and DAG run summaries.




## Sync Logic

### Step-by-Step Flow
1. **Get last successful DAG run time**
   ```python
   last_run_date = get_last_dag_run_successful_date(dag_id)
   ```

2. **Fetch ERP Subfamilies**
   ```python
   subfamilies = ERPDatabaseClient.CustomerSubFamily.get_all(last_run_date)
   ```
   - If no records are found → logs a warning and exits gracefully.

3. **Process each Subfamily → Magento Customer Group**
   - Build payload with `generate_customer_group_payload(record)`
   - Send payload using:
     ```python
     MagentoAPIClient.CustomerGroup.sync(payload)
     ```

4. **Parallel Execution**
   - Uses `ThreadPoolExecutor(max_workers=5)` to process multiple records simultaneously.
   - Each future returns success/failure.
   - Success and failure counts are aggregated.

5. **Logging**
   - Success:
     `✅ Subfamily (ID) processed successfully`
   - Failure:
     `❌ Failed to process subfamily ID: error`

6. **Final Summary**
   Logged as:
   ```
   ✅ sync_customersubfamily_to_magento completed: X success, Y failed
   ```