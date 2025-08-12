import os
import pyodbc
from time import time
from typing import Optional, List, Dict, Union, Any
from functools import lru_cache
from utils.logger import logger
from threading import Lock
from dataclasses import dataclass
from datetime import datetime

# ---------- Connection Pool Implementation ----------
class ConnectionPool:
    _pool = []
    _max_pool_size = int(os.getenv("DB_MAX_POOL_SIZE", "5"))
    _lock = Lock()
    
    @classmethod
    def _create_connection(cls) -> pyodbc.Connection:
        """Create a new database connection with improved error handling."""
        server = os.getenv("DB_SERVER")
        port = os.getenv("DB_PORT", "1433")
        database = os.getenv("DB_NAME")
        username = os.getenv("DB_USER")
        password = os.getenv("DB_PASSWORD")
        driver = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
        timeout = int(os.getenv("DB_TIMEOUT", "30"))

        if not all([server, database, username, password]):
            missing = [var for var in ["DB_SERVER", "DB_NAME", "DB_USER", "DB_PASSWORD"] 
                      if not os.getenv(var)]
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
            "ApplicationIntent=ReadOnly;"
        )

        start_time = time()
        try:
            return pyodbc.connect(conn_str, timeout=timeout)
        except pyodbc.OperationalError as e:
            error_msg = (f"Connection failed after {time()-start_time:.2f}s. "
                       f"Server: {server_with_port}, Database: {database}. "
                       f"Error: {str(e)}")
            logger.error(error_msg)
            raise ConnectionError(error_msg) from e
        except pyodbc.Error as e:
            logger.error(f"Database error: {str(e)}")
            raise ConnectionError(f"Database connection error: {str(e)}") from e

    @classmethod
    def get_connection(cls) -> pyodbc.Connection:
        """Get a connection from the pool or create a new one."""
        with cls._lock:
            if cls._pool:
                return cls._pool.pop()
            return cls._create_connection()

    @classmethod
    def return_connection(cls, conn: pyodbc.Connection) -> None:
        """Return a connection to the pool."""
        with cls._lock:
            if len(cls._pool) < cls._max_pool_size:
                cls._pool.append(conn)
            else:
                conn.close()

    @classmethod
    def close_all(cls) -> None:
        """Close all connections in the pool."""
        with cls._lock:
            for conn in cls._pool:
                try:
                    conn.close()
                except Exception as e:
                    logger.error(f"Error closing connection: {str(e)}")
            cls._pool = []

# ---------- Base Database Handler with Pooling ----------
class ERPDatabaseBase:
    @classmethod
    def _get_connection(cls) -> pyodbc.Connection:
        """Get a connection from the pool with context manager support."""
        return ConnectionPool.get_connection()

    @classmethod
    def execute_query(
        cls, 
        query: str, 
        params: Optional[Union[tuple, dict]] = None,
        fetch: bool = True
    ) -> Union[List[Dict[str, Any]], int]:
        """
        Execute a SQL query with parameters and return results.
        
        Args:
            query: SQL query to execute
            params: Parameters for the query (tuple or dict)
            fetch: Whether to fetch results (True for SELECT, False for INSERT/UPDATE/DELETE)
            
        Returns:
            List of dictionaries for SELECT queries, rowcount for others
            
        Raises:
            DatabaseError: If there's an error executing the query
        """
        conn = None
        try:
            conn = cls._get_connection()
            cursor = conn.cursor()
            
            start_time = time()
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
                
            logger.debug(f"Query executed in {(time()-start_time)*1000:.2f}ms: {query[:100]}...")
            
            if fetch and cursor.description:
                columns = [col[0] for col in cursor.description]
                results = [dict(zip(columns, row)) for row in cursor.fetchall()]
                return results
            else:
                conn.commit()
                return cursor.rowcount
                
        except pyodbc.Error as e:
            logger.error(f"Query failed: {query[:200]}. Error: {str(e)}")
            if conn:
                conn.rollback()
            raise DatabaseError(f"Database query error: {str(e)}") from e
        finally:
            if conn:
                ConnectionPool.return_connection(conn)

# ---------- Custom Exceptions ----------
class DatabaseError(Exception):
    """Base exception for database-related errors."""
    pass

class NotFoundError(DatabaseError):
    """Raised when a requested resource is not found."""
    pass

# ---------- Customer ----------
class Customer(ERPDatabaseBase):
    @classmethod
    @lru_cache(maxsize=1024)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve a customer by ID with caching.
        
        Args:
            id: Customer ID to retrieve
            
        Returns:
            Customer dictionary if found, None otherwise
            
        Raises:
            DatabaseError: If there's a database error
        """
        if id is None:
            return None

        query = "SELECT * FROM Customer WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        if not rows:
            raise NotFoundError(f"Customer with ID {id} not found")
        return rows[0]

    @classmethod
    def get_all(
        cls, 
        since_datetime: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all customers optionally filtered by modification date.
        
        Args:
            since_datetime: Only return customers modified after this datetime
            
        Returns:
            List of customer dictionaries
            
        Raises:
            DatabaseError: If there's a database error
        """
        if since_datetime:
            query = "SELECT * FROM Customer WHERE sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query("SELECT * FROM Customer") or []

# ---------- CustomerSubFamily ----------
class CustomerSubFamily(ERPDatabaseBase):
    @classmethod
    @lru_cache(maxsize=512)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve a customer subfamily by ID with caching.
        
        Args:
            id: Subfamily ID to retrieve
            
        Returns:
            Subfamily dictionary if found, None otherwise
            
        Raises:
            DatabaseError: If there's a database error
            NotFoundError: If subfamily not found
        """
        if id is None:
            return None
            
        query = "SELECT * FROM CustomerSubFamily WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        if not rows:
            raise NotFoundError(f"CustomerSubFamily with ID {id} not found")
        return rows[0]

    @classmethod
    @lru_cache(maxsize=512)
    def get_by_caption(cls, caption: str) -> List[Dict[str, Any]]:
        """
        Retrieve customer subfamilies by caption with caching.
        
        Args:
            caption: Caption to search for
            
        Returns:
            List of matching subfamily dictionaries
            
        Raises:
            DatabaseError: If there's a database error
        """
        if not caption:
            return []
            
        query = "SELECT * FROM CustomerSubFamily WHERE Caption = ?"
        return cls.execute_query(query, (caption,)) or []

    @classmethod
    def get_all(
        cls, 
        since_datetime: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all customer subfamilies.
        
        Args:
            since_datetime: Only return subfamilies modified after this datetime
            
        Returns:
            List of subfamily dictionaries
            
        Raises:
            DatabaseError: If there's a database error
        """
        query = "SELECT * FROM CustomerSubFamily"
        if since_datetime:
            query += " WHERE sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query(query) or []

# ---------- Contact ----------
class Contact(ERPDatabaseBase):
    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_id(cls, contact_id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve a contact by ID with caching.
        
        Args:
            contact_id: Contact ID to retrieve
            
        Returns:
            Contact dictionary if found, None otherwise
            
        Raises:
            DatabaseError: If there's a database error
            NotFoundError: If contact not found
        """
        if contact_id is None:
            return None
            
        query = "SELECT * FROM Contact WHERE Id = ?"
        rows = cls.execute_query(query, (contact_id,))
        if not rows:
            raise NotFoundError(f"Contact with ID {contact_id} not found")
        return rows[0]

    @classmethod
    def get_by_customer(cls, customer_id: int) -> List[Dict[str, Any]]:
        """
        Retrieve all contacts for a customer.
        
        Args:
            customer_id: Customer ID to retrieve contacts for
            
        Returns:
            List of contact dictionaries
            
        Raises:
            DatabaseError: If there's a database error
        """
        if customer_id is None:
            return []
            
        query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ?"
        return cls.execute_query(query, (customer_id,)) or []

    @classmethod
    @lru_cache(maxsize=1024)
    def get_main_by_customer(
        cls, 
        customer_id: int, 
        contact_type: str
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve the main contact of specified type for a customer with caching.
        
        Args:
            customer_id: Customer ID
            contact_type: Either 'delivery' or 'invoicing'
            
        Returns:
            Contact dictionary if found, None otherwise
            
        Raises:
            ValueError: If invalid contact_type provided
            DatabaseError: If there's a database error
        """
        if customer_id is None or contact_type not in {"delivery", "invoicing"}:
            return None

        if contact_type == "delivery":
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainDelivery = 1"
        else:
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainInvoicing = 1"

        rows = cls.execute_query(query, (customer_id,))
        return rows[0] if rows else None

    @classmethod
    def get_all(
        cls, 
        since_datetime: Optional[datetime] = None, 
        is_web_contact: Optional[bool] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all contacts with optional filters.
        
        Args:
            since_datetime: Only return contacts modified after this datetime
            is_web_contact: Filter by web contact status
            
        Returns:
            List of contact dictionaries
            
        Raises:
            DatabaseError: If there's a database error
        """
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

        return cls.execute_query(query, params) or []

# ---------- Address ----------
class Address(ERPDatabaseBase):
    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_id(cls, address_id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve an address by ID with caching.
        
        Args:
            address_id: Address ID to retrieve
            
        Returns:
            Address dictionary if found, None otherwise
            
        Raises:
            DatabaseError: If there's a database error
            NotFoundError: If address not found
        """
        if address_id is None:
            return None
            
        query = "SELECT * FROM Address WHERE Id = ?"
        rows = cls.execute_query(query, (address_id,))
        if not rows:
            raise NotFoundError(f"Address with ID {address_id} not found")
        return rows[0]

    @classmethod
    @lru_cache(maxsize=1024)
    def get_main_by_customer(
        cls, 
        customer_id: int, 
        address_type: str
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve the main address of specified type for a customer with caching.
        
        Args:
            customer_id: Customer ID
            address_type: Either 'delivery' or 'invoicing'
            
        Returns:
            Address dictionary if found, None otherwise
            
        Raises:
            ValueError: If invalid address_type provided
            DatabaseError: If there's a database error
        """
        if customer_id is None or address_type not in {"delivery", "invoicing"}:
            return None

        if address_type == "delivery":
            query = "SELECT * FROM Address WHERE AssociatedCustomerId = ? AND IsMainDelivery = 1"
        else:
            query = "SELECT * FROM Address WHERE AssociatedCustomerId = ? AND IsMainInvoicing = 1"

        rows = cls.execute_query(query, (customer_id,))
        return rows[0] if rows else None

# ---------- ThirdReference ----------
class ThirdReference(ERPDatabaseBase):
    @classmethod
    @lru_cache(maxsize=1024)
    def get_by_id(cls, id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve a third reference by ID with caching.
        
        Args:
            id: ThirdReference ID to retrieve
            
        Returns:
            ThirdReference dictionary if found, None otherwise
            
        Raises:
            DatabaseError: If there's a database error
            NotFoundError: If reference not found
        """
        if id is None:
            return None
            
        query = "SELECT * FROM ThirdReference WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        if not rows:
            raise NotFoundError(f"ThirdReference with ID {id} not found")
        return rows[0]

    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_item_id_and_third_id(
        cls, 
        item_id: int, 
        third_id: int
    ) -> List[Dict[str, Any]]:
        """
        Retrieve third references by item ID and third ID with caching.
        
        Args:
            item_id: Item ID to search for
            third_id: Third ID to search for
            
        Returns:
            List of matching ThirdReference dictionaries
            
        Raises:
            DatabaseError: If there's a database error
        """
        if not item_id or third_id is None:
            return []
            
        query = """
            SELECT * FROM ThirdReference
            WHERE ItemId = ? AND ThirdId = ? AND ReferenceThirdType = 1
        """
        return cls.execute_query(query, (item_id, third_id)) or []

    @classmethod
    def get_all(
        cls, 
        since_datetime: Optional[datetime] = None, 
        third_type: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all third references with optional filters.
        
        Args:
            since_datetime: Only return references modified after this datetime
            third_type: Filter by reference third type
            
        Returns:
            List of ThirdReference dictionaries
            
        Raises:
            DatabaseError: If there's a database error
        """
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

        return cls.execute_query(query, params) or []

# ---------- Central Client Wrapper ----------
class ERPDatabaseClient:
    """
    Central client for accessing ERP database functionality.
    
    Provides access to all database operations with connection pooling,
    caching, and comprehensive error handling.
    
    Usage:
        customer = ERPDatabaseClient.Customer.get_by_id(123)
        contacts = ERPDatabaseClient.Contact.get_by_customer(123)
    """
    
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