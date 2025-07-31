import pandas as pd
import os
from io import BytesIO
from smb.SMBConnection import SMBConnection
from core.erp_database_client import ERPDatabaseClient
from dotenv import load_dotenv
load_dotenv()

class SMB:     
    CUSTOMERSUBFAMILY_KEYS = [
        'caption'
    ]
    CUSTOMER_KEYS = [
        "Id",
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
        "SettlementModeId",
        "xx_Seuil_frais_de_port_gratuit_web",
        "SIREN",
        "Name",
    ]
    CONTACT_KEYS = [
        "Id",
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
    def _get_smb_config():
        """Get SMB configuration from environment variables"""
        return {
            'server': os.getenv('SMB_SERVER'),
            'share': os.getenv('SMB_SHARE'),
            'username': os.getenv('SMB_USERNAME'),
            'password': os.getenv('SMB_PASSWORD'),
            'client_name': os.getenv('SMB_CLIENT_NAME', 'client'),
            'server_name': os.getenv('SMB_SERVER_NAME', 'smbserver'),
            'path': os.getenv('SMB_PATH', '')
        }

    @staticmethod
    def _get_smb_filepath(typeofcsv=None):
        """Get the appropriate filename based on CSV type"""
        file_mapping = {
            'customer': os.getenv('SMB_CUSTOMER_CSV', 'customer.csv'),
            'contact': os.getenv('SMB_CONTACT_CSV', 'contact.csv'),
            'address': os.getenv('SMB_ADDRESS_CSV', 'address.csv'),
            'thirdreference': os.getenv('SMB_THIRDREFERENCE_CSV', 'thirdreference.csv'),
            'customersubfamily': os.getenv('SMB_CUSTOMER_SUBFAMILY_CSV', 'customer_subfamily.csv')
        }

        if typeofcsv not in file_mapping:
            raise ValueError(f"Invalid type of CSV specified. Valid types are: {', '.join(file_mapping.keys())}")

        return file_mapping[typeofcsv]

    @staticmethod
    def _connect():
        """Establish SMB connection"""
        config = SMB._get_smb_config()
        conn = SMBConnection(
            username=config['username'],
            password=config['password'],
            my_name=config['client_name'],
            remote_name=config['server_name'],
            use_ntlm_v2=True
        )
        connected = conn.connect(config['server'], 445)
        if not connected:
            raise ConnectionError("Could not connect to SMB server")
        return conn

    @staticmethod
    def _get_remote_path(filename):
        """Build remote file path relative to share root"""
        config = SMB._get_smb_config()
        path = config['path'].strip('/\\')
        return f"{path}/{filename}" if path else filename

    @staticmethod
    def create_csv(typeofcsv=None):
        """Create an empty CSV file on SMB share"""
        try:
            conn = SMB._connect()
            filename = SMB._get_smb_filepath(typeofcsv)
            remote_path = SMB._get_remote_path(filename)

            empty_file = BytesIO(b'')  # Empty CSV
            conn.storeFile(SMB._get_smb_config()['share'], remote_path, empty_file)

        except Exception as e:
            raise RuntimeError(f"Failed to create CSV on SMB: {str(e)}")

    @staticmethod
    def read_csv(typeofcsv=None):
        """Read CSV file from SMB share into DataFrame"""
        try:
            conn = SMB._connect()
            filename = SMB._get_smb_filepath(typeofcsv)
            remote_path = SMB._get_remote_path(filename)

            buffer = BytesIO()
            conn.retrieveFile(SMB._get_smb_config()['share'], remote_path, buffer)
            buffer.seek(0)

            return pd.read_csv(buffer)

        except Exception as e:
            raise RuntimeError(f"Failed to read CSV from SMB: {str(e)}")

    @staticmethod
    def store_csv(df, typeofcsv=None):
        """Store DataFrame to CSV file on SMB share"""
        try:
            conn = SMB._connect()
            filename = SMB._get_smb_filepath(typeofcsv)
            remote_path = SMB._get_remote_path(filename)

            buffer = BytesIO()
            df.to_csv(buffer, index=False)
            buffer.seek(0)

            conn.storeFile(SMB._get_smb_config()['share'], remote_path, buffer)

        except Exception as e:
            raise RuntimeError(f"Failed to store CSV to SMB: {str(e)}")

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
            # If not found in CSV, fall back to ERP ERPDatabaseClient
            existing_erp_record = ERPDatabaseClient.CustomerSubFamily.get_by_caption(entry["caption"])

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
        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        if not matched_rows.empty:
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # Try to fetch an existing ERP entry by SIREN
            existing_erp_record = ERPDatabaseClient.Customer.get_by_id(entry["Id"])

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
        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]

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

        # Try to fetch an existing ERP entry by Id from CSV first
        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        if not matched_rows.empty:
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # Try to fetch from ERP by Id
            existing_erp_record = ERPDatabaseClient.Contact.get_by_id(entry["Id"])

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

        # Remove any existing record with the same Id
        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]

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

        # Try to fetch an existing ERP entry by Id from CSV first
        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        if not matched_rows.empty:
            existing_erp_record = matched_rows.iloc[0].to_dict()
        else:
            # Try to fetch from ERP by Id
            existing_erp_record = ERPDatabaseClient.Contact.get_by_id(entry["Id"])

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

        # Remove any existing record with the same Id
        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]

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

            # Try to fetch an existing ERP entry by AssociationCustomerId
            existing_erp_record = ERPDatabaseClient.Address.get_main_by_customer(entry["AssociatedCustomerId"], "delivery")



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

            # Try to fetch an existing ERP entry by AssociationCustomerId
            existing_erp_record = ERPDatabaseClient.Address.get_main_by_customer(entry["AssociatedCustomerId"], "invoicing")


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

            # Try to fetch an existing ERP entry by Reference
            existing_erp_record = ERPDatabaseClient.ThirdReference.get_by_reference_and_third_id(entry["Reference"], entry["ThirdId"])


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


