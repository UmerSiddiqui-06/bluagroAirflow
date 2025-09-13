import pandas as pd
from io import StringIO
import smbclient
from app.core.erp_database_client import ERPDatabaseClient
from datetime import datetime
from typing import Optional, Dict, List, Any
from app.utils.logger import logger
from airflow.configuration import conf
import os
# Initialize SMB connection once
def initialize_smb():
    """Initialize SMB connection with environment variables."""
    server = os.getenv("SMB_SERVER", "")
    username = os.getenv("SMB_USERNAME", "")
    password = os.getenv("SMB_PASSWORD", "")
    port_str = os.getenv("SMB_PORT", "")
    port = int(port_str) if port_str else None

    if not server or not username:
        raise RuntimeError("SMB configuration missing (SMB_SERVER/SMB_USERNAME).")
    
    smbclient.register_session(
        server=server,
        username=username,
        password=password,
        port=port
    )


class _SMBBase:
    """Base class for SMB data handlers"""
    
    CSV_KEYS = []
    DB_KEYS = []
    DB_KEYS_TO_CSV_KEYS = {}
    CSV_FILE = ''
    SHARE = ''
    
    # In-memory storage
    _data = None
    _initialized = False

    @classmethod
    def _ensure_initialized(cls):
        """Initialize in-memory storage if not already done"""
        if not cls._initialized:
            try:
                cls._data = pd.DataFrame(columns=cls.DB_KEYS)
                logger.info(f"Created new in-memory storage for {cls.CSV_FILE}")
            except Exception as e:
                logger.error(f"Failed to initialize {cls.CSV_FILE}: {e}")
                raise
            cls._initialized = True

    @classmethod
    def _store_csv(cls, df: pd.DataFrame) -> str:
        """Store DataFrame to SMB with CSV key conversion and boolean handling"""
        initialize_smb()
        server = os.getenv('SMB_SERVER', '')
        share = cls.SHARE or os.getenv('SMB_SHARE', '')

        filename = SMBClient._generate_timestamped_filename(cls.CSV_FILE)

        # Create a new DataFrame with CSV keys as columns
        csv_df = pd.DataFrame(columns=cls.CSV_KEYS)
        
        # Map data from DB keys to CSV keys
        for db_key, csv_key in cls.DB_KEYS_TO_CSV_KEYS.items():
            if db_key in df.columns:
                csv_df[csv_key] = df[db_key]
            else:
                csv_df[csv_key] = None
        
        # Fill any remaining CSV columns that weren't mapped with None
        for csv_key in cls.CSV_KEYS:
            if csv_key not in csv_df.columns:
                csv_df[csv_key] = None

        # Convert boolean columns to "VRAI"/"FAUX"
        if hasattr(cls, "BOOLEAN_KEYS") and cls.BOOLEAN_KEYS:
            for bool_key in cls.BOOLEAN_KEYS:
                csv_key = cls.DB_KEYS_TO_CSV_KEYS.get(bool_key)
                if csv_key and csv_key in csv_df.columns:
                    csv_df[csv_key] = csv_df[csv_key].apply(lambda x: "VRAI" if x in [True, "True", "true", 1] else "FAUX")

        # Write CSV to string
        s = StringIO()
        csv_df.to_csv(
            s,
            sep=";",
            quotechar='"',
            index=False,
            lineterminator="\r\n"
        )
        data = s.getvalue()

        # Write to SMB
        remote_path = rf"\\{server}\{share}\{filename}"
        with smbclient.open_file(remote_path, mode="w", encoding="utf-8") as remote_file:
            remote_file.write(data)

        return filename

    @classmethod
    def flush(cls):
        """Write in-memory data to SMB"""
        if cls._initialized and not cls._data.empty:
            try:
                cls._store_csv(cls._data)
                logger.info(f"Successfully flushed {len(cls._data)} records to {cls.CSV_FILE}")
            except Exception as e:
                logger.error(f"Failed to flush data to {cls.CSV_FILE}: {e}")
                raise

class _Contact(_SMBBase):
    CSV_KEYS = [
        "Code (contact)", "Civilité (contact)", "Nom", "Prénom",
        "Fonction", "Service/Bureau", "Téléphone fixe", "Fax",
        "Téléphone portable", "E-mail", "Adresse 1 (principale)", "Adresse 2 (principale)",
        "Adresse 3 (principale)", "Adresse 4 (principale)", "Code postal (principale)", "Ville (principale)",
        "Département (principale)", "Code Pays (principale)", "NPAI (principale)", "Site Web (principale)",
        "Contact web", "Principal de relance", "Type de contact", "Code tiers",
        "Nom du tiers"
    ]
    DB_KEYS = [
        "Id", "ContactFields_Civility", "ContactFields_Name",
        "ContactFields_FirstName",  "ContactFields_Email",
        "ContactFields_CellPhone","ContactFields_Phone", "IsMainDelivery",
        "AddressFields_Address1", "AddressFields_Address2", "AddressFields_Address3",
        "AddressFields_Address4", "AddressFields_ZipCode", "AddressFields_City",
        "AddressFields_State", "AddressFields_CountryIsoCode"
    ]
    DB_KEYS_TO_CSV_KEYS = {
        "Id": "Code (contact)",
        "ContactFields_Civility": "Civilité (contact)",
        "ContactFields_Name": "Nom",
        "ContactFields_FirstName": "Prénom",
        "ContactFields_Email": "E-mail",
        "ContactFields_CellPhone": "Téléphone portable",
        "ContactFields_Phone": "Téléphone fixe",
        "IsMainDelivery": "Principal de relance",
        "AddressFields_Address1": "Adresse 1 (principale)",
        "AddressFields_Address2": "Adresse 2 (principale)",
        "AddressFields_Address3": "Adresse 3 (principale)",
        "AddressFields_Address4": "Adresse 4 (principale)",
        "AddressFields_ZipCode": "Code postal (principale)",
        "AddressFields_City": "Ville (principale)",
        "AddressFields_State": "Département (principale)",
        "AddressFields_CountryIsoCode": "Code Pays (principale)"
    }
    BOOLEAN_KEYS = ["IsMainDelivery"]
    CSV_FILE = os.getenv('SMB_CONTACT_CSV', 'contact.csv')
    SHARE = os.getenv('SMB_CONTACT_SHARE', '')

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> str:
        try:
            """Sync an entry and return the operation result"""
            cls._ensure_initialized()
            
            # Convert entry Id to string for comparison
            entry_id_str = str(entry["Id"])
            

            existing_record = ERPDatabaseClient.Contact.get_by_id(entry["Id"])
            if existing_record:
                # Convert all values to string for consistent comparison
                existing_record = {k: str(v) if v is not None else None for k, v in existing_record.items()}

            result = "Skipped"
            if not existing_record:
                logger.info(f"Contact {entry_id_str} not found, creating new record")
                # Convert all entry values to string for storage
                synced_record = {key: str(entry.get(key)) if entry.get(key) is not None else None for key in cls.DB_KEYS}
                result = "Created"
            else:
                logger.info(f"Contact {entry_id_str} found, checking for updates")
                is_modified = False
                # Convert entry values to string for consistent comparison
                entry_str = {k: str(v) if v is not None else None for k, v in entry.items()}
                
                for field in cls.DB_KEYS:
                    if field in entry_str and entry_str[field] is not None:
                        csv_value = existing_record.get(field)
                        entry_value = entry_str[field]
                        
                        # Handle None values and string comparison
                        if csv_value != entry_value:
                            logger.info(f"Data difference found for field {field} - erp value:{csv_value} vs magento value:{entry_value}")
                            is_modified = True
                
                if not is_modified:
                    return result
                
                result = "Updated"
                synced_record = {
                    key: entry_str.get(key) if entry_str.get(key) is not None else existing_record.get(key)
                    for key in cls.DB_KEYS
                }

            # Update in-memory data
            # Add new/updated record
            cls._data = pd.concat([cls._data, pd.DataFrame([synced_record])], ignore_index=True)
            
            return result
        except Exception as e:
            logger.error(f"Failed to sync contact Id {entry.get('Id', 'UNKNOWN')}: {e}")
            raise

class _ThirdReference(_SMBBase):
    CSV_KEYS = [
        "Référence",
        "Code barre",
        "Code article",
        "Code tiers",
        "Type",
        "Libellé référence tiers"
    ]

    DB_KEYS = ["ThirdId", "ItemId", "Reference"]
    DB_KEYS_TO_CSV_KEYS = {
        "Reference": "Référence",
        "ItemId": "Code article",
        "ThirdId": "Code tiers"
    }
    CSV_FILE = os.getenv('SMB_THIRDREFERENCE_CSV', 'third_reference.csv')
    SHARE = os.getenv('SMB_THIRDREFERENCE_SHARE', '')

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> str:
        try:
            """Sync an entry and return the operation result"""
            cls._ensure_initialized()
            
            
            # Check if it exists in ERP database
            existing_record = ERPDatabaseClient.ThirdReference.get_by_item_id_and_third_id(
                entry["ItemId"], entry["ThirdId"]
            )
            if existing_record:
                existing_record = existing_record.copy()
                # Convert all values to string for consistent comparison
                existing_record = {k: str(v) if v is not None else None for k, v in existing_record.items()}

            result = "Skipped"
            if not existing_record:
                # Convert all entry values to string for storage
                synced_record = {key: str(entry.get(key)) if entry.get(key) is not None else None for key in cls.DB_KEYS}
                result = "Created"
            else:
                is_modified = False
                # Convert entry values to string for consistent comparison
                entry_str = {k: str(v) if v is not None else None for k, v in entry.items()}
                
                for field in cls.DB_KEYS:
                    if field in entry_str and entry_str[field] is not None:
                        csv_value = existing_record.get(field)
                        entry_value = entry_str[field]
                        
                        # Handle None values and string comparison
                        if csv_value != entry_value:
                            logger.info(f"Data difference found for field {field} - erp value:{csv_value} vs magento value:{entry_value}")
                            is_modified = True
                
                if not is_modified:
                    return result
                
                result = "Updated"
                synced_record = {
                    key: entry_str.get(key) if entry_str.get(key) is not None else existing_record.get(key)
                    for key in cls.DB_KEYS
                }

            # Update in-memory data
            # Add new/updated record
            cls._data = pd.concat([cls._data, pd.DataFrame([synced_record])], ignore_index=True)
            
            return result
        except Exception as e:
            logger.error(f"Failed to sync third reference (ThirdId: {entry.get('ThirdId', 'UNKNOWN')}, ItemId: {entry.get('ItemId', 'UNKNOWN')}): {e}")
            raise

class _Address(_SMBBase):
    CSV_KEYS = [
        "Code (tiers)", "Nom du tiers", "Identifiant de l'adresse", "Adresse 1", "Adresse 2",
        "Adresse 3", "Adresse 4", "Ville", "Code postal", "Département", "NPAI",
        "Code Pays", "Site Web", "Nom de l'adresse", "Type livraison", "Type facturation",
        "Principale de livraison", "Principale de facturation", "Principale de relance"
    ]
    
    DB_KEYS = [
        "Id", "AddressFields_Address1", "AddressFields_Address2", "AddressFields_Address3",
        "AddressFields_Address4", "AddressFields_ZipCode", "AddressFields_City",
        "AddressFields_State", "AddressFields_CountryIsoCode","IsMainDelivery"
    ]
    
    DB_KEYS_TO_CSV_KEYS = {
        "Id": "Identifiant de l'adresse",
        "AddressFields_Address1": "Adresse 1",
        "AddressFields_Address2": "Adresse 2",
        "AddressFields_Address3": "Adresse 3",
        "AddressFields_Address4": "Adresse 4",
        "AddressFields_ZipCode": "Code postal",
        "AddressFields_City": "Ville",
        "AddressFields_State": "Département",
        "AddressFields_CountryIsoCode": "Code Pays",
        "IsMainDelivery": "Principale de livraison"
    }
    
    CSV_FILE = os.getenv('SMB_ADDRESS_CSV', 'address.csv')
    SHARE = os.getenv('SMB_ADDRESS_SHARE', '')

    @classmethod
    def sync(cls, entry: Dict[str, Any]) -> str:
        try:
            """Sync an entry and return the operation result"""
            cls._ensure_initialized()
            
            # Convert entry Id to string for comparison
            entry_id_str = str(entry["Id"])
            
            existing_record = ERPDatabaseClient.Address.get_by_id(entry["Id"])
            if existing_record:
                # Convert all values to string for consistent comparison
                existing_record = {k: str(v) if v is not None else None for k, v in existing_record.items()}

            result = "Skipped"
            if not existing_record:
                logger.info(f"Address {entry_id_str} not found, creating new record")
                # Convert all entry values to string for storage
                synced_record = {key: str(entry.get(key)) if entry.get(key) is not None else None for key in cls.DB_KEYS}
                result = "Created"
            else:
                logger.info(f"Address {entry_id_str} found, checking for updates")
                is_modified = False
                # Convert entry values to string for consistent comparison
                entry_str = {k: str(v) if v is not None else None for k, v in entry.items()}
                
                for field in cls.DB_KEYS:
                    if field in entry_str and entry_str[field] is not None:
                        csv_value = existing_record.get(field)
                        entry_value = entry_str[field]
                        
                        # Handle None values and string comparison
                        if csv_value != entry_value:
                            logger.info(f"Data difference found for field {field} - erp value:{csv_value} vs magento value:{entry_value}")
                            is_modified = True
                
                if not is_modified:
                    return result
                
                result = "Updated"
                synced_record = {
                    key: entry_str.get(key) if entry_str.get(key) is not None else existing_record.get(key)
                    for key in cls.DB_KEYS
                }

            # Update in-memory data
            # Add new/updated record
            cls._data = pd.concat([cls._data, pd.DataFrame([synced_record])], ignore_index=True)
            
            return result
        except Exception as e:
            logger.error(f"Failed to sync address Id {entry.get('Id', 'UNKNOWN')}: {e}")
            raise

class SMBClient:
    Contact = _Contact
    Address = _Address
    ThirdReference = _ThirdReference

    @staticmethod
    def _generate_timestamped_filename(base_filename: str) -> str:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        return f"{timestamp}-{base_filename}.csv"

    @classmethod
    def flush_all(cls):
        """Flush all in-memory data to SMB"""
        cls.Contact.flush()
        cls.ThirdReference.flush()
        cls.Address.flush()
        logger.info("All data flushed to SMB")