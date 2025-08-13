import pandas as pd
import os
from io import BytesIO
from smb.SMBConnection import SMBConnection
from core.erp_database_client import ERPDatabaseClient
from dotenv import load_dotenv
from datetime import datetime
from queue import Queue
from threading import Lock
import contextlib
import logging
from typing import Optional, Dict, List, Any, Iterator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

class SMBConnectionPool:
    """Connection pool for SMB connections"""
    _max_pool_size = int(os.getenv("SMB_MAX_POOL_SIZE", "5"))
    _pool = Queue(maxsize=_max_pool_size)
    _lock = Lock()
    _initialized = False
    _config = None

    @classmethod
    def _get_config(cls) -> Dict[str, Any]:
        """Get SMB configuration from environment variables"""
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
    def _create_connection(cls) -> SMBConnection:
        """Create a new SMB connection"""
        config = cls._get_config()
        conn = SMBConnection(
            username=config['username'],
            password=config['password'],
            my_name=config['client_name'],
            remote_name=config['server_name'],
            use_ntlm_v2=True
        )
        
        if not conn.connect(config['server'], config['port']):
            logger.error("Failed to connect to SMB server")
            raise ConnectionError("Failed to connect to SMB server")
        
        logger.info("Created new SMB connection")
        return conn

    @classmethod
    def _is_connection_valid(cls, conn: SMBConnection) -> bool:
        """Check if an SMB connection is still valid"""
        try:
            # Simple operation to test connection
            conn.listPath(cls._get_config()['share'], '/')
            return True
        except Exception as e:
            logger.warning(f"Connection validation failed: {str(e)}")
            return False

    @classmethod
    def initialize_pool(cls) -> None:
        """Initialize the connection pool"""
        with cls._lock:
            if cls._initialized:
                return
                
            logger.info(f"Initializing SMB connection pool with {cls._max_pool_size} connections")
            for _ in range(cls._max_pool_size):
                try:
                    cls._pool.put(cls._create_connection())
                except Exception as e:
                    logger.error(f"Failed to initialize connection pool: {str(e)}")
                    raise
                    
            cls._initialized = True
            logger.info("SMB connection pool initialized successfully")

    @classmethod
    def get_connection(cls, timeout: int = 30) -> SMBConnection:
        """
        Get a connection from the pool
        
        Args:
            timeout: Maximum time to wait for a connection (in seconds)
            
        Returns:
            A valid SMB connection
            
        Raises:
            TimeoutError: If no connection becomes available within timeout
            ConnectionError: If there's an issue with the connection
        """
        cls.initialize_pool()
        
        try:
            conn = cls._pool.get(block=True, timeout=timeout)
            
            # Verify connection is still valid
            if not cls._is_connection_valid(conn):
                logger.warning("Retrieved invalid connection, creating new one")
                conn.close()
                conn = cls._create_connection()
                
            logger.debug("Successfully retrieved connection from pool")
            return conn
        except Exception as e:
            logger.error(f"Failed to get connection: {str(e)}")
            raise

    @classmethod
    def return_connection(cls, conn: Optional[SMBConnection]) -> None:
        """Return a connection to the pool"""
        if not conn:
            return
            
        try:
            if not cls._is_connection_valid(conn):
                logger.warning("Returning invalid connection, replacing with new one")
                conn.close()
                conn = cls._create_connection()
                
            cls._pool.put(conn)
            logger.debug("Successfully returned connection to pool")
        except Exception as e:
            logger.error(f"Error returning connection to pool: {str(e)}")
            if conn:
                conn.close()

    @classmethod
    @contextlib.contextmanager
    def connection_context(cls, timeout: int = 30) -> Iterator[SMBConnection]:
        """
        Context manager for SMB connection handling
        
        Example:
            with SMBConnectionPool.connection_context() as conn:
                files = conn.listPath(share, '/')
        """
        conn = None
        try:
            conn = cls.get_connection(timeout)
            yield conn
        finally:
            if conn:
                cls.return_connection(conn)

    @classmethod
    def close_all(cls) -> None:
        """Close all connections in the pool"""
        logger.info("Closing all SMB connections in the pool")
        while not cls._pool.empty():
            try:
                conn = cls._pool.get()
                conn.close()
            except Exception as e:
                logger.error(f"Error closing connection: {str(e)}")

    @classmethod
    def get_pool_status(cls) -> Dict[str, Any]:
        """Get current pool status metrics"""
        return {
            "max_size": cls._max_pool_size,
            "current_size": cls._pool.qsize(),
            "available": cls._pool.qsize(),
            "initialized": cls._initialized
        }


class _CustomerSubFamily:
    """Handles customer subfamily data operations"""
    KEYS = ['Id', 'Caption']
    CSV_FILE = os.getenv('SMB_CUSTOMER_SUBFAMILY_CSV', 'customer_subfamily.csv')
    _file_initialized = False
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        """Synchronizes a customer subfamily entry with CSV"""
        with cls._init_lock:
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
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        """Synchronizes a contact entry with CSV"""
        with cls._init_lock:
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
    _init_lock = Lock()

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> None:
        """Synchronizes a ThirdReference entry with CSV"""
        with cls._init_lock:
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
    """Main SMB client class with enhanced connection pooling"""
    CustomerSubFamily = _CustomerSubFamily
    Contact = _Contact
    ThirdReference = _ThirdReference
    
    @staticmethod
    def _generate_timestamped_filename(base_filename: str) -> str:
        """Generates timestamped filename"""
        return f"{base_filename}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    @classmethod
    def _get_latest_timestamped_file(cls, conn: SMBConnection, base_filename: str) -> Optional[str]:
        """Finds latest timestamped file version"""
        share = SMBConnectionPool._get_config()['share']
        files = conn.listPath(share, '/')
        matching_files = [f.filename for f in files 
                         if f.filename.startswith(base_filename) and f.filename.endswith('.csv')]
        
        if not matching_files:
            return None
        return max(matching_files, key=lambda x: cls._extract_timestamp(x))

    @staticmethod
    def _extract_timestamp(filename: str) -> datetime:
        """Extracts timestamp from filename"""
        try:
            timestamp_str = filename.split('_')[-2] + '_' + filename.split('_')[-1].split('.')[0]
            return datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
        except:
            return datetime.min

    @classmethod
    def _create_csv(cls, base_filename: str, headers: Optional[List[str]] = None) -> str:
        """Creates empty CSV file with headers"""
        with SMBConnectionPool.connection_context() as conn:
            filename = cls._generate_timestamped_filename(base_filename)
            buffer = BytesIO()
            pd.DataFrame(columns=headers or []).to_csv(buffer, index=False)
            buffer.seek(0)
            conn.storeFile(SMBConnectionPool._get_config()['share'], filename, buffer)
            return filename

    @classmethod
    def _read_csv(cls, base_filename: str) -> pd.DataFrame:
        """Reads latest CSV into DataFrame"""
        with SMBConnectionPool.connection_context() as conn:
            filename = cls._get_latest_timestamped_file(conn, base_filename)
            if not filename:
                raise FileNotFoundError(f"No files found matching: {base_filename}_*.csv")
                
            buffer = BytesIO()
            conn.retrieveFile(SMBConnectionPool._get_config()['share'], filename, buffer)
            buffer.seek(0)
            return pd.read_csv(buffer)

    @classmethod
    def _store_csv(cls, df: pd.DataFrame, base_filename: str) -> str:
        """Stores DataFrame to CSV"""
        with SMBConnectionPool.connection_context() as conn:
            filename = cls._get_latest_timestamped_file(conn, base_filename)
            if not filename:
                raise FileNotFoundError(f"No files found matching: {base_filename}_*.csv")
            
            buffer = BytesIO()
            df.to_csv(buffer, index=False)
            buffer.seek(0)
            conn.storeFile(SMBConnectionPool._get_config()['share'], filename, buffer)
            return filename

    @classmethod
    def cleanup(cls) -> None:
        """Clean up all connections in pool"""
        SMBConnectionPool.close_all()

    @classmethod
    def test_connection(cls) -> bool:
        """Test if SMB connection is working"""
        try:
            with SMBConnectionPool.connection_context() as conn:
                conn.listPath(SMBConnectionPool._get_config()['share'], '/')
                return True
        except Exception:
            return False


# Register cleanup on program exit
import atexit
atexit.register(SMBClient.cleanup)