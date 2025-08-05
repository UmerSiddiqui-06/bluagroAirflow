import pandas as pd
import os
from io import BytesIO
from smb.SMBConnection import SMBConnection
from core.erp_database_client import ERPDatabaseClient
from dotenv import load_dotenv

load_dotenv()

# Independent class definitions
class _CustomerSubFamily:
    """Handles customer subfamily data operations"""
    KEYS = ['caption']
    CSV_FILE = os.getenv('SMB_CUSTOMER_SUBFAMILY_CSV', 'customer_subfamily.csv')

    @classmethod
    def sync(cls, entry):
        """Synchronizes customer subfamily data"""
        try:
            csv_df = SMB._read_csv(cls.CSV_FILE)
        except RuntimeError:
            SMB._create_csv(cls.CSV_FILE)
            csv_df = pd.DataFrame()

        # Find existing record
        existing_record = None
        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        
        if not matched_rows.empty:
            existing_record = matched_rows.iloc[0].to_dict()
        else:
            existing_record = ERPDatabaseClient.CustomerSubFamily.get_by_caption(entry["Id"])

        # Prepare synced record
        if not existing_record:
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS
            )
            
            if not is_modified:
                return
                
            synced_record = {key: existing_record.get(key) for key in cls.KEYS}

        # Update and store
        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)
        SMB._store_csv(updated_df, cls.CSV_FILE)

class _Customer:
    """Handles customer data operations"""
    KEYS = [
        "Id", "MainInvoicingAddress_Address1", "MainInvoicingAddress_Address2",
        "MainInvoicingAddress_Address3", "MainInvoicingAddress_Address4",
        "MainInvoicingAddress_ZipCode", "MainInvoicingAddress_City",
        "MainInvoicingAddress_State", "MainInvoicingAddress_CountryIsoCode",
        "MainInvoicingContact_Civility", "MainInvoicingContact_FirstName",
        "MainInvoicingContact_Name", "MainInvoicingContact_Phone",
        "MainInvoicingContact_CellPhone", "MainInvoicingContact_Email",
        "SubFamilyId", "IntracommunityVATNumber", "SettlementModeId",
        "xx_Seuil_frais_de_port_gratuit_web", "SIREN", "Name"
    ]
    CSV_FILE = os.getenv('SMB_CUSTOMER_CSV', 'customer.csv')

    @classmethod
    def sync(cls, entry):
        """Synchronizes customer data"""
        try:
            csv_df = SMB._read_csv(cls.CSV_FILE)
        except RuntimeError:
            SMB._create_csv(cls.CSV_FILE)
            csv_df = pd.DataFrame()

        # Find existing record
        existing_record = None
        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        
        if not matched_rows.empty:
            existing_record = matched_rows.iloc[0].to_dict()
        else:
            existing_record = ERPDatabaseClient.Customer.get_by_id(entry["Id"])

        # Prepare synced record
        if not existing_record:
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS
            )
            
            if not is_modified:
                return
                
            synced_record = {key: existing_record.get(key) for key in cls.KEYS}

        # Update and store
        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)
        SMB._store_csv(updated_df, cls.CSV_FILE)

class _Contact:
    """Handles contact data operations"""
    KEYS = [
        "Id", "ContactFields_Civility", "ContactFields_Name",
        "ContactFields_FirstName", "ContactFields_Fax", "ContactFields_Email",
        "ContactFields_Phone", "ContactFields_CellPhone", "isMainDelivery",
        "AddressFields_Address1", "AddressFields_Address2", "AddressFields_Address3",
        "AddressFields_Address4", "AddressFields_ZipCode", "AddressFields_City",
        "AddressFields_State", "AddressFields_CountryIsoCode"
    ]
    CSV_FILE = os.getenv('SMB_CONTACT_CSV', 'contact.csv')

    @classmethod
    def sync(cls, entry):
        """Synchronizes contact data"""
        try:
            csv_df = SMB._read_csv(cls.CSV_FILE)
        except RuntimeError:
            SMB._create_csv(cls.CSV_FILE)
            csv_df = pd.DataFrame()

        # Find existing record
        existing_record = None
        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        
        if not matched_rows.empty:
            existing_record = matched_rows.iloc[0].to_dict()
        else:
            existing_record = ERPDatabaseClient.Contact.get_by_id(entry["Id"])

        # Prepare synced record
        if not existing_record:
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS
            )
            
            if not is_modified:
                return
                
            synced_record = {key: existing_record.get(key) for key in cls.KEYS}

        # Update and store
        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)
        SMB._store_csv(updated_df, cls.CSV_FILE)

class _ThirdReference:
    """Handles third party reference data operations"""
    KEYS = ["ThirdId", "ItemId", "Reference"]
    CSV_FILE = os.getenv('SMB_THIRDREFERENCE_CSV', 'thirdreference.csv')

    @classmethod
    def sync(cls, entry):
        """Synchronizes third party reference data"""
        try:
            csv_df = SMB._read_csv(cls.CSV_FILE)
        except RuntimeError:
            SMB._create_csv(cls.CSV_FILE)
            csv_df = pd.DataFrame()

        # Find existing record
        existing_record = None
        csv_match = csv_df[
            (csv_df["Reference"] == entry["Reference"]) & 
            (csv_df["ThirdId"] == entry["ThirdId"])
        ]
        
        if not csv_match.empty:
            existing_record = csv_match.iloc[0].to_dict()
        else:
            existing_record = ERPDatabaseClient.ThirdReference.get_by_reference_and_third_id(
                entry["Reference"], entry["ThirdId"]
            )

        # Prepare synced record
        if not existing_record:
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS
            )
            
            if not is_modified:
                return
                
            synced_record = {key: existing_record.get(key) for key in cls.KEYS}

        # Update and store
        csv_df = csv_df[
            ~((csv_df["Reference"] == synced_record["Reference"]) & 
            (csv_df["ThirdId"] == synced_record["ThirdId"]))
        ]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)
        SMB._store_csv(updated_df, cls.CSV_FILE)

class _Invoice:
    """Handles invoice PDF documents"""
    
    @classmethod
    def _get_config(cls):
        """Returns invoice-specific SMB configuration"""
        return {
            "share": os.getenv("SMB_INVOICE_SHARE"),
            "server": os.getenv("SMB_SERVER"),
            "username": os.getenv("SMB_USERNAME"),
            "password": os.getenv("SMB_PASSWORD"),
            "client_name": os.getenv("SMB_CLIENT_NAME", "client"),
            "server_name": os.getenv("SMB_SERVER_NAME", "smbserver"),
            "port": int(os.getenv("SMB_PORT", 445)),
        }

    @classmethod
    def get_all(cls):
        """Returns list of all invoice PDF filenames"""
        conn = None
        try:
            conn = SMB._connect()
            files = conn.listPath(cls._get_config()["share"], "/")
            return [f.filename for f in files if not f.isDirectory and f.filename.lower().endswith(".pdf")]
        finally:
            if conn:
                conn.close()

    @classmethod
    def get_by_name(cls, name):
        """Returns content of specific invoice PDF"""
        conn = None
        try:
            conn = SMB._connect()
            buffer = BytesIO()
            conn.retrieveFile(cls._get_config()["share"], name, buffer)
            buffer.seek(0)
            return buffer.read()
        finally:
            if conn:
                conn.close()

    @classmethod
    def extract_name_components(cls, name):
        """Extracts order and document numbers from filename"""
        try:
            filename = os.path.basename(name).split('.')[0]
            order_id, doc_number = filename.split('-', 1)
            return {
                "SaleDocumentNumberForOrder": order_id,
                "SaleDocumentNumberForInvoice": doc_number,
                "fileformat": "pdf"
            }
        except ValueError:
            raise ValueError(f"Invalid invoice filename format: {name}")

class _Quote:
    """Handles quote PDF documents"""
    
    @classmethod
    def _get_config(cls):
        """Returns quote-specific SMB configuration"""
        return {
            "share": os.getenv("SMB_QUOTE_SHARE"),
            "server": os.getenv("SMB_SERVER"),
            "username": os.getenv("SMB_USERNAME"),
            "password": os.getenv("SMB_PASSWORD"),
            "client_name": os.getenv("SMB_CLIENT_NAME", "client"),
            "server_name": os.getenv("SMB_SERVER_NAME", "smbserver"),
            "port": int(os.getenv("SMB_PORT", 445)),
        }

    @classmethod
    def get_all(cls):
        """Returns list of all quote PDF filenames"""
        conn = None
        try:
            conn = SMB._connect()
            files = conn.listPath(cls._get_config()["share"], "/")
            return [f.filename for f in files if not f.isDirectory and f.filename.lower().endswith(".pdf")]
        finally:
            if conn:
                conn.close()

    @classmethod
    def get_by_name(cls, name):
        """Returns content of specific quote PDF"""
        conn = None
        try:
            conn = SMB._connect()
            buffer = BytesIO()
            conn.retrieveFile(cls._get_config()["share"], name, buffer)
            buffer.seek(0)
            return buffer.read()
        finally:
            if conn:
                conn.close()

    @classmethod
    def extract_name_components(cls, name):
        """Extracts customer and document numbers from filename"""
        try:
            filename = os.path.basename(name).split('.')[0]
            customer_id, doc_number = filename.split('-', 1)
            return {
                "CustomerId": customer_id,
                "SaleDocumentNumberForQuote": doc_number,
                "fileformat": "pdf"
            }
        except ValueError:
            raise ValueError(f"Invalid quote filename format: {name}")

class _Delivery:
    """Handles delivery PDF documents"""
    
    @classmethod
    def _get_config(cls):
        """Returns delivery-specific SMB configuration"""
        return {
            "share": os.getenv("SMB_DELIVERY_SHARE"),
            "server": os.getenv("SMB_SERVER"),
            "username": os.getenv("SMB_USERNAME"),
            "password": os.getenv("SMB_PASSWORD"),
            "client_name": os.getenv("SMB_CLIENT_NAME", "client"),
            "server_name": os.getenv("SMB_SERVER_NAME", "smbserver"),
            "port": int(os.getenv("SMB_PORT", 445)),
        }

    @classmethod
    def get_all(cls):
        """Returns list of all delivery PDF filenames"""
        conn = None
        try:
            conn = SMB._connect()
            files = conn.listPath(cls._get_config()["share"], "/")
            return [f.filename for f in files if not f.isDirectory and f.filename.lower().endswith(".pdf")]
        finally:
            if conn:
                conn.close()

    @classmethod
    def get_by_name(cls, name):
        """Returns content of specific delivery PDF"""
        conn = None
        try:
            conn = SMB._connect()
            buffer = BytesIO()
            conn.retrieveFile(cls._get_config()["share"], name, buffer)
            buffer.seek(0)
            return buffer.read()
        finally:
            if conn:
                conn.close()

    @classmethod
    def extract_name_components(cls, name):
        """Extracts order and document numbers from filename"""
        try:
            filename = os.path.basename(name).split('.')[0]
            order_id, doc_number = filename.split('-', 1)
            return {
                "SaleDocumentNumberForOrder": order_id,
                "SaleDocumentNumberForDelivery": doc_number,
                "fileformat": "pdf"
            }
        except ValueError:
            raise ValueError(f"Invalid delivery filename format: {name}")

class SMB:
    """
    Main SMB client class that contains all subclasses for different data types and documents.
    """
    # Assign the independent classes as class variables
    CustomerSubFamily = _CustomerSubFamily
    Customer = _Customer
    Contact = _Contact
    ThirdReference = _ThirdReference
    Invoice = _Invoice
    Quote = _Quote
    Delivery = _Delivery
    
    @classmethod
    def _get_smb_config(cls):
        """Returns SMB configuration from environment variables"""
        return {
            'server': os.getenv('SMB_SERVER'),
            'share': os.getenv('SMB_SHARE'),
            'username': os.getenv('SMB_USERNAME'),
            'password': os.getenv('SMB_PASSWORD'),
            'client_name': os.getenv('SMB_CLIENT_NAME', 'client'),
            'server_name': os.getenv('SMB_SERVER_NAME', 'smbserver'),
            'port': int(os.getenv('SMB_PORT', 445))
        }

    @classmethod
    def _connect(cls):
        """Establishes and returns SMB connection"""
        config = cls._get_smb_config()
        conn = SMBConnection(
            username=config['username'],
            password=config['password'],
            my_name=config['client_name'],
            remote_name=config['server_name'],
            use_ntlm_v2=True
        )
        
        if not conn.connect(config['server'], config['port']):
            raise ConnectionError("Failed to connect to SMB server")
        
        return conn

    # Core SMB Operations
    @classmethod
    def _create_csv(cls, filename):
        """Creates empty CSV file on SMB share"""
        conn = None
        try:
            conn = cls._connect()
            conn.storeFile(cls._get_smb_config()['share'], filename, BytesIO(b''))
        except Exception as e:
            raise RuntimeError(f"Failed to create CSV: {str(e)}")
        finally:
            if conn:
                conn.close()

    @classmethod
    def _read_csv(cls, filename):
        """Reads CSV from SMB into DataFrame"""
        conn = None
        try:
            conn = cls._connect()
            buffer = BytesIO()
            conn.retrieveFile(cls._get_smb_config()['share'], filename, buffer)
            buffer.seek(0)
            return pd.read_csv(buffer)
        except Exception as e:
            raise RuntimeError(f"Failed to read CSV: {str(e)}")
        finally:
            if conn:
                conn.close()

    @classmethod
    def _store_csv(cls, df, filename):
        """Stores DataFrame to CSV on SMB"""
        conn = None
        try:
            conn = cls._connect()
            buffer = BytesIO()
            df.to_csv(buffer, index=False)
            buffer.seek(0)
            conn.storeFile(cls._get_smb_config()['share'], filename, buffer)
        except Exception as e:
            raise RuntimeError(f"Failed to store CSV: {str(e)}")
        finally:
            if conn:
                conn.close()