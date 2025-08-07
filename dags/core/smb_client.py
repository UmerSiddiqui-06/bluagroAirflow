import pandas as pd
import os
from io import BytesIO
from smb.SMBConnection import SMBConnection
from core.erp_database_client import ERPDatabaseClient
from dotenv import load_dotenv
from utils.logger import logger
from datetime import datetime
load_dotenv()

# Independent class definitions
class _CustomerSubFamily:
    """Handles customer subfamily data operations"""
    KEYS = ['Id', 'Caption']
    CSV_FILE = os.getenv('SMB_CUSTOMER_SUBFAMILY_CSV', 'customer_subfamily.csv')
    _file_initialized = False  # Class-level flag to track if we've initialized the file

    @classmethod
    def sync(cls, entry):
        """
        Synchronizes a single customer subfamily entry with the existing CSV file.
        - Creates the CSV on first sync call (regardless of file existence)
        - Updates the entry if modified.
        - Skips if no change is detected.
        """
        logger.info(f"Starting sync for Customer SubFamily: {entry['Id']} - {entry['Caption']}")

        # Initialize file on first sync call (executes exactly once per program run)
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file on first sync call: {cls.CSV_FILE}")
            try:
                SMBClient._create_csv(cls.CSV_FILE)  # Will create empty file or overwrite existing
                logger.debug("CSV file initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize CSV file: {e}")
                raise
            cls._file_initialized = True

        try:
            logger.debug(f"Reading CSV file: {cls.CSV_FILE}")
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
            logger.debug(f"CSV file read successfully with {len(csv_df)} records")
        except RuntimeError as e:
            logger.error(f"Failed to read CSV file after initialization: {e}")
            csv_df = pd.DataFrame(columns=cls.KEYS)  # Fallback to empty DataFrame

        # Rest of your existing sync logic...
        logger.debug(f"Looking for existing record with Id: {entry['Id']}")
        existing_record = None
        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]

        if not matched_rows.empty:
            logger.debug(f"Found existing record in CSV for Id: {entry['Id']}")
            existing_record = matched_rows.iloc[0].to_dict()
        else:
            logger.debug(f"No match found in CSV. Checking ERP database for Id: {entry['Id']}")
            existing_record = ERPDatabaseClient.CustomerSubFamily.get_by_id(entry["Id"])
            if existing_record:
                logger.debug(f"Found existing record in ERP database for Id: {entry['Id']}")
            else:
                logger.debug(f"No record found in ERP database for Id: {entry['Id']}")

        # Determine whether to create or update
        if not existing_record:
            logger.info(f"No existing record found. Creating new entry for: {entry['Caption']}")
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            logger.debug(f"Checking for changes between existing and incoming entry.")
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS
            )

            if not is_modified:
                logger.info(f"No changes detected for: {entry['Caption']}. Skipping sync.")
                return

            logger.info(f"Detected changes. Updating existing entry for: {entry['Caption']}")
            synced_record = {key: entry.get(key) for key in cls.KEYS}

        # Remove old record and append updated one
        logger.debug(f"Removing any existing record with Id: {synced_record['Id']} from CSV")
        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]
        
        logger.debug(f"Appending updated/new record for Id: {synced_record['Id']}")
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        logger.debug(f"Writing updated CSV with {len(updated_df)} total records")
        SMBClient._store_csv(updated_df, cls.CSV_FILE)

        logger.info(f"Successfully synced Customer SubFamily: {entry['Caption']}")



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
    _file_initialized = False  # Class-level flag to track initialization

    @classmethod
    def sync(cls, entry):
        """Synchronizes a single contact entry with the existing CSV file."""
        logger.info(f"Starting sync for Contact: Id={entry['Id']}")

        # Initialize file on first sync call (executes exactly once per program run)
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file on first sync call: {cls.CSV_FILE}")
            try:
                SMBClient._create_csv(cls.CSV_FILE)  # Will create empty file or overwrite existing
                logger.debug("CSV file initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize CSV file: {e}")
                raise
            cls._file_initialized = True

        try:
            logger.debug(f"Reading CSV file: {cls.CSV_FILE}")
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
            logger.debug(f"CSV file read successfully with {len(csv_df)} records")
        except RuntimeError as e:
            logger.error(f"Failed to read CSV file after initialization: {e}")
            csv_df = pd.DataFrame(columns=cls.KEYS)  # Fallback to empty DataFrame

        # Locate existing record
        logger.debug(f"Searching for existing contact with Id: {entry['Id']}")
        matched_rows = csv_df[csv_df["Id"] == entry["Id"]]
        existing_record = matched_rows.iloc[0].to_dict() if not matched_rows.empty else None

        if existing_record:
            logger.debug(f"Found existing contact in CSV with Id: {entry['Id']}")
        else:
            logger.debug(f"No matching contact in CSV. Checking ERP database.")
            existing_record = ERPDatabaseClient.Contact.get_by_id(entry["Id"])
            if existing_record:
                logger.debug(f"Found contact in ERP DB with Id: {entry['Id']}")
            else:
                logger.debug(f"No contact found in ERP DB for Id: {entry['Id']}")

        # Determine sync action
        if not existing_record:
            logger.info(f"Creating new contact entry for Id: {entry['Id']}")
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            logger.debug(f"Checking for changes in contact with Id: {entry['Id']}")
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS
            )

            if not is_modified:
                logger.info(f"No changes detected for contact with Id: {entry['Id']}. Skipping sync.")
                return

            logger.info(f"Changes detected. Updating contact entry for Id: {entry['Id']}")
            synced_record = {key: entry.get(key) for key in cls.KEYS}

        # Update and save CSV
        logger.debug(f"Removing any existing contact record from CSV with Id: {synced_record['Id']}")
        csv_df = csv_df[csv_df["Id"] != synced_record["Id"]]

        logger.debug(f"Appending updated contact record for Id: {synced_record['Id']}")
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        logger.debug(f"Saving updated CSV file with {len(updated_df)} records")
        SMBClient._store_csv(updated_df, cls.CSV_FILE)

        logger.info(f"Successfully synced contact with Id: {entry['Id']}")



class _ThirdReference:
    """Handles third party reference data operations"""
    KEYS = ["ThirdId", "ItemId", "Reference"]
    CSV_FILE = os.getenv('SMB_THIRDREFERENCE_CSV', 'thirdreference.csv')
    _file_initialized = False  # Class-level flag to track initialization

    @classmethod
    def sync(cls, entry):
        """Synchronizes a ThirdReference entry with the CSV file."""
        logger.info(f"Starting sync for ThirdReference: ItemId={entry['ItemId']}, ThirdId={entry['ThirdId']}")

        # Initialize file on first sync call (executes exactly once per program run)
        if not cls._file_initialized:
            logger.info(f"Initializing CSV file on first sync call: {cls.CSV_FILE}")
            try:
                SMBClient._create_csv(cls.CSV_FILE)  # Will create empty file or overwrite existing
                logger.debug("CSV file initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize CSV file: {e}")
                raise
            cls._file_initialized = True

        try:
            logger.debug(f"Reading CSV file: {cls.CSV_FILE}")
            csv_df = SMBClient._read_csv(cls.CSV_FILE)
            logger.debug(f"CSV file read successfully with {len(csv_df)} records")
        except RuntimeError as e:
            logger.error(f"Failed to read CSV file after initialization: {e}")
            csv_df = pd.DataFrame(columns=cls.KEYS)  # Fallback to empty DataFrame

        # Locate existing record
        logger.debug(f"Searching for record with ItemId={entry['ItemId']} and ThirdId={entry['ThirdId']}")
        matched_rows = csv_df[
            (csv_df["ItemId"] == entry["ItemId"]) & 
            (csv_df["ThirdId"] == entry["ThirdId"])
        ]
        existing_record = matched_rows.iloc[0].to_dict() if not matched_rows.empty else None

        if existing_record:
            logger.debug("Found matching record in CSV")
        else:
            logger.debug("No match found in CSV. Checking ERP database.")
            existing_record = ERPDatabaseClient.ThirdReference.get_by_item_id_and_third_id(
                entry["ItemId"], entry["ThirdId"]
            )
            if existing_record:
                logger.debug("Found record in ERP database")
            else:
                logger.debug("No record found in ERP database")

        # Determine sync action
        if not existing_record:
            logger.info(f"Creating new ThirdReference entry: ItemId={entry['ItemId']}, ThirdId={entry['ThirdId']}")
            synced_record = {key: entry.get(key) for key in cls.KEYS}
        else:
            logger.debug("Checking for changes between existing and incoming entry")
            is_modified = any(
                existing_record.get(field) != entry[field]
                for field in entry if field in cls.KEYS
            )

            if not is_modified:
                logger.info(f"No changes detected for ItemId={entry['ItemId']}, ThirdId={entry['ThirdId']}. Skipping sync.")
                return

            logger.info(f"Changes detected. Updating record for ItemId={entry['ItemId']}, ThirdId={entry['ThirdId']}")
            synced_record = {key: entry.get(key) for key in cls.KEYS}

        # Update CSV
        logger.debug(f"Removing existing record from CSV for ItemId={synced_record['ItemId']}, ThirdId={synced_record['ThirdId']}")
        csv_df = csv_df[
            ~((csv_df["ItemId"] == synced_record["ItemId"]) & 
            (csv_df["ThirdId"] == synced_record["ThirdId"]))
        ]

        logger.debug("Appending new/updated record to DataFrame")
        updated_df = pd.concat([csv_df, pd.DataFrame([synced_record])], ignore_index=True)

        logger.debug(f"Saving updated CSV with {len(updated_df)} records")
        SMBClient._store_csv(updated_df, cls.CSV_FILE)

        logger.info(f"Successfully synced ThirdReference: ItemId={entry['ItemId']}, ThirdId={entry['ThirdId']}")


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
            conn = SMBClient._connect()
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
            conn = SMBClient._connect()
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
            conn = SMBClient._connect()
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
            conn = SMBClient._connect()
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
            conn = SMBClient._connect()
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
            conn = SMBClient._connect()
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

class SMBClient:
    """
    Main SMB client class that contains all subclasses for different data types and documents.
    """
    # Assign the independent classes as class variables
    CustomerSubFamily = _CustomerSubFamily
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

    @classmethod
    def _get_latest_timestamped_file(cls, base_filename):
        """Finds the latest timestamped version of a file"""
        conn = None
        try:
            conn = cls._connect()
            share = cls._get_smb_config()['share']
            
            # Get all files that match the pattern
            files = conn.listPath(share, '/')
            matching_files = [f.filename for f in files 
                            if f.filename.startswith(base_filename) and f.filename.endswith('.csv')]
            
            if not matching_files:
                return None
                
            # Extract timestamps and find the latest one
            latest_file = max(matching_files, key=lambda x: cls._extract_timestamp(x))
            return latest_file
        except Exception as e:
            raise RuntimeError(f"Failed to find latest file: {str(e)}")
        finally:
            if conn:
                conn.close()

    @classmethod
    def _extract_timestamp(cls, filename):
        """Extracts timestamp from filename in format filename_YYYYMMDD_HHMMSS.csv"""
        try:
            # Remove base filename and extension
            timestamp_str = filename.split('_')[-2] + '_' + filename.split('_')[-1].split('.')[0]
            return datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
        except:
            return datetime.min  # Return minimal datetime if parsing fails

    @classmethod
    def _generate_timestamped_filename(cls, base_filename):
        """Generates filename with current timestamp"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{base_filename}_{timestamp}.csv"

    # Core SMB Operations
    @classmethod
    def _create_csv(cls, base_filename):
        logger.info(f"Inside _create_csv method: Creating CSV file with base filename: {base_filename}")
        """Creates empty CSV file on SMB share with current timestamp"""
        conn = None
        try:
            filename = cls._generate_timestamped_filename(base_filename)
            conn = cls._connect()
            conn.storeFile(cls._get_smb_config()['share'], filename, BytesIO(b''))
            return filename
        except Exception as e:
            raise RuntimeError(f"Failed to create CSV: {str(e)}")
        finally:
            if conn:
                conn.close()

    @classmethod
    def _read_csv(cls, base_filename):
        """Reads latest CSV from SMB into DataFrame"""
        conn = None
        try:
            filename = cls._get_latest_timestamped_file(base_filename)
            if not filename:
                raise FileNotFoundError(f"No files found matching pattern: {base_filename}_*.csv")
                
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
    def _store_csv(cls, df, base_filename):
        """
        Stores DataFrame to CSV on SMB by OVERWRITING the latest version.
        Only creates a new file if no existing version is found.
        """
        conn = None
        try:
            # Find the latest existing file
            filename = cls._get_latest_timestamped_file(base_filename)
            
            # If no existing file, create a new timestamped one
            if not filename:
                raise FileNotFoundError(f"No files found matching pattern: {base_filename}_*.csv")
            
            conn = cls._connect()
            buffer = BytesIO()
            df.to_csv(buffer, index=False)
            buffer.seek(0)
            conn.storeFile(cls._get_smb_config()['share'], filename, buffer)
            return filename
        except Exception as e:
            raise RuntimeError(f"Failed to store CSV: {str(e)}")
        finally:
            if conn:
                conn.close()