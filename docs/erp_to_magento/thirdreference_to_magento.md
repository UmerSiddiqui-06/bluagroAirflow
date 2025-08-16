# ERP → Magento Sync: ThirdReference → ThirdReference (DAG1 Step)

## Source ERP Entity
- **ThirdReference**

## Target Magento Entity
- **ThirdReference**

---

## Source Data
- Retrieved from ERP via:
  ```python
  ERPDatabaseClient.ThirdReference.get_all(last_run_date, 1)
  ```
- Each record contains:
  - `ThirdId`
  - `ItemId`
  - `Reference`

---

## Additional Lookup
- For each record, the corresponding **Magento Customer** is looked up:
  ```python
  MagentoAPIClient.Customer.get_by_id_contact_ebp(record["ThirdId"])
  ```
- Extracted field:
  - `id` → used as `id_client` in payload

---

## Mapping Logic

Payload built by:
```python
generate_third_reference_payload(record)
```

| Magento Field | Source ERP Field / Lookup                                     | Notes                                             |
|---------------|---------------------------------------------------------------|---------------------------------------------------|
| `id_client`   | Magento Customer `id` (looked up via `ThirdId`)               | Ensures reference is tied to the correct customer |
| `sku_produit` | `ItemId`                                                      | SKU of the related product                        |
| `value`       | `Reference`                                                   | Custom reference value                            |

---

## Sync Logic

### Step-by-Step Flow
1. **Get last successful DAG run time**
   ```python
   last_run_date = get_last_dag_run_successful_date(dag_id)
   ```

2. **Fetch ERP ThirdReferences**
   ```python
   third_references = ERPDatabaseClient.ThirdReference.get_all(last_run_date, 1)
   ```
   - If none found → logs warning and exits gracefully.

3. **For each ThirdReference record**
   - Build payload with `generate_third_reference_payload(record)`:
     - Looks up Magento Customer using `ThirdId`
     - Maps fields to payload
   - Send payload via:
     ```python
     MagentoAPIClient.CustomReference.sync(payload)
     ```

4. **Parallel Execution**
   - Uses `ThreadPoolExecutor(max_workers=5)` to process records concurrently.
   - Each result is logged as success/failure.

5. **Logging**
   - Success:
     ```
     ✅ Third reference (ID) processed successfully
     ```
   - Failure:
     ```
     ❌ Failed to process third reference ID: error
     ```

6. **Final Summary**
   Logged as:
   ```
   ✅ sync_third_reference_to_magento completed: X success, Y failed
   ```

---

## Imports & Their Use
- `ThreadPoolExecutor, as_completed`  
  → For concurrent execution of sync operations  
- `MagentoAPIClient`  
  → Handles Magento API calls (customer lookup + reference sync)  
- `ERPDatabaseClient`  
  → Fetches ERP ThirdReference data  
- `get_last_dag_run_successful_date`  
  → Provides incremental sync logic  
- `logger`  
  → Structured logging for successes, failures, and error details  
