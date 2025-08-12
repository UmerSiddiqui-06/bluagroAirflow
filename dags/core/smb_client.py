import pandas as pd
import os
from io import BytesIO
from smb.SMBConnection import SMBConnection
from core.erp_database_client import ERPDatabaseClient
from dotenv import load_dotenv
from utils.logger import logger
from datetime import datetime
load_dotenv()

class _CustomerSubFamily:
    """Handles customer subfamily data operations"""
    KEYS = ['Id', 'Caption']
    CSV_FILE = os.getenv('SMB_CUSTOMER_SUBFAMILY_CSV', 'customer_subfamily.csv')
    _file_initialized = False

    @classmethod
    def sync(cls, entry):
        """Synchronizes a customer subfamily entry with CSV"""
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file: {cls.CSV_FILE}")
            try:
                SMBClient._create_csv(cls.CSV_FILE, cls.KEYS)
            except Exception as e:
                logger.error(f"Failed to initialize CSV: {e}")
                raise
            cls._file_initialized = True

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
        except Exception as e:
            logger.error(f"Failed to read CSV: {e}")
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
        
        try:
            SMBClient._store_csv(updated_df, cls.CSV_FILE)
        except Exception as e:
            logger.error(f"Failed to store CSV: {e}")
            raise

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
    def sync(cls, entry):
        """Synchronizes a contact entry with CSV"""
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file: {cls.CSV_FILE}")
            try:
                SMBClient._create_csv(cls.CSV_FILE, cls.KEYS)
            except Exception as e:
                logger.error(f"Failed to initialize CSV: {e}")
                raise
            cls._file_initialized = True

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
        except Exception as e:
            logger.error(f"Failed to read CSV: {e}")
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
        
        try:
            SMBClient._store_csv(updated_df, cls.CSV_FILE)
        except Exception as e:
            logger.error(f"Failed to store CSV: {e}")
            raise

class _ThirdReference:
    """Handles third party reference data operations"""
    KEYS = ["ThirdId", "ItemId", "Reference"]
    CSV_FILE = os.getenv('SMB_THIRDREFERENCE_CSV', 'thirdreference.csv')
    _file_initialized = False

    @classmethod
    def sync(cls, entry):
        """Synchronizes a ThirdReference entry with CSV"""
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file: {cls.CSV_FILE}")
            try:
                SMBClient._create_csv(cls.CSV_FILE, cls.KEYS)
            except Exception as e:
                logger.error(f"Failed to initialize CSV: {e}")
                raise
            cls._file_initialized = True

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
        except Exception as e:
            logger.error(f"Failed to read CSV: {e}")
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
        
        try:
            SMBClient._store_csv(updated_df, cls.CSV_FILE)
        except Exception as e:
            logger.error(f"Failed to store CSV: {e}")
            raise

class SMBClient:
    """Main SMB client class with proper connection handling"""
    CustomerSubFamily = _CustomerSubFamily
    Contact = _Contact
    ThirdReference = _ThirdReference
    
    @classmethod
    def _get_smb_config(cls):
        """Returns SMB configuration"""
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
        """Establishes SMB connection"""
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
    def _get_latest_timestamped_file(cls, base_filename):
        """Finds latest timestamped file version"""
        conn = None
        try:
            conn = cls._connect()
            share = cls._get_smb_config()['share']
            files = conn.listPath(share, '/')
            matching_files = [f.filename for f in files 
                            if f.filename.startswith(base_filename) and f.filename.endswith('.csv')]
            
            if not matching_files:
                return None
            return max(matching_files, key=lambda x: cls._extract_timestamp(x))
        except Exception as e:
            raise RuntimeError(f"Failed to find latest file: {str(e)}")
        finally:
            if conn:
                conn.close()

    @staticmethod
    def _extract_timestamp(filename):
        """Extracts timestamp from filename"""
        try:
            timestamp_str = filename.split('_')[-2] + '_' + filename.split('_')[-1].split('.')[0]
            return datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
        except:
            return datetime.min

    @staticmethod
    def _generate_timestamped_filename(base_filename):
        """Generates timestamped filename"""
        return f"{base_filename}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    @classmethod
    def _create_csv(cls, base_filename, headers=None):
        """Creates empty CSV file with headers"""
        conn = None
        try:
            filename = cls._generate_timestamped_filename(base_filename)
            conn = cls._connect()
            buffer = BytesIO()
            pd.DataFrame(columns=headers or []).to_csv(buffer, index=False)
            buffer.seek(0)
            conn.storeFile(cls._get_smb_config()['share'], filename, buffer)
            return filename
        except Exception as e:
            logger.error(f"Failed to create CSV: {e}")
            raise RuntimeError(f"Failed to create CSV: {str(e)}")
        finally:
            if conn:
                conn.close()

    @classmethod
    def _read_csv(cls, base_filename):
        """Reads latest CSV into DataFrame"""
        conn = None
        try:
            filename = cls._get_latest_timestamped_file(base_filename)
            if not filename:
                raise FileNotFoundError(f"No files found matching: {base_filename}_*.csv")
                
            conn = cls._connect()
            buffer = BytesIO()
            conn.retrieveFile(cls._get_smb_config()['share'], filename, buffer)
            buffer.seek(0)
            return pd.read_csv(buffer)
        except Exception as e:
            logger.error(f"Failed to read CSV: {e}")
            raise RuntimeError(f"Failed to read CSV: {str(e)}")
        finally:
            if conn:
                conn.close()

    @classmethod
    def _store_csv(cls, df, base_filename):
        """Stores DataFrame to CSV"""
        conn = None
        try:
            filename = cls._get_latest_timestamped_file(base_filename)
            if not filename:
                raise FileNotFoundError(f"No files found matching: {base_filename}_*.csv")
            
            conn = cls._connect()
            buffer = BytesIO()
            df.to_csv(buffer, index=False)
            buffer.seek(0)
            conn.storeFile(cls._get_smb_config()['share'], filename, buffer)
            return filename
        except Exception as e:
            logger.error(f"Failed to store CSV: {e}")
            raise RuntimeError(f"Failed to store CSV: {str(e)}")
        finally:
            if conn:
                conn.close()