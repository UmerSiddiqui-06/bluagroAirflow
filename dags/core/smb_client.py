import pandas as pd
import os
from io import BytesIO
from smb.SMBConnection import SMBConnection
from core.erp_database_client import ERPDatabaseClient
from dotenv import load_dotenv
from utils.logger import logger
from datetime import datetime
from functools import wraps

load_dotenv()

def smb_connection_handler(method):
    """Decorator to handle SMB connection lifecycle"""
    @wraps(method)
    def wrapper(cls, *args, **kwargs):
        conn = None
        try:
            conn = cls._get_connection()
            return method(cls, conn, *args, **kwargs)
        except Exception as e:
            logger.error(f"Operation failed in {method.__name__}: {e}")
            cls._close_connection()
            raise
    return wrapper

class _CustomerSubFamily:
    """Handles customer subfamily data operations"""
    KEYS = ['Id', 'Caption']
    CSV_FILE = os.getenv('SMB_CUSTOMER_SUBFAMILY_CSV', 'customer_subfamily.csv')
    _file_initialized = False

    @classmethod
    @smb_connection_handler
    def sync(cls, conn, entry):
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file: {cls.CSV_FILE}")
            SMBClient._create_csv(conn, cls.CSV_FILE, cls.KEYS)
            cls._file_initialized = True

        try:
            csv_df = SMBClient._read_csv(conn, cls.CSV_FILE)
        except RuntimeError:
            csv_df = pd.DataFrame(columns=cls.KEYS)

        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        existing_record = matched_rows.iloc[0].to_dict().copy() if not matched_rows.empty else None

        if not existing_record:
            existing_record = ERPDatabaseClient.CustomerSubFamily.get_by_id(entry["Id"])
            if existing_record:
                existing_record = existing_record.copy()

        if not existing_record:
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS and entry[field] is not None
            )
            if not is_modified:
                return

            synced_record = {
                key: entry.get(key) if entry.get(key) is not None else existing_record.get(key)
                for key in cls.KEYS
            }

        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)
        SMBClient._store_csv(conn, updated_df, cls.CSV_FILE)

class _Contact:
    """Handles contact data operations"""
    KEYS = [
        "Id", "ContactFields_Civility", "ContactFields_Name",
        "ContactFields_FirstName", "ContactFields_Fax", "ContactFields_Email",
        "ContactFields_Phone", "ContactFields_CellPhone", "IsMainDelivery",
        "AddressFields_Address1", "AddressFields_Address2", "AddressFields_Address3",
        "AddressFields_Address4", "AddressFields_ZipCode", "AddressFields_City",
        "AddressFields_State", "AddressFields_CountryIsoCode","xx_customer_magento"
    ]
    CSV_FILE = os.getenv('SMB_CONTACT_CSV', 'contact.csv')
    _file_initialized = False

    @classmethod
    @smb_connection_handler
    def sync(cls, conn, entry):
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file: {cls.CSV_FILE}")
            SMBClient._create_csv(conn, cls.CSV_FILE, cls.KEYS)
            cls._file_initialized = True

        try:
            csv_df = SMBClient._read_csv(conn, cls.CSV_FILE)
        except RuntimeError:
            csv_df = pd.DataFrame(columns=cls.KEYS)

        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        existing_record = matched_rows.iloc[0].to_dict().copy() if not matched_rows.empty else None

        if not existing_record:
            existing_record = ERPDatabaseClient.Contact.get_by_id(entry["Id"])
            if existing_record:
                existing_record = existing_record.copy()

        if not existing_record:
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS and entry[field] is not None
            )
            if not is_modified:
                return

            synced_record = {
                key: entry.get(key) if entry.get(key) is not None else existing_record.get(key)
                for key in cls.KEYS
            }

        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)
        SMBClient._store_csv(conn, updated_df, cls.CSV_FILE)

class _ThirdReference:
    """Handles third party reference data operations"""
    KEYS = ["ThirdId", "ItemId", "Reference"]
    CSV_FILE = os.getenv('SMB_THIRDREFERENCE_CSV', 'thirdreference.csv')
    _file_initialized = False

    @classmethod
    @smb_connection_handler
    def sync(cls, conn, entry):
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file: {cls.CSV_FILE}")
            SMBClient._create_csv(conn, cls.CSV_FILE, cls.KEYS)
            cls._file_initialized = True

        try:
            csv_df = SMBClient._read_csv(conn, cls.CSV_FILE)
        except RuntimeError:
            csv_df = pd.DataFrame(columns=cls.KEYS)

        matched_rows = csv_df[
            (csv_df["ItemId"] == entry["ItemId"]) &
            (csv_df["ThirdId"] == entry["ThirdId"])
        ]
        existing_record = matched_rows.iloc[0].to_dict().copy() if not matched_rows.empty else None

        if not existing_record:
            existing_record = ERPDatabaseClient.ThirdReference.get_by_item_id_and_third_id(
                entry["ItemId"], entry["ThirdId"]
            )
            if existing_record:
                existing_record = existing_record.copy()

        if not existing_record:
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS and entry[field] is not None
            )
            if not is_modified:
                return

            synced_record = {
                key: entry.get(key) if entry.get(key) is not None else existing_record.get(key)
                for key in cls.KEYS
            }

        csv_df = csv_df[
            ~((csv_df["ItemId"] == synced_record["ItemId"]) &
              (csv_df["ThirdId"] == synced_record["ThirdId"]))
        ]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)
        SMBClient._store_csv(conn, updated_df, cls.CSV_FILE)

class SMBClient:
    """Main SMB client class with optimized connection handling"""
    CustomerSubFamily = _CustomerSubFamily
    Contact = _Contact
    ThirdReference = _ThirdReference
    
    _conn = None
    _config = None

    @classmethod
    def _get_smb_config(cls):
        if cls._config is None:
            cls._config = {
                'server': os.getenv('SMB_SERVER'),
                'share': os.getenv('SMB_SHARE'),
                'username': os.getenv('SMB_USERNAME'),
                'password': os.getenv('SMB_PASSWORD'),
                'client_name': os.getenv('SMB_CLIENT_NAME', 'client'),
                'server_name': os.getenv('SMB_SERVER_NAME', 'smbserver'),
                'port': int(os.getenv('SMB_PORT', 445))
            }
        return cls._config

    @classmethod
    def _connect(cls):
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

    @classmethod
    def _get_connection(cls):
        if cls._conn is None:
            cls._conn = cls._connect()
        return cls._conn

    @classmethod
    def _close_connection(cls):
        if cls._conn:
            cls._conn.close()
            cls._conn = None

    @classmethod
    def _get_latest_timestamped_file(cls, conn, base_filename):
        share = cls._get_smb_config()['share']
        files = conn.listPath(share, '/')
        matching_files = [f.filename for f in files 
                        if f.filename.startswith(base_filename) and f.filename.endswith('.csv')]
        
        if not matching_files:
            return None
            
        return max(matching_files, key=lambda x: cls._extract_timestamp(x))

    @classmethod
    def _extract_timestamp(cls, filename):
        try:
            timestamp_str = filename.split('_')[-2] + '_' + filename.split('_')[-1].split('.')[0]
            return datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
        except:
            return datetime.min

    @classmethod
    def _generate_timestamped_filename(cls, base_filename):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{base_filename}_{timestamp}.csv"

    @classmethod
    def _create_csv(cls, conn, base_filename, headers=None):
        filename = cls._generate_timestamped_filename(base_filename)
        buffer = BytesIO()
        pd.DataFrame(columns=headers or []).to_csv(buffer, index=False)
        buffer.seek(0)
        conn.storeFile(cls._get_smb_config()['share'], filename, buffer)
        return filename

    @classmethod
    def _read_csv(cls, conn, base_filename):
        filename = cls._get_latest_timestamped_file(conn, base_filename)
        if not filename:
            raise FileNotFoundError(f"No files found matching pattern: {base_filename}_*.csv")
            
        buffer = BytesIO()
        conn.retrieveFile(cls._get_smb_config()['share'], filename, buffer)
        buffer.seek(0)
        return pd.read_csv(buffer)

    @classmethod
    def _store_csv(cls, conn, df, base_filename):
        filename = cls._get_latest_timestamped_file(conn, base_filename)
        if not filename:
            raise FileNotFoundError(f"No files found matching pattern: {base_filename}_*.csv")
        
        buffer = BytesIO()
        df.to_csv(buffer, index=False)
        buffer.seek(0)
        conn.storeFile(cls._get_smb_config()['share'], filename, buffer)
        return filename