import os
from airflow.configuration import conf
from functools import lru_cache
from threading import Lock
import contextlib
import logging
from typing import Optional, List, Dict, Any, Union, Iterator
from app.utils.logger import logger

# Import Airflow MSSQL Hook instead of MySQL Hook
from airflow.providers.microsoft.mssql.hooks.mssql import MsSqlHook

# ---------- MSSQL Connection Management ----------
class MSSQLConnectionManager:
    _lock = Lock()
    _conn_id = None

    @classmethod
    def _get_connection_id(cls) -> str:
        """Get MSSQL connection ID from environment variable."""
        with cls._lock:
            if cls._conn_id is None:
                cls._conn_id = os.getenv("DB_CONN_ID")
                
                if not cls._conn_id:
                    raise ValueError("Missing required DB_CONN_ID environment variable")
            
            return cls._conn_id

    @classmethod
    def create_thread_hook(cls) -> MsSqlHook:
        """
        Create a new MsSqlHook instance for the current thread.
        Each thread gets its own independent connection using the Airflow connection ID.
        """
        conn_id = cls._get_connection_id()
        return MsSqlHook(mssql_conn_id=conn_id)

# ---------- Base Database Handler with Thread-local MSSQL Hooks ----------
class ERPDatabaseBase:
    
    @classmethod
    def execute_query(
        cls,
        query: str,
        params: Optional[Union[tuple, dict, list]] = None,
        timeout: int = 30
    ) -> Union[List[Dict[str, Any]], int]:
        """
        Execute a SQL query and return results using thread-local MSSQL hook.
        """
        # Create a new hook for this execution (thread-safe)
        hook = MSSQLConnectionManager.create_thread_hook()
        
        try:
            # For MSSQL, we need to handle the connection differently
            conn = hook.get_conn()
            cursor = conn.cursor()
            
            try:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                # Check if this is a SELECT query (has result set)
                if cursor.description:
                    # For SELECT queries, convert to list of dicts
                    columns = [col[0] for col in cursor.description]
                    result = cursor.fetchall()
                    return [dict(zip(columns, row)) for row in result]
                else:
                    # For non-SELECT queries, return rowcount
                    conn.commit()
                    return cursor.rowcount
                    
            finally:
                cursor.close()
                    
        except Exception as e:
            # Rollback if there's an active transaction
            try:
                conn.rollback()
            except:
                pass
            raise RuntimeError(f"Query failed: {query[:100]}... Error: {str(e)}")
        
        return []  # Default return for SELECT with no results

# ---------- Customer ----------
class Customer(ERPDatabaseBase):
    @classmethod
    def get_all(
        cls,
        since_datetime: Optional[str] = None,
        xx_company_magento: Optional[str] = None,
        active_state: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all customers optionally filtered by modification date,
        Magento company id, and active state.
        
        Args:
            since_datetime: Only return customers modified after this datetime
            xx_company_magento: Filter by Magento company id
            active_state: Filter by ActiveState flag (e.g., 1 = active, 0 = inactive)
            
        Returns:
            List of customer records
        """
        query = "SELECT * FROM Customer"
        conditions = []
        params = []

        if since_datetime:
            conditions.append("sysModifiedDate > %s")
            params.append(since_datetime)

        if xx_company_magento:
            conditions.append("xx_company_magento = %s")
            params.append(xx_company_magento)

        if active_state is not None:
            conditions.append("ActiveState = %s")
            params.append(active_state)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        try:
            return cls.execute_query(query, tuple(params)) or []
        except Exception as e:
            logger.error(f"Failed to fetch customers: {str(e)}")
            return []


    @classmethod
    @lru_cache(maxsize=1024)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
        """
        Get customer by ID with caching.
        
        Args:
            id: Customer ID
            
        Returns:
            Customer record if found, None otherwise
        """
        if id is None:
            return None
        query = "SELECT * FROM Customer WHERE Id = %s"
        try:
            rows = cls.execute_query(query, (id,))
            return rows[0] if rows else None
        except Exception as e:
            logger.error(f"Failed to fetch customer by ID {id}: {str(e)}")
            return None

# ---------- CustomerSubFamily ----------
class CustomerSubFamily(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "SELECT * FROM CustomerSubFamily"
        if since_datetime:
            query += " WHERE sysModifiedDate > %s"
        try:
            return cls.execute_query(query, (since_datetime,) if since_datetime else None) or []
        except Exception as e:
            logger.error(f"Failed to fetch CustomerSubFamily: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=512)
    def get_by_id(cls, id:str ) -> Optional[Dict[str, Any]]:
        if id is None:
            return None
        query = "SELECT * FROM CustomerSubFamily WHERE Id = %s"
        try:
            rows = cls.execute_query(query, (id,))
            return rows[0] if rows else None
        except Exception as e:
            logger.error(f"Failed to fetch CustomerSubFamily by ID {id}: {str(e)}")
            return None

    @classmethod
    @lru_cache(maxsize=512)
    def get_by_caption(cls, caption: str) -> List[Dict[str, Any]]:
        if caption is None:
            return []
        query = "SELECT * FROM CustomerSubFamily WHERE Caption = %s"
        try:
            return cls.execute_query(query, (caption,)) or []
        except Exception as e:
            logger.error(f"Failed to fetch CustomerSubFamily: {str(e)}")
            return []

    @classmethod
    def get_by_ids(cls, ids: List[str], since_datetime: Optional[str] = None) -> List[Dict[str, Any]]:
        if not ids:
            return []
        
        # Convert list to tuple for SQL parameter and handle single item case
        if len(ids) == 1:
            query = "SELECT * FROM CustomerSubFamily WHERE Id = %s"
            params = (ids[0],)
        else:
            placeholders = ','.join(['%s'] * len(ids))
            query = f"SELECT * FROM CustomerSubFamily WHERE Id IN ({placeholders})"
            params = tuple(ids)
        
        if since_datetime:
            query += " AND sysModifiedDate > %s"
            params += (since_datetime,)
        
        try:
            return cls.execute_query(query, params) or []
        except Exception as e:
            logger.error(f"Failed to fetch CustomerSubFamily by IDs {ids}: {str(e)}")
            return []

# ---------- Contact ----------
class Contact(ERPDatabaseBase):
    @classmethod
    def get_all(
        cls,
        since_datetime: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM Contact"
        params = []

        conditions = []
        if since_datetime:
            conditions.append("sysModifiedDate > %s")
            params.append(since_datetime)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        try:
            return cls.execute_query(query, tuple(params)) or []
        except Exception as e:
            logger.error(f"Failed to fetch contacts: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_id(cls, contact_id: int) -> Optional[Dict[str, Any]]:
        if contact_id is None:
            return None        
        query = "SELECT * FROM Contact WHERE Id = %s"
        try:   
            rows = cls.execute_query(query, (contact_id,))
            return None if not rows else rows[0]
        except Exception as e:
            logger.error(f"Failed to fetch contact by ID {contact_id}: {str(e)}")
            return None

    @classmethod
    def get_by_customer(cls, customer_id: int) -> List[Dict[str, Any]]:
        if customer_id is None:
            return []
        query = "SELECT * FROM Contact WHERE AssociatedCustomerId = %s"
        try:
            return cls.execute_query(query, (customer_id,)) or []
        except Exception as e:
            logger.error(f"Failed to fetch contacts for customer {customer_id}: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=1024)
    def get_main_by_customer(
        cls,
        customer_id: int,
        contact_type: str
    ) -> Optional[Dict[str, Any]]:

        if customer_id is None or contact_type not in {"delivery", "invoicing"}:
            return None
        if contact_type == "delivery":
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = %s AND IsMainDelivery = 1"
        else:
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = %s AND IsMainInvoicing = 1"
        try:
            rows = cls.execute_query(query, (customer_id,))
            return rows[0] if rows else None
        except Exception as e:
            logger.error(f"Failed to fetch main {contact_type} contact for customer {customer_id}: {str(e)}")
            return None

# ---------- ThirdReference ----------
class ThirdReference(ERPDatabaseBase):
    @classmethod
    def get_all(
        cls,
        since_datetime: Optional[str] = None,
        third_type: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM ThirdReference"
        params = []

        conditions = []
        if third_type is not None:
            conditions.append("ReferenceThirdType = %s")
            params.append(third_type)
        if since_datetime is not None:
            conditions.append("sysModifiedDate > %s")
            params.append(since_datetime)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        try:
            return cls.execute_query(query, tuple(params)) or []
        except Exception as e:
            logger.error(f"Failed to fetch ThirdReference: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=1024)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
        if id is None:
            return None
        query = "SELECT * FROM ThirdReference WHERE Id = %s"
        try:
            rows = cls.execute_query(query, (id,))
            return None if not rows else rows[0]
        except Exception as e:
            logger.error(f"Failed to fetch ThirdReference by ID {id}: {str(e)}")
            return None

    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_item_id_and_third_id(
        cls,
        item_id: int,
        third_id: int
    ) -> Optional[Dict[str, Any]]:
        if not item_id or third_id is None:
            return []
        query = """
            SELECT * FROM ThirdReference
            WHERE ItemId = %s AND ThirdId = %s AND ReferenceThirdType = 1
        """
        try:
            rows = cls.execute_query(query, (item_id, third_id))
            if len(rows) == 1:
                return rows[0]
        except Exception as e:
            logger.error(f"Failed to fetch ThirdReference by ItemId {item_id} and ThirdId {third_id}: {str(e)}")
            return None
    
    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_third_id(cls, third_id: int) -> List[Dict[str, Any]]:
        if third_id is None:
            return []
        query = "SELECT * FROM ThirdReference WHERE ThirdId = %s"
        try:
            return cls.execute_query(query, (third_id,)) or []
        except Exception as e:
            logger.error(f"Failed to fetch ThirdReference by ThirdId {third_id}: {str(e)}")
            return []
class Address(ERPDatabaseBase):
    @classmethod
    def get_by_id(cls, address_id: int) -> Optional[Dict[str, Any]]:
        if address_id is None:
            return None
        query = "SELECT * FROM Address WHERE Id = %s"
        try:
            rows = cls.execute_query(query, (address_id,))
            return rows[0] if rows else None
        except Exception as e:
            logger.error(f"Failed to fetch address by ID {address_id}: {str(e)}")
            return None
    @classmethod
    def get_main_by_customer(cls, customer_id: int, address_type: str) -> Optional[Dict[str, Any]]:
        if customer_id is None or address_type not in {"delivery", "invoicing"}:
            return None
        if address_type == "delivery":
            query = "SELECT * FROM Address WHERE AssociatedCustomerId = %s AND IsMainDelivery = 1"
        else:
            query = "SELECT * FROM Address WHERE AssociatedCustomerId = %s AND IsMainInvoicing = 1"
        try:
            rows = cls.execute_query(query, (customer_id,))
            return rows[0] if rows else None
        except Exception as e:
            logger.error(f"Failed to fetch main {address_type} address for customer {customer_id}: {str(e)}")
            return None
# ---------- Central Client Wrapper ----------
class ERPDatabaseClient:
    Customer = Customer
    Contact = Contact
    CustomerSubFamily = CustomerSubFamily
    ThirdReference = ThirdReference
    Address = Address

    @staticmethod
    def test_connection() -> bool:
        """Test database connection"""
        try:
            hook = MSSQLConnectionManager.create_thread_hook()
            result = hook.get_records("SELECT 1")
            return bool(result and result[0][0] == 1)
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            return False