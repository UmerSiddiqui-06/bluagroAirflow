import pandas as pd
import os
from dotenv import load_dotenv

load_dotenv()

class SMB:  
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
/
    # -------- CustomerSubFamily Methods --------
    @staticmethod
    def create_customersubfamily(entry):
        full_entry = {key: entry.get(key, None) for key in SMB.CUSTOMERSUBFAMILY_KEYS}

        try:
            df = SMB.read_csv("customersubfamily")
            new_df = pd.DataFrame([full_entry])
            df = pd.concat([df, new_df], ignore_index=True)
        except FileNotFoundError:
            SMB.create_csv("customersubfamily")
            df = pd.DataFrame([full_entry])

        SMB.store_csv(df, "customersubfamily")

    @staticmethod
    def update_customersubfamily(entry):

        df = SMB.read_csv("customersubfamily")

        # Match by caption, case-insensitive, and strip
        match = df['caption'].str.strip().str.lower() == entry['caption'].strip().lower()

        if match.any():
            matches = df[match]
            if len(matches) > 1:
                raise ValueError(f"More than one CustomerSubFamily with caption '{entry['caption']}' found for update. Please make sure the caption is unique.")
            # Update the matched entry
            df.loc[match, 'caption'] = entry['caption']
        else:
            raise ValueError(f"CustomerSubFamily with caption '{entry['caption']}' not found for update.")

        SMB.store_csv(df, "customersubfamily")

    # -------- Customer Methods --------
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

    @staticmethod
    def update_delivery_contact(entry): 
        df = SMB.read_csv("contact")

        # Match by Email, case-insensitive, and strip and isMainDelivery == true
        match = (df['ContactFields_Email'].str.strip().str.lower() == entry['ContactFields_Email'].strip().lower()) & (df['isMainDelivery'] == True)

        if match.any():
            matches = df[match]
            if len(matches) > 1:
                raise ValueError(f"More than one Delivery Contact with Email '{entry['ContactFields_Email']}' found for update. Please make sure the email is unique.")
            for key in SMB.CONTACT_KEYS:
                if key in entry:
                    df.loc[match, key] = entry[key]
        else:
            raise ValueError(f"Delivery Contact with Email '{entry['ContactFields_Email']}' not found for update.")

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

    @staticmethod
    def update_invoicing_contact(entry):
        df = SMB.read_csv("contact")
        
        # Match by Email, case-insensitive, and strip and isMainInvoicing == true
        match = (df['ContactFields_Email'].str.strip().str.lower() == entry['ContactFields_Email'].strip().lower()) & (df['isMainInvoicing'] == True)

        if match.any():
            matches = df[match]
            if len(matches) > 1:
                raise ValueError(f"More than one Invoicing Contact with Email '{entry['ContactFields_Email']}' found for update. Please make sure the email is unique.")
            for key in SMB.CONTACT_KEYS:
                if key in entry:
                    df.loc[match, key] = entry[key]
        else:
            raise ValueError(f"Invoicing Contact with Email '{entry['ContactFields_Email']}' not found for update.")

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

    @staticmethod
    def update_delivery_address(entry):
        df = SMB.read_csv("address")
        # Match by AssociationCustomerId, case-insensitive, and strip and IsMainDelivery == true
        match = (df['AssociationCustomerId'].str.strip().str.lower() == entry['AssociationCustomerId'].strip().lower()) & (df['IsMainDelivery'] == True)

        if match.any():
            matches = df[match]
            if len(matches) > 1:
                raise ValueError(f"More than one Delivery Address with AssociationCustomerId '{entry['AssociationCustomerId']}' found for update. Please make sure the AssociationCustomerId is unique.")
            # Update the matched entry
            for key in SMB.ADDRESS_KEYS:
                if key in entry:
                    df.loc[match, key] = entry[key]
        else:
            raise ValueError(f"Delivery Address with AssociationCustomerId '{entry['AssociationCustomerId']}' not found for update.")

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
    @staticmethod
    def update_invoicing_address(entry):
        df = SMB.read_csv("address")
        # Match by AssociationCustomerId, case-insensitive, and strip and IsMainInvoicing == true
        match = (df['AssociationCustomerId'].str.strip().str.lower() == entry['AssociationCustomerId'].strip().lower()) & (df['IsMainInvoicing'] == True)

        if match.any():
            matches = df[match]
            if len(matches) > 1:
                raise ValueError(f"More than one Invoicing Address with AssociationCustomerId '{entry['AssociationCustomerId']}' found for update. Please make sure the AssociationCustomerId is unique.")
            # Update the matched entry
            for key in SMB.ADDRESS_KEYS:
                if key in entry:
                    df.loc[match, key] = entry[key]
        else:
            raise ValueError(f"Invoicing Address with AssociationCustomerId '{entry['AssociationCustomerId']}' not found for update.")

        SMB.store_csv(df, "address")
    # -------- ThirdReference Methods --------
    @staticmethod
    def create_thirdreference(entry): 
        pass

    @staticmethod
    def update_thirdreference(entry): 
        pass
