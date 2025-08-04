### Magento to ERP: Custom Reference → ThirdReference (DAG2 Step)

#### Source Magento Entity
- Custom Reference

#### Target ERP Entity
- ThirdReference

#### Source Data
- Fetched via `MagentoAPIClient.CustomReference.get_all(last_run_date)`
- Each record is a **Custom Reference** object with the following fields:
  - `id_client`
  - `sku_produit`
  - `value`

#### Additional Lookup
- Magento Customer is fetched via `MagentoAPIClient.Customer.get_by_id(id_client)`
- Field `id_customer_edp` is extracted from the `custom_attributes` of the customer

#### Mapping Logic

| ERP Field   | Source (Magento)                                                                 |
|-------------|-----------------------------------------------------------------------------------|
| `ThirdId`   | `custom_attributes.id_customer_edp` from Customer (`id_client` in reference)     |
| `ItemId`    | `sku_produit` from reference                                                     |
| `Reference` | `value` from reference                                                           |

#### Sync Flow

1. Fetch last DAG run timestamp via `get_last_dag_run_successful_date(dag_id)`
2. Fetch all Magento Custom References updated since the last run.
3. For each Custom Reference:
   - Use `id_client` to fetch the associated Customer.
   - Extract `id_customer_edp` from the Customer's `custom_attributes`.
   - Build ERP payload via `generate_third_reference_entry(reference)`.
   - Call `SMBClient.sync_third_reference()` with the transformed payload.
