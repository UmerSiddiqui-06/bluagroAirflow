import pandas as pd
import os
from io import BytesIO, StringIO
import smbclient
from app.core.erp_database_client import ERPDatabaseClient
from dotenv import load_dotenv
from datetime import datetime
from threading import Lock
from typing import Optional, Dict, List, Any
from app.utils.logger import logger

load_dotenv()

# Initialize SMB connection once
def initialize_smb():
    """Initialize SMB connection with environment variables."""
    server = os.getenv('SMB_SERVER')
    username = os.getenv('SMB_USERNAME')
    password = os.getenv('SMB_PASSWORD')
    port = int(os.getenv('SMB_PORT')) if os.getenv('SMB_PORT') else None
    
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
    CSV_FILE = os.getenv('SMB_CUSTOMER_SUBFAMILY_CSV', 'customer_subfamily.csv')
    _file_initialized = False
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        with cls._init_lock:
            if not cls._file_initialized:
                try:
                    SMBClient._create_csv(cls.CSV_FILE, cls.KEYS)
                    cls._file_initialized = True
                    logger.info(f"CSV file {cls.CSV_FILE} initialized successfully")
                except Exception as e:
                    raise ConnectionError(f"Failed to initialize CSV: {e}")

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
        except Exception as e:
            raise ConnectionError(f"Failed to read CSV: {e}")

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
            raise ConnectionError(f"Failed to store CSV: {e}")


class _Contact:
    KEYS = [
        "Id", "ContactFields_Civility", "ContactFields_Name",
        "ContactFields_FirstName", "ContactFields_Fax", "ContactFields_Email",
        "ContactFields_Phone", "ContactFields_CellPhone", "IsMainDelivery",
        "AddressFields_Address1", "AddressFields_Address2", "AddressFields_Address3",
        "AddressFields_Address4", "AddressFields_ZipCode", "AddressFields_City",
        "AddressFields_State", "AddressFields_CountryIsoCode"
    ]
    CSV_FILE = os.getenv('SMB_CONTACT_CSV', 'contact.csv')
    _file_initialized = False
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        with cls._init_lock:
            if not cls._file_initialized:
                try:
                    SMBClient._create_csv(cls.CSV_FILE, cls.KEYS)
                    cls._file_initialized = True
                    logger.info(f"CSV file {cls.CSV_FILE} initialized successfully")
                except Exception as e:
                    raise ConnectionError(f"Failed to initialize CSV: {e}")

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
        except Exception as e:
            raise ConnectionError(f"Failed to read CSV: {e}")

        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        existing_record = matched_rows.iloc[0].to_dict().copy() if not matched_rows.empty else None

        if not existing_record:
            existing_record = ERPDatabaseClient.Contact.get_by_id(entry["Id"])
            if existing_record:
                existing_record = existing_record.copy()

        if not existing_record:
            logger.debug(f"Creating new contact entry for {entry['Id']}")
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = False
            for field in entry:
                if field in cls.KEYS and entry[field] is not None:
                    if existing_record.get(field) != entry[field]:
                        is_modified = True
                        logger.debug(f"Field '{field}' differs for contact with id {entry['Id']}: {existing_record.get(field)} vs {entry[field]}")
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
            raise ConnectionError(f"Failed to store CSV: {e}")


class _ThirdReference:
    KEYS = ["ThirdId", "ItemId", "Reference"]
    CSV_FILE = os.getenv('SMB_THIRDREFERENCE_CSV', 'thirdreference.csv')
    _file_initialized = False
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        with cls._init_lock:
            if not cls._file_initialized:
                try:
                    SMBClient._create_csv(cls.CSV_FILE, cls.KEYS)
                    cls._file_initialized = True
                    logger.info(f"CSV file {cls.CSV_FILE} initialized successfully")
                except Exception as e:
                    raise ConnectionError(f"Failed to initialize CSV: {e}")

        try:
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
        except Exception as e:
            raise ConnectionError(f"Failed to read CSV: {e}")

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
            logger.debug(f"Creating new ThirdReference entry for ItemId {entry['ItemId']} and ThirdId {entry['ThirdId']}")
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            is_modified = False
            for field in entry:
                if field in cls.KEYS and entry[field] is not None:
                    if existing_record.get(field) != entry[field]:
                        logger.debug(f"Field '{field}' differs for ThirdReference with ItemId {entry['ItemId']} and ThirdId {entry['ThirdId']}: {existing_record.get(field)} vs {entry[field]}")
                        is_modified = True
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
            raise ConnectionError(f"Failed to store CSV: {e}")


class SMBClient:
    CustomerSubFamily = _CustomerSubFamily
    Contact = _Contact
    ThirdReference = _ThirdReference

    @staticmethod
    def _generate_timestamped_filename(base_filename: str) -> str:
        return f"{base_filename}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    @classmethod
    def _get_latest_timestamped_file(cls, base_filename: str) -> Optional[str]:
        """List the share and find the latest timestamped file for base_filename."""
        server = os.getenv('SMB_SERVER')
        share = os.getenv('SMB_SHARE')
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
    def _create_csv(cls, base_filename: str, headers: Optional[List[str]] = None) -> str:
        initialize_smb()
        server = os.getenv('SMB_SERVER')
        share = os.getenv('SMB_SHARE')

        filename = cls._generate_timestamped_filename(base_filename)
        # Create CSV text using StringIO, then encode to bytes.
        s = StringIO()
        pd.DataFrame(columns=headers or []).to_csv(s, index=False)
        data = s.getvalue().encode('utf-8')

        remote_path = rf"\\{server}\{share}\{filename}"
        with smbclient.open_file(remote_path, mode="wb") as remote_file:
            remote_file.write(data)

        return filename

    @classmethod
    def _read_csv(cls, base_filename: str) -> pd.DataFrame:
        initialize_smb()
        server = os.getenv('SMB_SERVER')
        share = os.getenv('SMB_SHARE')

        filename = cls._get_latest_timestamped_file(base_filename)
        if not filename:
            raise FileNotFoundError(f"No files found matching: {base_filename}_*.csv")

        remote_path = rf"\\{server}\{share}\{filename}"
        with smbclient.open_file(remote_path, mode="rb") as remote_file:
            data = remote_file.read()

        return pd.read_csv(BytesIO(data))

    @classmethod
    def _store_csv(cls, df: pd.DataFrame, base_filename: str) -> str:
        initialize_smb()
        server = os.getenv('SMB_SERVER')
        share = os.getenv('SMB_SHARE')

        filename = cls._get_latest_timestamped_file(base_filename)
        if not filename:
            raise FileNotFoundError(f"No files found matching: {base_filename}_*.csv")

        s = StringIO()
        df.to_csv(s, index=False)
        data = s.getvalue().encode('utf-8')

        remote_path = rf"\\{server}\{share}\{filename}"
        with smbclient.open_file(remote_path, mode="wb") as remote_file:
            remote_file.write(data)

        return filename

    @classmethod
    def test_connection(cls) -> bool:
        try:
            initialize_smb()
            server = os.getenv('SMB_SERVER')
            share = os.getenv('SMB_SHARE')
            smbclient.listdir(rf"\\{server}\{share}")
            return True
        except Exception:
            return False