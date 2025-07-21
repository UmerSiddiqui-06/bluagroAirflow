import pandas as pd
import os
from dotenv import load_dotenv

load_dotenv()
class SMB:  
    def create_csv(self,typeofcsv=None):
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

        # Ensure the directory exists
        os.makedirs(smb_path, exist_ok=True)

        # Create or overwrite the empty CSV file
        with open(file_path, 'w', encoding='utf-8') as f:
            pass  # Just touch the file without writing content
    def read_csv(self, typeofcsv=None):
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
        
        # Read the CSV file into a DataFrame
        df = pd.read_csv(file_path, encoding='utf-8')
        return df
    #........ Customer Methods ........
    @staticmethod
    def create_customer(entry): 
        # Write Customer entry to ERP CSV
        pass
    @staticmethod
    def update_customer(entry): 
        # Update Customer entry in ERP CSV
        pass


    #........ Contact Methods ........
    @staticmethod
    def create_contact(entry): 
        # Write Contact entry to ERP CSV
        pass
    @staticmethod
    def update_contact(entry): 
        # Update Contact entry in ERP CSV
        pass

    
    #........ Address Methods ........
    @staticmethod
    def create_address(entry): 
        # Write Address entry to ERP CSV
        pass
    @staticmethod
    def update_address(entry): 
        # Update Address entry in ERP CSV
        pass
    
    #........ CustomerSubFamily Methods ........
    @staticmethod
    def create_customersubfamily(entry): 
        # Write CustomerSubFamily entry to ERP CSV
        pass
    @staticmethod
    def update_customersubfamily(entry): 
        # Update CustomerSubFamily entry in ERP CSV
        pass
    #........ ThirdReference Methods ........
    @staticmethod
    def create_thirdreference(entry): 
        # Write ThirdReference entry to ERP CSV
        pass
    @staticmethod
    def update_thirdreference(entry): 
        # Update ThirdReference entry in ERP CSV
        pass
    
    
    


    
