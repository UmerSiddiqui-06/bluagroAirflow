# Task: Customer_Group_to_ERP_Sync

## Objective  
Synchronize **Magento Customer Groups** into the ERP system as **CustomerSubFamily** records via CSV output.

---

## Source  
- **Magento Entity**: `Customer Group`  
- **API Call**: `MagentoAPIClient.CustomerGroup.get_all(since_date)`

---

## Target  
- **ERP Entity**: `CustomerSubFamily`  
- **Output File**: `CustomerSubFamily.csv`

---

## Cross-Platform Identifier

| Magento Field | ERP Field | Matching Strategy |
|---------------|-----------|-------------------|
| `code`        | `Caption` | Direct match      |

---

## Field Mapping

| Magento Field | ERP Field | Notes         |
|----------------|-----------|---------------|
| `code`         | `Caption` | Direct mapping |

---

## Logic Flow

1. Get the timestamp of the last successful DAG run.  
2. Fetch Magento Customer Groups modified since that timestamp.  
3. For each Customer Group:
   - Convert the payload into ERP-compatible format.  
   - Sync to ERP as a CustomerSubFamily record.

---

## Function References

- Transforms Magento Customer Group data to ERP CustomerSubFamily format using the `code` field.  
- Uses `code` as the unique identifier to determine existence in ERP.
