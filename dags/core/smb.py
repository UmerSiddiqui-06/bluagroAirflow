import pandas as pd
import os
from dotenv import load_dotenv
from core.database_helper import DatabaseHelper
load_dotenv()

class SMB:  
    db = DatabaseHelper(
        server=os.getenv("DB_SERVER"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )    
    CUSTOMERSUBFAMILY_KEYS = [
        'caption'
    ]
    CUSTOMER_KEYS = [
        # ................................
        "MainInvoicingAddress_Address1",
        "MainInvoicingAddress_Address2",
        "MainInvoicingAddress_Address3",
        "MainInvoicingAddress_Address4",
        "MainInvoicingAddress_ZipCode",
        "MainInvoicingAddress_City",
        "MainInvoicingAddress_State",
        "MainInvoicingAddress_CountryIsoCode",
        # ...............................
        "MainDeliveryAddress_Address1",
        "MainDeliveryAddress_Address2",
        "MainDeliveryAddress_Address3",
        "MainDeliveryAddress_Address4",
        "MainDeliveryAddress_ZipCode",
        "MainDeliveryAddress_City",
        "MainDeliveryAddress_State",
        "MainDeliveryAddress_CountryIsoCode",
        #..............................
        "MainDeliveryContact_Civility",
        "MainDeliveryContact_FirstName",
        "MainDeliveryContact_Name",
        "MainDeliveryContact_Phone",
        "MainDeliveryContact_CellPhone",
        "MainDeliveryContact_Fax",
        "MainDeliveryContact_Email",
        #--------------------------------
        "MainInvoicingContact_Civility",
        "MainInvoicingContact_FirstName",
        "MainInvoicingContact_Name",
        "MainInvoicingContact_Phone",
        "MainInvoicingContact_CellPhone",
        "MainInvoicingContact_Email",
        #................................
        "SubFamilyId",
        "IntracommunityVATNumber",
        "SIREN",
        "SettlementModeId",
        "xx_Seuil_frais_de_port_gratuit_web",
        "Name",
    ]
    CONTACT_KEYS = [
        "ContactFields_Civility",
        "ContactFields_Name",
        "ContactFields_FirstName",
        "ContactFields_Fax",
        "ContactFields_Email"
        "ContactFields_Phone",
        "ContactFields_CellPhone",
        "isMainInvoicing",
        "isMainDelivery",
    ]
    ADDRESS_KEYS = [
        "AssociatedCustomerId",
        "AddressFields_Address1",
        "AddressFields_Address2",
        "AddressFields_Address3",
        "AddressFields_Address4",
        "AddressFields_ZipCode",
        "AddressFields_City",
        "AddressFields_State",
        "AddressFields_CountryIsoCode",
        "IsMainDelivery",
        "IsMainInvoicing"
    ]
    THIRD_REFERENCE_KEYS = [
        "ThirdId",
        "ItemId",
        "Reference",
    ]

    # -------- Utility Methods --------
    @staticmethod
    def create_csv(typeofcsv=None):
        smb_path = os.getenv("SMB_PATH", "./")

        if typeofcsv == "customer":
            smb_name = os.getenv("SMB_CUSTOMER_CSV", "customer.csv")
        elif typeofcsv == "contact":
            smb_name = os.getenv("SMB_CONTACT_CSV", "contact.csv")
        elif typeofcsv == "address":  
            smb_name = os.getenv("SMB_ADDRESS_CSV", "address.csv")
        elif typeofcsv == "thirdreference":
            smb_name = os.getenv("SMB_THIRDREFERENCE_CSV", "thirdreference.csv")
        elif typeofcsv == "customersubfamily":
            smb_name = os.getenv("SMB_CUSTOMER_SUBFAMILY_CSV", "customer_subfamily.csv")
        else:
            raise ValueError("Invalid type of CSV specified")

        file_path = os.path.join(smb_path, smb_name)
        os.makedirs(smb_path, exist_ok=True)

        # Touch (create) empty file
        with open(file_path, 'w', encoding='utf-8') as f:
            pass

    @staticmethod
    def read_csv(typeofcsv=None):
        smb_path = os.getenv("SMB_PATH", "./")

        if typeofcsv == "customer":
            smb_name = os.getenv("SMB_CUSTOMER_CSV", "customer.csv")
        elif typeofcsv == "contact":
            smb_name = os.getenv("SMB_CONTACT_CSV", "contact.csv")
        elif typeofcsv == "address":  
            smb_name = os.getenv("SMB_ADDRESS_CSV", "address.csv")
        elif typeofcsv == "thirdreference":
            smb_name = os.getenv("SMB_THIRDREFERENCE_CSV", "thirdreference.csv")
        elif typeofcsv == "customersubfamily":
            smb_name = os.getenv("SMB_CUSTOMER_SUBFAMILY_CSV", "customer_subfamily.csv")
        else:
            raise ValueError("Invalid type of CSV specified")

        file_path = os.path.join(smb_path, smb_name)
        return pd.read_csv(file_path, encoding='utf-8')

    @staticmethod
    def store_csv(df, typeofcsv=None):
        smb_path = os.getenv("SMB_PATH", "./")

        if typeofcsv == "customer":
            smb_name = os.getenv("SMB_CUSTOMER_CSV", "customer.csv")
        elif typeofcsv == "contact":
            smb_name = os.getenv("SMB_CONTACT_CSV", "contact.csv")
        elif typeofcsv == "address":  
            smb_name = os.getenv("SMB_ADDRESS_CSV", "address.csv")
        elif typeofcsv == "thirdreference":
            smb_name = os.getenv("SMB_THIRDREFERENCE_CSV", "thirdreference.csv")
        elif typeofcsv == "customersubfamily":
            smb_name = os.getenv("SMB_CUSTOMER_SUBFAMILY_CSV", "customer_subfamily.csv")
        else:
            raise ValueError("Invalid type of CSV specified")

        file_path = os.path.join(smb_path, smb_name)
        df.to_csv(file_path, index=False, encoding='utf-8')

    # -------- CustomerSubFamily Methods --------
    @staticmethod
    def sync_customersubfamily(entry):
        try:
            # Try to read existing CSV
            csv_df = SMB.read_csv("customersubfamily")
        except FileNotFoundError:
            # Create CSV if not exists
            SMB.create_csv("customersubfamily")
            csv_df = pd.DataFrame()

        # Try to find existing record in CSV
        existing_erp_record = None
        matched_rows = csv_df[csv_df["caption"] == entry["caption"]]

        if not matched_rows.empty:
            # Use the record from CSV if found
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # If not found in CSV, fall back to ERP DB
            db.connect()
            existing_erp_record = db.get_customersubfamily_by_caption(entry["caption"])
            db.close()

        if not existing_erp_record:
            # If entry is new, create a fresh record
            synced_record = {
                key: entry.get(key, None) for key in SMB.CUSTOMERSUBFAMILY_KEYS
            }
        else:
            is_modified = False

            for field in entry:
                if field not in SMB.CUSTOMERSUBFAMILY_KEYS:
                    continue

                if existing_erp_record.get(field) != entry[field]:
                    existing_erp_record[field] = entry[field]
                    is_modified = True

            if not is_modified:
                return  # No changes, skip

            # Build updated record
            synced_record = {
                key: existing_erp_record.get(key, None)
                for key in SMB.CUSTOMERSUBFAMILY_KEYS
            }

        # Remove existing record with same caption
        csv_df = csv_df[csv_df["caption"] != synced_record["caption"]]

        # Append the new/updated record
        csv_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated CSV
        SMB.store_csv(csv_df, "customersubfamily")


    # -------- Customer Methods --------
    @staticmethod
    def sync_customer(entry):
        try:
            # Load the existing CSV file
            csv_df = SMB.read_csv("customer")
        except FileNotFoundError:
            # Create empty CSV if not found
            SMB.create_csv("customer")
            csv_df = pd.DataFrame()

        # Try to fetch an existing ERP entry by SIREN from CSV first
        matched_rows = csv_df[csv_df["SIREN"] == entry["SIREN"]]
        if not matched_rows.empty:
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # Connect to the ERP database
            db.connect()
            # Try to fetch an existing ERP entry by SIREN
            existing_erp_record = db.get_customer_by_siren(entry["SIREN"])
            # Close DB connection
            db.close()

        if not existing_erp_record:
            # If entry is new, prepare a new row with default fields
            synced_record = {
                key: entry.get(key, None) for key in SMB.CUSTOMER_KEYS
            }
        else:
            is_modified = False
            # Only update fields that exist in the entry and are expected
            for field in entry:
                if field not in SMB.CUSTOMER_KEYS:
                    continue
                if existing_erp_record.get(field) != entry[field]:
                    existing_erp_record[field] = entry[field]
                    is_modified = True
            if not is_modified:
                return  # No changes, skip
            # Build final record to write to CSV
            synced_record = {
                key: existing_erp_record.get(key, None)
                for key in SMB.CUSTOMER_KEYS
            }

        # Remove any existing record with the same SIREN
        csv_df = csv_df[csv_df["SIREN"] != synced_record["SIREN"]]

        # Append the new or updated record
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated data back to CSV
        SMB.store_csv(updated_df, "customer")


    # -------- DeliveryContact Methods --------
    @staticmethod
    def sync_delivery_contact(entry):
        try:
            # Load the existing CSV file
            csv_df = SMB.read_csv("contact")
        except FileNotFoundError:
            # Create empty CSV if not found
            SMB.create_csv("contact")
            csv_df = pd.DataFrame()

        # Try to fetch an existing ERP entry by Email and isMainDelivery == True from CSV first
        matched_rows = csv_df[
            (csv_df["ContactFields_Email"] == entry["ContactFields_Email"]) &
            (csv_df["IsMainDelivery"] == True)
        ]
        if not matched_rows.empty:
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # Connect to the ERP database
            db.connect()
            # Try to fetch an existing ERP entry by Email
            existing_erp_record = db.get_main_delivery_contact_by_email(entry["ContactFields_Email"])
            # Close DB connection
            db.close()

        if not existing_erp_record:
            # If entry is new, prepare a new row with default fields
            synced_record = {
                key: entry.get(key, None) for key in SMB.CONTACT_KEYS
            }
        else:
            is_modified = False
            # Only update fields that exist in the entry and are expected
            for field in entry:
                if field not in SMB.CONTACT_KEYS:
                    continue
                if existing_erp_record.get(field) != entry[field]:
                    existing_erp_record[field] = entry[field]
                    is_modified = True
            if not is_modified:
                return  # No changes, skip
            # Build final record to write to CSV
            synced_record = {
                key: existing_erp_record.get(key, None)
                for key in SMB.CONTACT_KEYS
            }

        # Remove any existing record with the same Email and isMainDelivery == True
        csv_df = csv_df[
            ~((csv_df["ContactFields_Email"] == synced_record["ContactFields_Email"]) &
            (csv_df["IsMainDelivery"] == True))
        ]

        # Append the new or updated record
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated data back to CSV
        SMB.store_csv(updated_df, "contact")


    # -------- InvoicingContact Methods --------
    @staticmethod
    def sync_invoicing_contact(entry):
        try:
            # Load the existing CSV file
            csv_df = SMB.read_csv("contact")
        except FileNotFoundError:
            # Create empty CSV if not found
            SMB.create_csv("contact")
            csv_df = pd.DataFrame()

        # Try to fetch an existing ERP entry by Email and isMainInvoicing == True from CSV first
        matched_rows = csv_df[
            (csv_df["ContactFields_Email"] == entry["ContactFields_Email"]) &
            (csv_df["isMainInvoicing"] == True)
        ]
        if not matched_rows.empty:
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # Connect to the ERP database
            db.connect()
            # Try to fetch an existing ERP entry by Email
            existing_erp_record = db.get_main_invoicing_contact_by_email(entry["ContactFields_Email"])
            # Close DB connection
            db.close()

        if not existing_erp_record:
            # If entry is new, prepare a new row with default fields
            synced_record = {
                key: entry.get(key, None) for key in SMB.CONTACT_KEYS
            }
        else:
            is_modified = False
            # Only update fields that exist in the entry and are expected
            for field in entry:
                if field not in SMB.CONTACT_KEYS:
                    continue
                if existing_erp_record.get(field) != entry[field]:
                    existing_erp_record[field] = entry[field]
                    is_modified = True
            if not is_modified:
                return  # No changes, skip
            # Build final record to write to CSV
            synced_record = {
                key: existing_erp_record.get(key, None)
                for key in SMB.CONTACT_KEYS
            }

        # Remove any existing record with the same Email and isMainInvoicing == True
        csv_df = csv_df[
            ~((csv_df["ContactFields_Email"] == synced_record["ContactFields_Email"]) &
            (csv_df["isMainInvoicing"] == True))
        ]

        # Append the new or updated record
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated data back to CSV
        SMB.store_csv(updated_df, "contact")


    # -------- DeliveryAddress Methods --------
    @staticmethod
    def sync_delivery_address(entry):
        try:
            # Load the existing CSV file
            csv_df = SMB.read_csv("address")
        except FileNotFoundError:
            # Create empty CSV if not found
            SMB.create_csv("address")
            csv_df = pd.DataFrame()

        # Try to fetch an existing ERP entry by AssociationCustomerId and IsMainDelivery == True from CSV first
        matched_rows = csv_df[
            (csv_df["AssociationCustomerId"] == entry["AssociationCustomerId"]) &
            (csv_df["IsMainDelivery"] == True)
        ]
        if not matched_rows.empty:
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # Connect to the ERP database
            db.connect()
            # Try to fetch an existing ERP entry by AssociationCustomerId
            existing_erp_record = db.get_delivery_address_by_association_customer_id(entry["AssociationCustomerId"])
            # Close DB connection
            db.close()

        if not existing_erp_record:
            # If entry is new, prepare a new row with default fields
            synced_record = {
                key: entry.get(key, None) for key in SMB.ADDRESS_KEYS
            }
        else:
            is_modified = False
            # Only update fields that exist in the entry and are expected
            for field in entry:
                if field not in SMB.ADDRESS_KEYS:
                    continue
                if existing_erp_record.get(field) != entry[field]:
                    existing_erp_record[field] = entry[field]
                    is_modified = True
            if not is_modified:
                return  # No changes, skip
            # Build final record to write to CSV
            synced_record = {
                key: existing_erp_record.get(key, None)
                for key in SMB.ADDRESS_KEYS
            }

        # Remove any existing record with the same AssociationCustomerId and IsMainDelivery == True
        csv_df = csv_df[
            ~((csv_df["AssociationCustomerId"] == synced_record["AssociationCustomerId"]) &
            (csv_df["IsMainDelivery"] == True))
        ]

        # Append the new or updated record
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated data back to CSV
        SMB.store_csv(updated_df, "address")


    # -------- InvoicingAddress Methods --------
    @staticmethod
    def sync_invoicing_address(entry):
        try:
            # Load the existing CSV file
            csv_df = SMB.read_csv("address")
        except FileNotFoundError:
            # Create empty CSV if not found
            SMB.create_csv("address")
            csv_df = pd.DataFrame()

        # Try to fetch an existing ERP entry by AssociationCustomerId and IsMainInvoicing == True from CSV first
        matched_rows = csv_df[
            (csv_df["AssociationCustomerId"] == entry["AssociationCustomerId"]) &
            (csv_df["IsMainInvoicing"] == True)
        ]
        if not matched_rows.empty:
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # Connect to the ERP database
            db.connect()
            # Try to fetch an existing ERP entry by AssociationCustomerId
            existing_erp_record = db.get_invoicing_address_by_association_customer_id(entry["AssociationCustomerId"])
            # Close DB connection
            db.close()

        if not existing_erp_record:
            # If entry is new, prepare a new row with default fields
            synced_record = {
                key: entry.get(key, None) for key in SMB.ADDRESS_KEYS
            }
        else:
            is_modified = False
            # Only update fields that exist in the entry and are expected
            for field in entry:
                if field not in SMB.ADDRESS_KEYS:
                    continue
                if existing_erp_record.get(field) != entry[field]:
                    existing_erp_record[field] = entry[field]
                    is_modified = True
            if not is_modified:
                return  # No changes, skip
            # Build final record to write to CSV
            synced_record = {
                key: existing_erp_record.get(key, None)
                for key in SMB.ADDRESS_KEYS
            }

        # Remove any existing record with the same AssociationCustomerId and IsMainInvoicing == True
        csv_df = csv_df[
            ~((csv_df["AssociationCustomerId"] == synced_record["AssociationCustomerId"]) &
            (csv_df["IsMainInvoicing"] == True))
        ]

        # Append the new or updated record
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated data back to CSV
        SMB.store_csv(updated_df, "address")
    # -------- ThirdReference Methods --------
    @staticmethod
    def sync_third_reference(entry):
        # Load the existing CSV file
        try:
            csv_df = SMB.read_csv("thirdreference")
        except FileNotFoundError:
            # Create empty CSV if not found
            SMB.create_csv("thirdreference")
            csv_df = pd.DataFrame()

        # Try to fetch an existing record in the CSV by Reference + ThirdId
        csv_match = csv_df[
            (csv_df["Reference"] == entry["Reference"]) &
            (csv_df["ThirdId"] == entry["ThirdId"])
        ]

        if not csv_match.empty:
            # Use the existing CSV record as base
            existing_record = dict(csv_match.iloc[0])
        else:
            # Connect to the ERP database
            db.connect()

            # Try to fetch an existing ERP entry by Reference
            existing_erp_record = db.get_third_reference_by_reference_and_third_id(entry["Reference"], entry["ThirdId"])

            # Close DB connection
            db.close()

            if not existing_erp_record:
                # If entry is new, prepare a new row with default fields
                synced_record = {
                    key: entry.get(key, None) for key in SMB.THIRD_REFERENCE_KEYS
                }
            else:
                is_modified = False

                # Only update fields that exist in the entry and are expected
                for field in entry:
                    if field not in SMB.THIRD_REFERENCE_KEYS:
                        continue

                    if existing_erp_record.get(field) != entry[field]:
                        existing_erp_record[field] = entry[field]
                        is_modified = True

                if not is_modified:
                    return

                # Build final record to write to CSV
                synced_record = {
                    key: existing_erp_record.get(key, None)
                    for key in SMB.THIRD_REFERENCE_KEYS
                }

            # Remove any existing record with the same Reference and ThirdId
            csv_df = csv_df[
                ~((csv_df["Reference"] == synced_record["Reference"]) & 
                (csv_df["ThirdId"] == synced_record["ThirdId"]))
            ]

            # Append the new or updated record
            updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

            # Save updated data back to CSV
            SMB.store_csv(updated_df, "thirdreference")
            return

        # If CSV match found, use it instead of ERP
        is_modified = False

        for field in entry:
            if field not in SMB.THIRD_REFERENCE_KEYS:
                continue

            if existing_record.get(field) != entry[field]:
                existing_record[field] = entry[field]
                is_modified = True

        if not is_modified:
            return

        # Build final record from updated existing record
        synced_record = {
            key: existing_record.get(key, None)
            for key in SMB.THIRD_REFERENCE_KEYS
        }

        # Remove any existing record with the same Reference and ThirdId
        csv_df = csv_df[
            ~((csv_df["Reference"] == synced_record["Reference"]) & 
            (csv_df["ThirdId"] == synced_record["ThirdId"]))
        ]

        # Append the new or updated record
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated data back to CSV
        SMB.store_csv(updated_df, "thirdreference")


