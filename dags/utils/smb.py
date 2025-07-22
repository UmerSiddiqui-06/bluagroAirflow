import pandas as pd
import os
from dotenv import load_dotenv
from utils.database_helper import DatabaseHelper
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
    # -------- CustomerSubFamily Methods --------@staticmethod
    def sync_customersubfamily(entry):
        # Connect to the ERP database
        db.connect()

        # Try to fetch an existing ERP entry by caption
        existing_erp_record = db.get_customersubfamily_by_caption(entry["caption"])

        # Close DB connection
        db.close()

        if not existing_erp_record:
            # If entry is new, prepare a new row with default fields
            synced_record = {
                key: entry.get(key, None) for key in SMB.CUSTOMERSUBFAMILY_KEYS
            }
        else:
            is_modified = False

            # Only update fields that exist in the entry and are expected
            for field in entry:
                if field not in SMB.CUSTOMERSUBFAMILY_KEYS:
                    continue

                if existing_erp_record.get(field) != entry[field]:
                    existing_erp_record[field] = entry[field]
                    is_modified = True

            if not is_modified:
                return  # No changes, skip

            # Build final record to write to CSV
            synced_record = {
                key: existing_erp_record.get(key, None)
                for key in SMB.CUSTOMERSUBFAMILY_KEYS
            }

        try:
            # Load the existing CSV file
            csv_df = SMB.read_csv("customersubfamily")
        except FileNotFoundError:
            # Create empty CSV if not found
            SMB.create_csv("customersubfamily")
            csv_df = pd.DataFrame()

        # Append the new or updated record
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated data back to CSV
        SMB.store_csv(updated_df, "customersubfamily")


    # -------- Customer Methods --------
    @staticmethod
    def sync_customer(entry):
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
                return
            
            # Build final record to write to CSV
            synced_record = {
                key: existing_erp_record.get(key, None)
                for key in SMB.CUSTOMER_KEYS
            }

        try:
            # Load the existing CSV file
            csv_df = SMB.read_csv("customer")
        except FileNotFoundError:
            # Create empty CSV if not found
            SMB.create_csv("customer")
            csv_df = pd.DataFrame()

        # Append the new or updated record
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        # Save updated data back to CSV
        SMB.store_csv(updated_df, "customer")
    @staticmethod
    def create_customer(entry): 
        full_entry = {key: entry.get(key, None) for key in SMB.CUSTOMER_KEYS}

        try:
            df = SMB.read_csv("customer")
            new_df = pd.DataFrame([full_entry])
            df = pd.concat([df, new_df], ignore_index=True)
        except FileNotFoundError:
            SMB.create_csv("customer")
            df = pd.DataFrame([full_entry])

        SMB.store_csv(df, "customer")

    @staticmethod
    def update_customer(entry): 
        df = SMB.read_csv("customer")

        # Match by SIREN, case-insensitive, and strip
        match = df['SIREN'].str.strip().str.lower() == entry['SIREN'].strip().lower()

        if match.any():
            matches = df[match]
            if len(matches) > 1:
                raise ValueError(f"More than one Customer with SIREN '{entry['SIREN']}' found for update. Please make sure the SIREN is unique.")
            # Update the matched entry
            for key in SMB.customer_fields:
                if key in entry:
                    df.loc[match, key] = entry[key]
        else:
            raise ValueError(f"Customer with SIREN '{entry['SIREN']}' not found for update.")

        SMB.store_csv(df, "customer")

    # -------- DeliveryContact Methods --------
    @staticmethod
    def create_delivery_contact(entry): 
        full_entry = {key: entry.get(key, None) for key in SMB.CONTACT_KEYS}

        try:
            df = SMB.read_csv("contact")
            new_df = pd.DataFrame([full_entry])
            df = pd.concat([df, new_df], ignore_index=True)
        except FileNotFoundError:
            SMB.create_csv("contact")
            df = pd.DataFrame([full_entry])

        SMB.store_csv(df, "contact")


    # -------- InvoicingContact Methods --------
    @staticmethod
    def create_invoicing_contact(entry): 
        full_entry = {key: entry.get(key, None) for key in SMB.CONTACT_KEYS}

        try:
            df = SMB.read_csv("contact")
            new_df = pd.DataFrame([full_entry])
            df = pd.concat([df, new_df], ignore_index=True)
        except FileNotFoundError:
            SMB.create_csv("contact")
            df = pd.DataFrame([full_entry])

        SMB.store_csv(df, "contact")

    # -------- DeliveryAddress Methods --------
    @staticmethod
    def create_deliver_address(entry):
        full_entry = {key: entry.get(key, None) for key in SMB.ADDRESS_KEYS}

        try:
            df = SMB.read_csv("address")
            new_df = pd.DataFrame([full_entry])
            df = pd.concat([df, new_df], ignore_index=True)
        except FileNotFoundError:
            SMB.create_csv("address")
            df = pd.DataFrame([full_entry])

        SMB.store_csv(df, "address")



    # -------- InvoicingAddress Methods --------
    @staticmethod
    def create_invoicing_address(entry):
        full_entry = {key: entry.get(key, None) for key in SMB.ADDRESS_KEYS}

        try:
            df = SMB.read_csv("address")
            new_df = pd.DataFrame([full_entry])
            df = pd.concat([df, new_df], ignore_index=True)
        except FileNotFoundError:
            SMB.create_csv("address")
            df = pd.DataFrame([full_entry])

        SMB.store_csv(df, "address")
    # -------- ThirdReference Methods --------
    @staticmethod
    def create_thirdreference(entry): 
        pass
