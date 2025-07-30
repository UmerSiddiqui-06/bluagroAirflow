### ERP to Magento: ThirdReference → ThirdReference (DAG2 Step)

#### Source ERP Entity
- ThirdReference

#### Target Magento Entity
- ThirdReference

#### Source Data
- Fetched via `ERPDatabaseClient.ThirdReference.get_all(last_run_date,1)`
- Each record is an ERP **ThirdReference** object with the following fields:
  - `ThirdId`
  - `ItemId`
  - `Reference`

#### Additional Lookup
- Magento Customer is fetched via `MagentoAPIClient.Customer.get_by_id_contact_edp(record["ThirdId"])`
- Field `Id` is extracted from the fetched Magento Customer

#### Mapping Logic

| Magento Field | Source (ERP ThirdReference)                                             |
|---------------|-------------------------------------------------------------------------|
| `id_client`   | `Id` from Magento Customer (looked up using `ThirdId` from reference) |
| `sku_produit` | `ItemId` from reference                                               |
| `Reference`   | `Reference` from reference                                              |

#### Sync Flow

1. Fetch last DAG run timestamp via `get_last_dag_run_successful_date(dag_id)`
2. Fetch all ERP ThirdReferences updated since the last run.
3. For each ThirdReference:
   - Transform the record to a Magento-compatible payload via `generate_third_reference_payload(record)`. This involves:
     - Looking up the corresponding Magento Customer using `ThirdId` from the ERP record to get its `Id`.
     - Mapping `ItemId` to `sku_produit`.
     - Mapping `Reference` to `Reference`.
   - Check the payload status in Magento via `MagentoAPIClient.check_payload_status("third_reference", payload)`.
   - If status is `-1` (not found), create the ThirdReference in Magento via `MagentoAPIClient.ThirdReference.create(payload)`.
   - If status is `1` (found), update the ThirdReference in Magento via `MagentoAPIClient.ThirdReference.update(payload)`.

