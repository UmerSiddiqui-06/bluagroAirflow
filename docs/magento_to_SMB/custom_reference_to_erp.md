### Magento to ERP: Custom Reference → ThirdReference (DAG2 Step)

#### Source Magento Entity
- Custom Reference

#### Target ERP Entity
- ThirdReference (Stored in SMB as CSV files)

---

#### Source Data
- Fetched via `MagentoAPIClient.CustomReference.get_all(last_run_date)`
- Each record is a **Custom Reference** object with the following fields:
  - `id_client`
  - `sku_produit`
  - `value`

---

#### Additional Lookup
- Magento Customer is fetched via `MagentoAPIClient.Customer.get_by_id(id_client)`
- Field `id_customer_edp` is extracted from the `custom_attributes` of the customer
- This becomes the `ThirdId` in ERP.

---

#### Mapping Logic

| ERP Field   | Source (Magento)                                                                  |
|-------------|-----------------------------------------------------------------------------------|
| `ThirdId`   | `custom_attributes.id_customer_edp` from Customer (`id_client` in reference)      |
| `ItemId`    | `sku_produit` from reference                                                      |
| `Reference` | `value` from reference                                                            |

---

#### Sync Flow

1. Fetch last DAG run timestamp via `get_last_dag_run_successful_date(dag_id)`
2. Retrieve all Custom References updated since the last run: `MagentoAPIClient.CustomReference.get_all(last_run_date)`.
3. For each Custom Reference:
   - Use `id_client` to fetch the associated Magento Customer.
   - Extract `id_customer_edp` from the Customer's `custom_attributes`.
   - Build ERP payload via `generate_third_reference_entry(reference)`.
   - Push to ERP as CSV using: `SMBClient.ThirdReference.sync(payload)`.
4. Log summary: number of successes and failures.

---

## Imports Explanation
- **MagentoAPIClient** → Fetches data from Magento (both CustomReference and Customer entities).
- **SMBClient** → Handles writing transformed data into ERP’s CSV layer under ThirdReference.
- **get_last_dag_run_successful_date** / **store_successful_run_time** → Track DAG run timestamps for incremental sync.
- **logger** → Standardized logging for process monitoring.
- **datetime** → Provides time references if needed.
- **extract_custom_attribute_value** → Utility function to safely extract values from Magento customer custom_attributes.

---

## Important Notes
- Sync depends on both CustomReference and Customer entities in Magento.
- If id_contact_ebp is missing from the Customer, the record is skipped (error raised).
- Data is persisted in ERP as CSV files via SMB client.
- Failures are logged individually for traceability.

