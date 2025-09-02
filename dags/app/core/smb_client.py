import pandas as pd
import os
from io import BytesIO, StringIO
import smbclient
from app.core.erp_database_client import ERPDatabaseClient
from datetime import datetime
from threading import Lock
from typing import Optional, Dict, List, Any
from app.utils.logger import logger
from airflow.configuration import conf

# Initialize SMB connection once
def initialize_smb():
    """Initialize SMB connection with environment variables."""
    server = conf.get('smb', 'SERVER', fallback='')
    username = conf.get('smb', 'USERNAME', fallback='')
    password = conf.get('smb', 'PASSWORD', fallback='')
    port_str = conf.get('smb', 'PORT', fallback='')
    port = int(port_str) if port_str else None

    if not server or not username:
        raise RuntimeError("SMB configuration missing (SMB_SERVER/SMB_USERNAME).")
    
    smbclient.register_session(
        server=server,
        username=username,
        password=password,
        port=port
    )

class _CustomerSubFamily:
    KEYS = ['Id', 'Caption']
    CSV_FILE = conf.get('smb', 'CUSTOMER_SUBFAMILY_CSV', fallback='customer_subfamily.csv')
    SHARE = conf.get('smb', 'CUSTOMER_SUBFAMILY_SHARE', fallback='')
    _file_initialized = False
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        with cls._init_lock:
            if not cls._file_initialized:
                try:
                    SMBClient._create_csv(cls.CSV_FILE, cls.KEYS, cls.SHARE)
                    cls._file_initialized = True
                    logger.info(f"CSV file {cls.CSV_FILE} initialized successfully")
                except Exception as e:
                    raise ConnectionError(f"Failed to initialize CSV: {e}")

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE, cls.SHARE)
        except Exception as e:
            raise ConnectionError(f"Failed to read CSV: {e}")

        # Convert entry Id to string for comparison (CSV stores everything as strings)
        entry_id_str = str(entry["Id"])
        matched_rows = csv_df[csv_df["Id"] == entry_id_str]
        existing_record = matched_rows.iloc[0].to_dict().copy() if not matched_rows.empty else None

        if not existing_record:
            existing_record = ERPDatabaseClient.CustomerSubFamily.get_by_id(entry["Id"])
            if existing_record:
                existing_record = existing_record.copy()
                # Convert all values to string for consistent comparison
                existing_record = {k: str(v) if v is not None else None for k, v in existing_record.items()}

        if not existing_record:
            logger.info(f"CustomerSubFamily {entry_id_str} not found, creating new record")
            # Convert all entry values to string for CSV storage
            synced_record = {key: str(entry.get(key)) if entry.get(key) is not None else None for key in cls.KEYS}
        else:
            logger.info(f"CustomerSubFamily {entry_id_str} found, updating record")
            is_modified = False
            # Convert entry values to string for consistent comparison
            entry_str = {k: str(v) if v is not None else None for k, v in entry.items()}
            
            for field in cls.KEYS:
                if field in entry_str and entry_str[field] is not None:
                    csv_value = existing_record.get(field)
                    entry_value = entry_str[field]
                    
                    # Handle None values and string comparison
                    if csv_value != entry_value:
                        logger.info(f"Data difference found for field {field} - csv_value:{csv_value} vs entry_value:{entry_value}")
                        is_modified = True
            
            if not is_modified:
                return

            synced_record = {
                key: entry_str.get(key) if entry_str.get(key) is not None else existing_record.get(key)
                for key in cls.KEYS
            }

        # Use string version of ID for CSV comparison
        csv_df = csv_df[csv_df["Id"] != str(synced_record["Id"])]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        try:
            SMBClient._store_csv(updated_df, cls.CSV_FILE, cls.SHARE)
        except Exception as e:
            raise ConnectionError(f"Failed to store CSV: {e}")


class _Contact:
    KEYS = [
        "Id", "ContactFields_Civility", "ContactFields_Name",
        "ContactFields_FirstName", "ContactFields_Fax", "ContactFields_Email",
        "ContactFields_CellPhone", "IsMainDelivery",
        "AddressFields_Address1", "AddressFields_Address2", "AddressFields_Address3",
        "AddressFields_Address4", "AddressFields_ZipCode", "AddressFields_City",
        "AddressFields_State", "AddressFields_CountryIsoCode"
    ]
    CSV_FILE = conf.get('smb', 'CONTACT_CSV', fallback='contact.csv')
    SHARE = conf.get('smb', 'CONTACT_SHARE', fallback='')
    _file_initialized = False
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        with cls._init_lock:
            if not cls._file_initialized:
                try:
                    SMBClient._create_csv(cls.CSV_FILE, cls.KEYS, cls.SHARE)
                    cls._file_initialized = True
                    logger.info(f"CSV file {cls.CSV_FILE} initialized successfully")
                except Exception as e:
                    raise ConnectionError(f"Failed to initialize CSV: {e}")

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE, cls.SHARE)
        except Exception as e:
            raise ConnectionError(f"Failed to read CSV: {e}")

        # Convert entry Id to string for comparison (CSV stores everything as strings)
        entry_id_str = str(entry["Id"])
        matched_rows = csv_df[csv_df["Id"] == entry_id_str]
        existing_record = matched_rows.iloc[0].to_dict().copy() if not matched_rows.empty else None

        if not existing_record:
            existing_record = ERPDatabaseClient.Contact.get_by_id(entry["Id"])
            if existing_record:
                existing_record = existing_record.copy()
                # Convert all values to string for consistent comparison
                existing_record = {k: str(v) if v is not None else None for k, v in existing_record.items()}

        result = "Skipped"
        if not existing_record:
            logger.info(f"Contact {entry_id_str} not found, creating new record")
            # Convert all entry values to string for CSV storage
            synced_record = {key: str(entry.get(key)) if entry.get(key) is not None else None for key in cls.KEYS}
            result = "Created"
        else:
            logger.info(f"Contact {entry_id_str} found, updating record")
            is_modified = False
            # Convert entry values to string for consistent comparison
            entry_str = {k: str(v) if v is not None else None for k, v in entry.items()}
            
            for field in cls.KEYS:
                if field in entry_str and entry_str[field] is not None:
                    csv_value = existing_record.get(field)
                    entry_value = entry_str[field]
                    
                    # Handle None values and string comparison
                    if csv_value != entry_value:
                        logger.info(f"Data difference found for field {field} - csv_value:{csv_value} vs entry_value:{entry_value}")
                        is_modified = True            
            if not is_modified:
                return result
            result = "Updated"

            synced_record = {
                key: entry_str.get(key) if entry_str.get(key) is not None else existing_record.get(key)
                for key in cls.KEYS
            }

        # Use string version of ID for CSV comparison
        csv_df = csv_df[csv_df["Id"] != str(synced_record["Id"])]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        try:
            SMBClient._store_csv(updated_df, cls.CSV_FILE, cls.SHARE)
        except Exception as e:
            raise ConnectionError(f"Failed to store CSV: {e}")


class _ThirdReference:
    KEYS = ["ThirdId", "ItemId", "Reference"]
    CSV_FILE = conf.get('smb', 'THIRDREFERENCE_CSV', fallback='third_reference.csv')
    SHARE = conf.get('smb', 'THIRDREFERENCE_SHARE', fallback='')
    _file_initialized = False
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        with cls._init_lock:
            if not cls._file_initialized:
                try:
                    SMBClient._create_csv(cls.CSV_FILE, cls.KEYS, cls.SHARE)
                    cls._file_initialized = True
                    logger.info(f"CSV file {cls.CSV_FILE} initialized successfully")
                except Exception as e:
                    raise ConnectionError(f"Failed to initialize CSV: {e}")

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE, cls.SHARE)
        except Exception as e:
            raise ConnectionError(f"Failed to read CSV: {e}")

        # Convert entry IDs to string for comparison (CSV stores everything as strings)
        third_id_str = str(entry["ThirdId"])
        item_id_str = str(entry["ItemId"])
        
        matched_rows = csv_df[
            (csv_df["ItemId"] == item_id_str) &
            (csv_df["ThirdId"] == third_id_str)
        ]
        existing_record = matched_rows.iloc[0].to_dict().copy() if not matched_rows.empty else None

        if not existing_record:
            existing_record = ERPDatabaseClient.ThirdReference.get_by_item_id_and_third_id(
                entry["ItemId"], entry["ThirdId"]
            )
            if existing_record:
                existing_record = existing_record.copy()
                # Convert all values to string for consistent comparison
                existing_record = {k: str(v) if v is not None else None for k, v in existing_record.items()}

        result = "Skipped"
        if not existing_record:
            logger.info(f"No existing record found for ThirdId {third_id_str}, ItemId {item_id_str}")
            # Convert all entry values to string for CSV storage
            synced_record = {key: str(entry.get(key)) if entry.get(key) is not None else None for key in cls.KEYS}
            result = "Created"
        else:
            logger.info(f"Existing record found for ThirdId {third_id_str}, ItemId {item_id_str}")
            is_modified = False
            # Convert entry values to string for consistent comparison
            entry_str = {k: str(v) if v is not None else None for k, v in entry.items()}
            
            for field in cls.KEYS:
                if field in entry_str and entry_str[field] is not None:
                    csv_value = existing_record.get(field)
                    entry_value = entry_str[field]
                    
                    # Handle None values and string comparison
                    if csv_value != entry_value:
                        logger.info(f"Data difference found for field {field} - csv_value:{csv_value} vs entry_value:{entry_value}")
                        is_modified = True
            
            if not is_modified:
                return result
            result = "Updated"

            synced_record = {
                key: entry_str.get(key) if entry_str.get(key) is not None else existing_record.get(key)
                for key in cls.KEYS
            }

        # Use string versions of IDs for CSV comparison
        csv_df = csv_df[
            ~((csv_df["ItemId"] == str(synced_record["ItemId"])) &
              (csv_df["ThirdId"] == str(synced_record["ThirdId"])))
        ]
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        try:
            SMBClient._store_csv(updated_df, cls.CSV_FILE, cls.SHARE)
        except Exception as e:
            raise ConnectionError(f"Failed to store CSV: {e}")


class SMBClient:
    CustomerSubFamily = _CustomerSubFamily
    Contact = _Contact
    ThirdReference = _ThirdReference

    @staticmethod
    def _generate_timestamped_filename(base_filename: str) -> str:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        return f"{timestamp}-{base_filename}.csv"


    @classmethod
    def _get_latest_timestamped_file(cls, base_filename: str, share: str) -> Optional[str]:
        """List the share and find the latest timestamped file for base_filename."""
        server = conf.get('smb', 'SERVER', fallback='')
        files = smbclient.listdir(rf"\\{server}\{share}")
        matching_files = [f for f in files if f.startswith(base_filename) and f.endswith('.csv')]
        if not matching_files:
            return None
        return max(matching_files, key=lambda x: cls._extract_timestamp(x))

    @staticmethod
    def _extract_timestamp(filename: str) -> datetime:
        try:
            timestamp_str = filename.split('_')[-2] + '_' + filename.split('_')[-1].split('.')[0]
            return datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
        except Exception:
            return datetime.min

    @classmethod
    def _create_csv(cls, base_filename: str, headers: Optional[List[str]] = None, share: Optional[str] = None) -> str:
        initialize_smb()
        server = conf.get('smb', 'SERVER', fallback='')
        share = share or conf.get('smb', 'SHARE', fallback='')

        filename = cls._generate_timestamped_filename(base_filename)

        # Create CSV text with required formatting
        s = StringIO()
        pd.DataFrame(columns=headers or []).to_csv(
            s,
            sep=";",
            quotechar='"',
            index=False,
            lineterminator="\r\n"
        )
        data = s.getvalue()

        remote_path = rf"\\{server}\{share}\{filename}"
        with smbclient.open_file(remote_path, mode="w", encoding="utf-8") as remote_file:
            remote_file.write(data)

        return filename

    @classmethod
    def _read_csv(cls, base_filename: str, share: Optional[str] = None) -> pd.DataFrame:
        initialize_smb()
        server = conf.get('smb', 'SERVER', fallback='')
        share = share or conf.get('smb', 'SHARE', fallback='')

        filename = cls._get_latest_timestamped_file(base_filename, share)
        if not filename:
            raise FileNotFoundError(f"No files found matching: {base_filename}_*.csv in share {share}")

        remote_path = rf"\\{server}\{share}\{filename}"
        with smbclient.open_file(remote_path, mode="r", encoding="utf-8") as remote_file:
            return pd.read_csv(remote_file, sep=";", quotechar='"', encoding="utf-8")

    @classmethod
    def _store_csv(cls, df: pd.DataFrame, base_filename: str, share: Optional[str] = None) -> str:
        initialize_smb()
        server = conf.get('smb', 'SERVER', fallback='')
        share = share or conf.get('smb', 'SHARE', fallback='')

        filename = cls._get_latest_timestamped_file(base_filename, share)
        if not filename:
            raise FileNotFoundError(f"No files found matching: {base_filename}_*.csv in share {share}")

        s = StringIO()
        df.to_csv(
            s,
            sep=";",
            quotechar='"',
            index=False,
            lineterminator="\r\n"
        )
        data = s.getvalue()

        remote_path = rf"\\{server}\{share}\{filename}"
        with smbclient.open_file(remote_path, mode="w", encoding="utf-8") as remote_file:
            remote_file.write(data)

        return filename


    @classmethod
    def test_connection(cls) -> bool:
        try:
            initialize_smb()
            server = conf.get('smb', 'SERVER', fallback='')
            
            # Test connection to all shares
            shares_to_test = [
                conf.get('smb', 'CUSTOMER_SUBFAMILY_SHARE', fallback=''),
                conf.get('smb', 'CONTACT_SHARE', fallback=''),
                conf.get('smb', 'THIRDREFERENCE_SHARE', fallback='')
            ]
            
            for share in shares_to_test:
                if share:
                    smbclient.listdir(rf"\\{server}\{share}")
            
            return True
        except Exception as e:
            logger.error(f"SMB connection test failed: {e}")
            return False