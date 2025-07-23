# Task: Customer_Group_to_ERP_Sync

## Objective
Synchronize all Magento Customer Groups to ERP as CustomerSubFamily records via CSV output.

## Source
**Magento Entity**: Customer Group  
**API Call**: `MagentoAPIClient.get_all_customer_groups()`

## Target
**ERP Entity**: CustomerSubFamily  
**CSV Output File**: `CustomerSubFamily.csv`

## Cross-Platform Identifier
| Magento Field | ERP Field | Matching Strategy |
|---------------|-----------|-------------------|
| `group.code`  | `caption` | Direct match      |

## Field Mapping

| Magento Payload Field | ERP Field  | Notes          |
|------------------------|------------|----------------|
| `group.code`           | `caption`  | Direct mapping |

## Logic Flow

```python
# Step 1: Fetch all Magento Customer Groups
groups = MagentoAPIClient.get_all_customer_groups()

# Step 2: Transform and Sync each group to ERP
for payload in groups:
    customer_subfamily_entry = generate_customersubfamily_entry(payload)
    SMB.sync_customersubfamily(customer_subfamily_entry)
