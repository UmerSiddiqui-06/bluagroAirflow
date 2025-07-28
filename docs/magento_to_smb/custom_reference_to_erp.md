# Task: `CustomReference_to_ERP_Sync`

## Objective  
Synchronize **Magento Custom References** into the ERP system as **Third Reference** records via **CSV output**.

---

## Source  
- **Magento Entity**: `CustomReference`  
- **API Call**: `MagentoAPIClient.CustomReference.get_all(since_date)`

---

## Target  
- **ERP Entity**: `Third Reference`  
- **Output Method**: `SMB.sync_third_reference(payload)`  
- **Output File (if applicable)**: `ThirdReference.csv`

---

## Cross-Platform Identifier

| Magento Field     | ERP Field   | Matching Strategy                               |
|-------------------|-------------|--------------------------------------------------|
| `id_client`       | `ThirdId`   | Translated via `Customer.id_contact_edp` lookup |

---

## Field Mapping

| Magento Field   | ERP Field   | Notes                                                  |
|------------------|-------------|--------------------------------------------------------|
| `id_client`      | `ThirdId`   | Lookup Magento Customer → fetch `id_contact_edp`       |
| `sku_produit`    | `ItemId`    | Direct mapping                                        |
| `value`          | `Reference` | Direct mapping                                        |

---

## Logic Flow

1. Get the timestamp of the last successful DAG run using `get_last_dag_run_successful_date(dag_id)`.
2. Fetch Magento Custom References modified since that timestamp via `MagentoAPIClient.CustomReference.get_all(since_date)`.
3. For each Custom Reference:
   - Use `id_client` to fetch the corresponding Customer and extract `id_contact_edp`.
   - Generate ERP-compatible Third Reference entry using `generate_third_reference_entry(record)`.
   - Sync the entry to ERP via `SMB.sync_third_reference(payload)`.

---

## Function References

- `generate_third_reference_entry(record)`  
  Transforms a Magento Custom Reference record into a format compatible with the ERP `Third Reference` entry.

- `SMB.sync_third_reference(payload)`  
  Sends the transformed payload to the ERP system (or writes to CSV).

- `MagentoAPIClient.Customer.get_by_id(id_client)`  
  Retrieves full Customer record to extract `id_contact_edp` (used as `ThirdId`).

---