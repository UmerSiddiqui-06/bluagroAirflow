### ERP to Magento: Customer → Company (DAG1 Step)

#### Source ERP Entity
- Customer

#### Target Magento Entity
- Company

---

### Source Data
- Fetched via:  
  `ERPDatabaseClient.Customer.get_all(last_run_date)`
- Each `record` is an ERP **Customer** object with fields:
  - `Id`
  - `Name`
  - `SubFamilyId`
  - `IntracommunityVATNumber`
  - `SIREN`
  - `MainInvoicingContact_Email`
  - `MainInvoicingContact_Phone`
  - `MainInvoicingContact_CellPhone`
  - `MainInvoicingAddress_Address1`
  - `MainInvoicingAddress_Address2`
  - `MainInvoicingAddress_Address3`
  - `MainInvoicingAddress_Address4`
  - `MainInvoicingAddress_ZipCode`
  - `MainInvoicingAddress_City`
  - `MainInvoicingAddress_CountryIsoCode`
  - `IsCustomerAccount`

---

### Additional Lookups

- **Magento Customer ID (`super_user_id`)**:
  - Fetch the main delivery contact:
    ```python
    ERPDatabaseClient.Contact.get_main_by_customer(record["Id"], "delivery")
    ```
  - Extract contact `Id`, then lookup corresponding Magento Customer:
    ```python
    MagentoAPIClient.Customer.get_by_id_contact_edp(<ContactId>)
    ```
  - Use the returned `Id` as `super_user_id`.

- **Magento Customer Group ID**:
  - Get caption from ERP using:
    ```python
    ERPDatabaseClient.CustomerSubFamily.get_caption_by_id(record["SubFamilyId"])
    ```
  - Lookup the Magento Group ID:
    ```python
    MagentoAPIClient.CustomerGroup.get_by_name(caption)
    ```

---

### Mapping Logic

Payload is generated using:  
`generate_company_payload(record)`

| Magento Field                     | Source ERP Field / Lookup                                                |
|----------------------------------|---------------------------------------------------------------------------|
| `id_customer_edp`                | `Id`                                                                      |
| `company_name`                   | `Name`                                                                    |
| `legal_name`                     | `Name`                                                                    |
| `super_user_id`                  | Magento Customer ID from associated delivery Contact                      |
| `company_email`                  | `MainInvoicingContact_Email`                                              |
| `telephone`                      | `MainInvoicingContact_Phone` or `MainInvoicingContact_CellPhone`         |
| `vat_id`                         | `IntracommunityVATNumber`                                                |
| `customer_group_id`              | Magento Group ID (via CustomerSubFamily.Caption)                         |
| `street[0-3]`                    | `MainInvoicingAddress_Address1` to `Address4`                             |
| `postcode`                       | `MainInvoicingAddress_ZipCode`                                           |
| `city`                           | `MainInvoicingAddress_City`                                              |
| `country_id`                     | `MainInvoicingAddress_CountryIsoCode`                                    |
| `extension_attributes._174...`   | `SIREN`                                                                   |

---

### Sync Logic

```python
def send_company_payload(payload):
    status = MagentoAPIClient.check_payload_status('company', payload)

    if status == -1:
        logger.info("Creating company...")
        MagentoAPIClient.Company.create(payload)
        logger.info("Company created successfully")

    elif status == 1:
        logger.info("Updating company...")
        MagentoAPIClient.Company.update(payload)
        logger.info("Company updated successfully")

