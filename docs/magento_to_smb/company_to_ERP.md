### Magento to ERP: Company → Customer (DAG2 Step)

#### Source Magento Entity
- Company (Magento B2B)

#### Target ERP Entity
- Customer (SMB)

#### Source Data
- Fetched via `MagentoAPIClient.Company.get_all(last_run_date)`
- Each record is a Magento **Company**

#### Mapping Logic

| ERP Field                  | Source (Magento Company)                          |
|---------------------------|---------------------------------------------------|
| `Id`                      | Custom attribute: `id_customer_edp`               |
| `Name`                    | `legal_name`                                      |
| `SubFamilyId`             | Lookup via `customer_group_id` → `code` → `CustomerSubFamily.Id` |
| `IntracommunityVATNumber`| `vat_id`                                           |
| `SIREN`                   | `siren`                                           |

#### Sync Flow

1. Fetch last DAG run timestamp via `get_last_dag_run_successful_date(dag_id)`
2. Fetch all Magento Companies updated since the last run.
3. For each Company:
   - Transform the company record to ERP-compatible structure via `generate_customer_entry(record)`
   - Call `SMBClient.sync_customer()` with the transformed payload.

#### Important Notes
- Only fields present in Magento `Company` and mapped explicitly in code are synced.
- No ERP Contact or Address data is involved in this step.
- All fields used are directly from the `Company` table or derived via lookups.
