import pandas as pd
import os
from dotenv import load_dotenv

load_dotenv()

class SMB:  
    CUSTOMERSUBFAMILY_KEYS = ['caption']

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

    # -------- Entry Validation --------
    @staticmethod
    def validate_entry_keys(entry, allowed_keys):
        """
        Ensure entry has exactly the allowed keys.
        Raises ValueError if keys are missing or extra.
        """
        entry_keys = set(entry.keys())
        allowed_keys_set = set(allowed_keys)

        if entry_keys != allowed_keys_set:
            raise ValueError(f"Invalid entry keys. Expected: {allowed_keys}, but got: {list(entry.keys())}")

    # -------- CustomerSubFamily Methods --------
    @staticmethod
    def create_customersubfamily(entry):
        SMB.validate_entry_keys(entry, SMB.CUSTOMERSUBFAMILY_KEYS)

        try:
            df = SMB.read_csv("customersubfamily")
            new_df = pd.DataFrame([entry])
            df = pd.concat([df, new_df], ignore_index=True)
        except FileNotFoundError:
            SMB.create_csv("customersubfamily")
            df = pd.DataFrame([entry])

        SMB.store_csv(df, "customersubfamily")

    @staticmethod
    def update_customersubfamily(entry):
        SMB.validate_entry_keys(entry, SMB.CUSTOMERSUBFAMILY_KEYS)

        df = SMB.read_csv("customersubfamily")

        # Match by caption, case-insensitive, and strip
        match = df['caption'].str.strip().str.lower() == entry['caption'].strip().lower()

        if match.any():
            df.loc[match, 'caption'] = entry['caption']
        else:
            raise ValueError(f"CustomerSubFamily with caption '{entry['caption']}' not found for update.")

        SMB.store_csv(df, "customersubfamily")

    # -------- Customer Methods --------
    @staticmethod
    def create_customer(entry): 
        pass

    @staticmethod
    def update_customer(entry): 
        pass

    # -------- Contact Methods --------
    @staticmethod
    def create_contact(entry): 
        pass

    @staticmethod
    def update_contact(entry): 
        pass

    # -------- Address Methods --------
    @staticmethod
    def create_address(entry): 
        pass

    @staticmethod
    def update_address(entry): 
        pass

    # -------- ThirdReference Methods --------
    @staticmethod
    def create_thirdreference(entry): 
        pass

    @staticmethod
    def update_thirdreference(entry): 
        pass
