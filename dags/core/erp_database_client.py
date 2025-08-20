import os
from functools import lru_cache
from threading import Lock
import contextlib
import logging
from typing import Optional, List, Dict, Any, Union, Iterator
from utils.logger import logger

# Import Airflow MySQL Hook
from airflow.providers.mysql.hooks.mysql import MySqlHook

# ---------- MySQL Connection Management ----------
class MySQLConnectionManager:
    _lock = Lock()
    _connection_params = None

    @classmethod
    def _get_connection_params(cls) -> Dict[str, Any]:
        """Get MySQL connection parameters from environment variables."""
        with cls._lock:
            if cls._connection_params is None:
                cls._connection_params = {
                    'host': os.getenv("DB_SERVER"),
                    'port': int(os.getenv("DB_PORT", "3306")),
                    'database': os.getenv("DB_NAME"),
                    'user': os.getenv("DB_USER"),
                    'password': os.getenv("DB_PASSWORD"),
                    'conn_id': os.getenv("DB_CONN_ID", "mysql_default")
                }
                
                # Validate required parameters
                missing = []
                for key in ['host', 'database', 'user', 'password']:
                    if not cls._connection_params[key]:
                        missing.append(f"DB_{key.upper()}")
                
                if missing:
                    raise ValueError(f"Missing required DB environment variables: {', '.join(missing)}")
            
            return cls._connection_params

    @classmethod
    def create_thread_hook(cls) -> MySqlHook:
        """
        Create a new MySqlHook instance for the current thread.
        Each thread gets its own independent connection.
        """
        params = cls._get_connection_params()
        return MySqlHook(
            mysql_conn_id=params['conn_id'],
            host=params['host'],
            port=params['port'],
            database=params['database'],
            login=params['user'],
            password=params['password']
        )

    @classmethod
    @contextlib.contextmanager
    def connection_context(cls) -> Iterator[MySqlHook]:
        """
        Context manager for thread-safe MySQL connection handling.
        Creates a new hook for each usage.
        """
        hook = cls.create_thread_hook()
        try:
            yield hook
        finally:
            # MySqlHook connections are managed internally and closed appropriately
            pass

# ---------- Base Database Handler with Thread-local MySQL Hooks ----------
class ERPDatabaseBase:
    
    @classmethod
    def execute_query(
        cls,
        query: str,
        params: Optional[Union[tuple, dict, list]] = None,
        timeout: int = 30
    ) -> Union[List[Dict[str, Any]], int]:
        """
        Execute a SQL query and return results using thread-local MySQL hook.
        """
        # Create a new hook for this execution (thread-safe)
        hook = MySQLConnectionManager.create_thread_hook()
        
        try:
            if params:
                result = hook.get_records(query, parameters=params)
            else:
                result = hook.get_records(query)

            # For SELECT queries, convert to list of dicts
            if result and isinstance(result, list):
                conn = hook.get_conn()
                cursor = conn.cursor()
                try:
                    if params:
                        cursor.execute(query, params)
                    else:
                        cursor.execute(query)
                    
                    if cursor.description:  # SELECT query
                        columns = [col[0] for col in cursor.description]
                        return [dict(zip(columns, row)) for row in result]
                finally:
                    cursor.close()
            else:
                # For non-SELECT queries, return rowcount
                conn = hook.get_conn()
                cursor = conn.cursor()
                try:
                    if params:
                        cursor.execute(query, params)
                    else:
                        cursor.execute(query)
                    
                    conn.commit()
                    return cursor.rowcount
                finally:
                    cursor.close()
                    
        except Exception as e:
            # Rollback if there's an active transaction
            try:
                conn = hook.get_conn()
                conn.rollback()
            except:
                pass
            raise RuntimeError(f"Query failed: {query[:100]}... Error: {str(e)}")
        
        return []  # Default return for SELECT with no results

# ---------- Customer ----------
class Customer(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime: Optional[str] = None) -> List[Dict[str, Any]]:
        if since_datetime:
            query = "SELECT * FROM Customer WHERE sysModifiedDate > %s"
            try:
                return cls.execute_query(query, (since_datetime,)) or []
            except Exception as e:
                logger.error(f"Failed to fetch customers: {str(e)}")
                return []
        
        try:
            return cls.execute_query("SELECT * FROM Customer") or []
        except Exception as e:
            logger.error(f"Failed to fetch customers: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=1024)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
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
                return cls.execute_query(query, (since_datetime,)) or []
            except Exception as e:
                logger.error(f"Failed to fetch CustomerSubFamily: {str(e)}")
                return []
        
        try:
            return cls.execute_query(query) or []
        except Exception as e:
            logger.error(f"Failed to fetch CustomerSubFamily: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=512)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
        if id is None:
            return None
        query = "SELECT * FROM CustomerSubFamily WHERE Id = %s"
        try:
            rows = cls.execute_query(query, (id,))
            return rows[0] if rows else None
        except Exception as e:
            logger.error(f"Failed to fetch CustomerSubFamily by ID {id}: {str(e)}")
            return None

# ---------- Contact ----------
class Contact(ERPDatabaseBase):
    @classmethod
    def get_all(
        cls,
        since_datetime: Optional[str] = None,
        is_web_contact: Optional[bool] = None
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM Contact"
        params = []

        conditions = []
        if since_datetime:
            conditions.append("sysModifiedDate > %s")
            params.append(since_datetime)
        if is_web_contact is not None:
            conditions.append("IsWebContact = %s")
            params.append(is_web_contact)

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

# ---------- Central Client Wrapper ----------
class ERPDatabaseClient:
    Customer = Customer
    Contact = Contact
    CustomerSubFamily = CustomerSubFamily
    ThirdReference = ThirdReference

    @staticmethod
    def test_connection() -> bool:
        """Test database connection"""
        try:
            hook = MySQLConnectionManager.create_thread_hook()
            result = hook.get_records("SELECT 1")
            return bool(result and result[0][0] == 1)
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            return False
