# ERP → Magento Sync: Customer → Magento Company & Address (DAG1)

## Source ERP Entity
- **Customer**

## Target Magento Entity
- **Company** (with associated Address & Users)

---

## Source Data
- Retrieved from ERP via:
  ```python
  ERPDatabaseClient.Customer.get_all(last_run_date)
  ```
- Each `record` contains (at minimum):
  - `Id`
  - `Name`
  - `Siren`
  - `IntracommunityVATNumber`
  - `MainInvoicingContact_Email`
  - `MainInvoicingContact_Phone`
  - `MainInvoicingContact_CellPhone`
  - `MainInvoicingAddress_*` fields (Address1–4, ZipCode, City, State, CountryIsoCode)
  - `SubFamilyId`
  - `IsCustomerAccount` (flag controlling sync enablement)

---

## Mapping Logic

Magento **Company** payload is built by:
```python
generate_company_payload(record)
```

| Magento Field       | Source ERP Field / Logic                               | Notes                                                                 |
|---------------------|--------------------------------------------------------|-----------------------------------------------------------------------|
| `company_name`      | `Name`                                                 | Company’s name.                                                       |
| `legal_name`        | `Name`                                                 | Same as company_name.                                                 |
| `company_email`     | `MainInvoicingContact_Email`                           | Primary invoicing contact email.                                      |
| `telephone`         | `MainInvoicingContact_Phone` or `MainInvoicingContact_CellPhone` | Fallback logic used.                                        |
| `vat_tax_id`        | `IntracommunityVATNumber`                              | Company VAT number.                                                   |
| `customer_group_id` | `CustomerGroup.get_by_id_subfamily_ebp(SubFamilyId)`   | Links Company to correct Magento customer group.                      |
| `street`            | Join non-empty invoicing address lines (1–4)           | Joined with newlines.                                                 |
| `postcode`          | `MainInvoicingAddress_ZipCode`                         | Postal code.                                                          |
| `city`              | `MainInvoicingAddress_City`                            | City name.                                                            |
| `region`            | `MainInvoicingAddress_State`                           | State/Region.                                                         |
| `country_id`        | `MainInvoicingAddress_CountryIsoCode`                  | ISO country code.                                                     |   
| `extension_attributes.amcompany_custom_attributes` | JSON-dumped dict of:<br> `_1747233074347_347` → Siren<br> `_1754292691875_875` → Id | Custom attributes stored as JSON.                                      |
| `super_user_id`     | Looked up from ERP main delivery contact → Magento Customer | Critical link: requires main delivery contact to exist in Magento.|
| `customer_ids`      | All Magento customer IDs mapped from ERP contacts (excluding super_user_id) | Associates company with multiple customers.       |

---

## Sync Logic
- **Check sync enablement**: If `IsCustomerAccount == 0`, skip company sync.
- **Super User Resolution**:
  - Fetch ERP main delivery contact.
  - Resolve Magento Customer via `MagentoAPIClient.Customer.get_by_id_contact_ebp()`.
  - Fail hard if super user cannot be resolved.
- **Customer IDs Resolution**:
  - Fetch all ERP contacts for the customer.
  - Map them to Magento Customers (if they exist).
  - Exclude the super user ID from the list.

---

## DAG Execution Logic

### Step-by-Step Flow
1. **Get last successful DAG run time**
   ```python
   last_run_date = get_last_dag_run_successful_date(dag_id)
   ```

2. **Fetch Customers**
   ```python
   rows = ERPDatabaseClient.Customer.get_all(last_run_date)
   ```
   - If no customers found → logs summary and exits.

3. **Process each Customer → Magento Company**
   - If `IsCustomerAccount == 0` → skip with log.
   - Otherwise, build payload with `generate_company_payload(record)`.
   - Send payload via:
     ```python
     MagentoAPIClient.Company.sync(payload)
     ```

4. **Parallel Execution**
   - Uses `ThreadPoolExecutor(max_workers=10)`.
   - Handles multiple company syncs simultaneously.
   - Results classified into: `success`, `failed`, `skipped`.

5. **Logging**
   - Success:
     `✅ Company for customer {Id} processed successfully`
   - Failure:
     `❌ Failed to process customer {Id}: error`
   - Skipped:
     `Skipping customer {Id} as its syncing is disabled`

6. **Final Summary**
   Logged as:
   ```
   ✅ sync_customer_to_magento finished: X success, Y failed, Z skipped
   ```

---

## Imports & Their Use
- `ThreadPoolExecutor, as_completed`  
  → Enables parallel sync of multiple companies.  
- `MagentoAPIClient`  
  → Handles Magento API communication for **Company**, **Customer**, and **CustomerGroup** lookups.  
- `ERPDatabaseClient`  
  → Reads Customer & Contact data from ERP.  
- `get_last_dag_run_successful_date`  
  → Ensures only new/updated records are processed.  
- `json`  
  → Serializes custom attributes before sending to Magento.  
- `logger`  
  → Provides structured logging of skips, errors, and success summary.  
