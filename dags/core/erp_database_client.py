import os
import pyodbc
from queue import Queue
from time import time
from functools import lru_cache
from threading import Lock
import contextlib
import logging
from typing import Optional, List, Dict, Any, Union, Iterator
from utils.logger import logger

# ---------- Connection Pool Implementation ----------
class ConnectionPool:
    _max_pool_size = int(os.getenv("DB_MAX_POOL_SIZE", "5"))
    _pool = Queue(maxsize=_max_pool_size)
    _lock = Lock()
    _initialized = False

    @classmethod
    def _create_connection(cls) -> pyodbc.Connection:
        """Create a new database connection."""
        server = os.getenv("DB_SERVER")
        port = os.getenv("DB_PORT", "1433")
        database = os.getenv("DB_NAME")
        username = os.getenv("DB_USER")
        password = os.getenv("DB_PASSWORD")
        driver = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
        timeout = int(os.getenv("DB_TIMEOUT", "30"))

        if not all([server, database, username, password]):
            missing = [var for var in ["DB_SERVER", "DB_NAME", "DB_USER", "DB_PASSWORD"] if not os.getenv(var)]
            raise ValueError(f"Missing required DB environment variables: {', '.join(missing)}")

        server_with_port = f"{server},{port}" if port and port != "1433" else server
        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={server_with_port};"
            f"DATABASE={database};"
            f"UID={username};"
            f"PWD={password};"
            f"LoginTimeout={timeout};"
            "TrustServerCertificate=yes;"
        )
        
        try:
            conn = pyodbc.connect(conn_str, timeout=timeout)
            return conn
        except pyodbc.Error as e:
            logger.error(f"Failed to create database connection: {str(e)}")
            raise

    @classmethod
    def _is_connection_valid(cls, conn: pyodbc.Connection) -> bool:
        """Check if a connection is still valid."""
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1")
                return True
        except pyodbc.Error as e:
            logger.warning(f"Connection validation failed: {str(e)}")
            return False

    @classmethod
    def initialize_pool(cls) -> None:
        """Fill the pool with the maximum number of connections."""
        with cls._lock:
            if cls._initialized:
                return
                
            for _ in range(cls._max_pool_size):
                try:
                    cls._pool.put(cls._create_connection())
                except Exception as e:
                    logger.error(f"Failed to initialize connection pool: {str(e)}")
                    raise
                    
            cls._initialized = True
            logger.info("Connection pool initialized successfully")

    @classmethod
    def get_connection(cls, timeout: int = 30) -> pyodbc.Connection:
        """
        Get a connection from the pool.
        
        Args:
            timeout: Maximum time to wait for a connection (in seconds)
            
        Returns:
            A valid database connection
            
        Raises:
            TimeoutError: If no connection becomes available within timeout
            pyodbc.Error: If there's an issue with the connection
        """
        cls.initialize_pool()  # Ensure pool is pre-filled once
        
        try:
            conn = cls._pool.get(block=True, timeout=timeout)
            
            # Verify connection is still valid
            if not cls._is_connection_valid(conn):
                logger.warning("Retrieved invalid connection, creating new one")
                conn.close()
                conn = cls._create_connection()
                
            return conn
        except Exception as e:
            logger.error(f"Failed to get connection: {str(e)}")
            raise

    @classmethod
    def return_connection(cls, conn: Optional[pyodbc.Connection]) -> None:
        """Return a connection to the pool after validating it."""
        if not conn:
            return
            
        try:
            if not cls._is_connection_valid(conn):
                logger.warning("Returning invalid connection, replacing with new one")
                conn.close()
                conn = cls._create_connection()
                
            cls._pool.put(conn)
        except Exception as e:
            logger.error(f"Error returning connection to pool: {str(e)}")
            if conn:
                conn.close()

    @classmethod
    @contextlib.contextmanager
    def connection_context(cls, timeout: int = 30) -> Iterator[pyodbc.Connection]:
        """
        Context manager for connection handling.
        
        Example:
            with ConnectionPool.connection_context() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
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
        """Close all connections in the pool."""
        logger.info("Closing all connections in the pool")
        while not cls._pool.empty():
            try:
                conn = cls._pool.get()
                conn.close()
            except Exception as e:
                logger.error(f"Error closing connection: {str(e)}")

    @classmethod
    def get_pool_status(cls) -> Dict[str, Any]:
        """Get current pool status metrics."""
        return {
            "max_size": cls._max_pool_size,
            "current_size": cls._pool.qsize(),
            "available": cls._pool.qsize(),
            "initialized": cls._initialized
        }


# ---------- Base Database Handler with Pooling ----------
class ERPDatabaseBase:
    @classmethod
    def _get_connection(cls) -> pyodbc.Connection:
        return ConnectionPool.get_connection()

    @classmethod
    def execute_query(
        cls,
        query: str,
        params: Optional[Union[tuple, dict]] = None,
        timeout: int = 30
    ) -> Union[List[Dict[str, Any]], int]:
        """
        Execute a SQL query and return results.
        
        Args:
            query: SQL query to execute
            params: Parameters for parameterized query
            timeout: Query timeout in seconds
            
        Returns:
            For SELECT: List of dictionaries representing rows
            For INSERT/UPDATE/DELETE: Number of affected rows
        """
        with ConnectionPool.connection_context(timeout) as conn:
            cursor = conn.cursor()
            
            try:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)

                if cursor.description:  # SELECT query
                    columns = [col[0] for col in cursor.description]
                    return [dict(zip(columns, row)) for row in cursor.fetchall()]
                else:  # INSERT/UPDATE/DELETE
                    conn.commit()
                    return cursor.rowcount
                    
            except pyodbc.Error as e:
                logger.error(f"Query failed: {query[:100]}... Error: {str(e)}")
                conn.rollback()
                raise
            finally:
                cursor.close()


# ---------- Customer ----------
class Customer(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get all customers optionally filtered by modification date.
        
        Args:
            since_datetime: Only return customers modified after this datetime
            
        Returns:
            List of customer records
        """
        if since_datetime:
            query = "SELECT * FROM Customer WHERE sysModifiedDate > ?"
            try:
                return cls.execute_query(query, (since_datetime,)) or []
            except pyodbc.Error as e:
                logger.error(f"Failed to fetch customers: {str(e)}")
                return []
        try:
            return cls.execute_query("SELECT * FROM Customer") or []
        except pyodbc.Error as e:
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
        query = "SELECT * FROM Customer WHERE Id = ?"
        try:
            rows = cls.execute_query(query, (id,))
            return rows[0] if rows else None
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch customer by ID {id}: {str(e)}")
            return None


# ---------- CustomerSubFamily ----------
class CustomerSubFamily(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "SELECT * FROM CustomerSubFamily"
        if since_datetime:
            query += " WHERE sysModifiedDate > ?"
            try: 
                return cls.execute_query(query, (since_datetime,)) or []
            except pyodbc.Error as e:
                logger.error(f"Failed to fetch CustomerSubFamily: {str(e)}")
        try:
            return cls.execute_query(query) or []
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch CustomerSubFamily: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=512)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
        if id is None:
            return None
        query = "SELECT * FROM CustomerSubFamily WHERE Id = ?"
        try:
            rows = cls.execute_query(query, (id,))
            return rows[0] if rows else None
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch CustomerSubFamily by ID {id}: {str(e)}")
            return None

    @classmethod
    @lru_cache(maxsize=512)
    def get_by_caption(cls, caption: str) -> List[Dict[str, Any]]:
        if caption is None:
            return []
        query = "SELECT * FROM CustomerSubFamily WHERE Caption = ?"
        try:
            return cls.execute_query(query, (caption,)) or []
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch CustomerSubFamily: {str(e)}")
            return []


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
            conditions.append("sysModifiedDate > ?")
            params.append(since_datetime)
        if is_web_contact is not None:
            conditions.append("IsWebContact = ?")
            params.append(is_web_contact)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        try:
            return cls.execute_query(query, tuple(params)) or []
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch contacts: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_id(cls, contact_id: int) -> Optional[Dict[str, Any]]:
        if contact_id is None:
            return None        
        query = "SELECT * FROM Contact WHERE Id = ?"
        try:   
            rows = cls.execute_query(query, (contact_id,))
            return None if not rows else rows[0]
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch contact by ID {contact_id}: {str(e)}")
            return None

    @classmethod
    def get_by_customer(cls, customer_id: int) -> List[Dict[str, Any]]:
        if customer_id is None:
            return []
        query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ?"
        try:
            return cls.execute_query(query, (customer_id,)) or []
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch contacts for customer {customer_id}: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=1024)
    def get_main_by_customer(
        cls,
        customer_id: int,
        contact_type: str
    ) -> Optional[Dict[str, Any]]:
        logging=False
        if customer_id == '00000000-0000-0000-0000-000000000012':
            logging=True
        logger.debug(f"Fetching main contact for customer {customer_id} with type {contact_type}") if logging else None
        if customer_id is None or contact_type not in {"delivery", "invoicing"}:
            return None
        logger.debug(f"Fetching main contact for customer {customer_id} with type {contact_type}") if logging else None
        if contact_type == "delivery":
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainDelivery = 1"
        else:
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainInvoicing = 1"
        logger.debug(f"Executing query: {query}") if logging else None
        rows = cls.execute_query(query, (customer_id,))
        logger.debug(f"Query returned {len(rows)} rows") if logging else None
        return rows[0] if rows else None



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
            conditions.append("ReferenceThirdType = ?")
            params.append(third_type)
        if since_datetime is not None:
            conditions.append("sysModifiedDate > ?")
            params.append(since_datetime)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        try:
            return cls.execute_query(query, tuple(params)) or []
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch ThirdReference: {str(e)}")
            return []

    @classmethod
    @lru_cache(maxsize=1024)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
        if id is None:
            return None
        query = "SELECT * FROM ThirdReference WHERE Id = ?"
        try:
            rows = cls.execute_query(query, (id,))
            return None if not rows else rows[0]
        except pyodbc.Error as e:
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
            WHERE ItemId = ? AND ThirdId = ? AND ReferenceThirdType = 1
        """
        try:
            rows = cls.execute_query(query, (item_id, third_id))
            if len(rows) == 1:
                return rows[0]
        except pyodbc.Error as e:
            logger.error(f"Failed to fetch ThirdReference by ItemId {item_id} and ThirdId {third_id}: {str(e)}")
            return None

# ---------- Central Client Wrapper ----------
class ERPDatabaseClient:
    Customer = Customer
    Contact = Contact
    Address = Address
    CustomerSubFamily = CustomerSubFamily
    ThirdReference = ThirdReference

    @staticmethod
    def close_all_connections() -> None:
        """Close all connections in the connection pool."""
        ConnectionPool.close_all()

# Register cleanup on program exit
import atexit
atexit.register(ERPDatabaseClient.close_all_connections)