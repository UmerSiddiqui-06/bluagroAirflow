# Task: Company_to_ERP_Sync

## Objective  
Synchronize **Magento Companies** into the ERP system as **Customer** records via CSV output.

---

## Source  
- **Magento Entity**: `Company`  
- **API Call**: `MagentoAPIClient.Company.get_all(since_date)`

---

## Target  
- **ERP Entity**: `Customer`  
- **Output File**: `Customer.csv`

---

## Cross-Platform Identifier

| Magento Field            | ERP Field | Matching Strategy |
|--------------------------|-----------|-------------------|
| `id_customer_ebp`        | `Id`      | Direct match      |

---

## Field Mapping

| Magento Field            | ERP Field                        | Notes                                         |
|--------------------------|----------------------------------|-----------------------------------------------|
| `legal_name`             | `Name`                           | Direct mapping                                |
| `customer_group_id`      | `SubFamilyId`                    | Mapped using the customer group name caption  |
| `vat_id`                 | `IntracommunityVATNumber`        | Direct mapping                                |
| `siren`                  | `SIREN`                          | Direct mapping                                |

---

## Logic Flow

1. Get the timestamp of the last successful DAG run.  
2. Fetch Magento Companies modified since that timestamp.  
3. For each Company:
   - Convert the payload into ERP-compatible format.  
   - Sync to ERP as a Customer record.

---

## Function References

- Transforms Magento Company data to ERP Customer format using relevant mappings.  
- Uses `id_customer_ebp` to identify whether to create or update the Customer in ERP.
