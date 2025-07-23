# Task: Company_to_ERP_Sync

## Objective
Synchronize all Magento Companies into ERP as Customer records via CSV output.

## Source
**Magento Entity**: Company  
**API Call**: `MagentoAPIClient.get_all_companies()`

## Target
**ERP Entity**: Customer  
**CSV Output File**: `Customer.csv`

## Cross-Platform Identifier
| Magento Field                                               | ERP Field                 | Matching Strategy |
|-------------------------------------------------------------|---------------------------|-------------------|
| `extension_attributes.amcompany_custom_attributes._1747233074347_347` | `SIREN`                   | Direct match      |

## Field Mapping

| Magento Payload Field                                             | ERP Field                          | Notes                                                                 |
|-------------------------------------------------------------------|------------------------------------|-----------------------------------------------------------------------|
| `super_user_id`                                                   | `MainDeliveryContact_Email`        | Use `ApiClientHelper.get_customer_email(id)`                          |
| `company_name`                                                    | `Name`                             | Direct mapping                                                        |
| `legal_name`                                                      | `Name`                             | Direct mapping (fallback)                                             |
| `street[0]`                                                       | `MainInvoicingAddress_Address1`    | Direct mapping                                                        |
| `street[1]`                                                       | `MainInvoicingAddress_Address2`    | Direct mapping                                                        |
| `street[2]`                                                       | `MainInvoicingAddress_Address3`    | Direct mapping                                                        |
| `street[3]`                                                       | `MainInvoicingAddress_Address4`    | Direct mapping                                                        |
| `postcode`                                                        | `MainInvoicingAddress_ZipCode`     | Direct mapping                                                        |
| `city`                                                            | `MainInvoicingAddress_City`        | Direct mapping                                                        |
| `country_id`                                                      | `MainInvoicingAddress_CountryIsoCode` | Direct mapping                                                  |
| `telephone`                                                       | `MainInvoicingContact_Phone`       | Direct mapping                                                        |
| `telephone`                                                       | `MainInvoicingContact_CellPhone`   | Direct mapping (fallback)                                             |
| `company_email`                                                   | `MainInvoicingContact_Email`       | Direct mapping                                                        |
| `customer_group_id`                                               | `SubFamilyId`                      | Use: `SMB.get_CustomerSubFamily_id_by_caption(ApiClientHelper.get_CustomerGroup_name(customer_group_id))` |
| `vat_id`                                                          | `IntracommunityVATNumber`          | Direct mapping                                                        |
| `extension_attributes.amcompany_custom_attributes._1747233074347_347` | `SIREN`                      | Direct mapping                                                        |

## Logic Flow

```python
# Step 1: Fetch all Magento Companies
companies = MagentoAPIClient.get_all_companies()

# Step 2: Transform and sync each company to ERP
for payload in companies:
    company_entry = generate_customer_entry(payload)
    SMB.sync_customer(company_entry)
