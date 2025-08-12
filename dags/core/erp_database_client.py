import os
import pyodbc
from time import time
from functools import lru_cache
from threading import Lock
from typing import Optional, List, Dict, Any

# ---------- Connection Pool Implementation ----------
class ConnectionPool:
    _pool = []
    _max_pool_size = int(os.getenv("DB_MAX_POOL_SIZE", "5"))
    _lock = Lock()
    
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
        )

        return pyodbc.connect(conn_str, timeout=timeout)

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
                conn.close()
            cls._pool = []

# ---------- Base Database Handler with Pooling ----------
class ERPDatabaseBase:
    @classmethod
    def _get_connection(cls) -> pyodbc.Connection:
        """Get a connection from the pool."""
        return ConnectionPool.get_connection()

    @classmethod
    def execute_query(
        cls, 
        query: str, 
        params: Optional[tuple] = None
    ) -> Union[List[Dict[str, Any]], int]:
        """
        Execute a SQL query with parameters.
        Returns list of dicts for SELECT queries, rowcount for others.
        """
        conn = None
        try:
            conn = cls._get_connection()
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
                
            if cursor.description:
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
            else:
                conn.commit()
                return cursor.rowcount
        finally:
            if conn:
                ConnectionPool.return_connection(conn)

# ---------- Customer ----------
class Customer(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        if since_datetime:
            query = "SELECT * FROM Customer WHERE sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query("SELECT * FROM Customer") or []

    @classmethod
    @lru_cache(maxsize=1024)
    def get_by_id(cls, id):
        if id is None:
            return None
        query = "SELECT * FROM Customer WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        return rows[0] if rows else None

# ---------- CustomerSubFamily ----------
class CustomerSubFamily(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM CustomerSubFamily"
        if since_datetime:
            query += " WHERE sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query(query) or []

    @classmethod
    @lru_cache(maxsize=512)
    def get_by_id(cls, id):
        if id is None:
            return None
        query = "SELECT * FROM CustomerSubFamily WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        return rows[0] if rows else None

    @classmethod
    @lru_cache(maxsize=512)
    def get_by_caption(cls, caption):
        if caption is None:
            return []
        query = "SELECT * FROM CustomerSubFamily WHERE Caption = ?"
        rows = cls.execute_query(query, (caption,))
        return rows or []

# ---------- Contact ----------
class Contact(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None, is_web_contact=None):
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

    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_id(cls, contact_id):
        if contact_id is None:
            return None        
        query = "SELECT * FROM Contact WHERE Id = ?"
        rows = cls.execute_query(query, (contact_id,))
        return rows[0] if rows else None

    @classmethod
    def get_by_customer(cls, customer_id):
        if customer_id is None:
            return []
        query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ?"
        rows = cls.execute_query(query, (customer_id,))
        return rows or []

    @classmethod
    @lru_cache(maxsize=1024)
    def get_main_by_customer(cls, customer_id, contact_type):
        if customer_id is None or contact_type not in {"delivery", "invoicing"}:
            return None

        if contact_type == "delivery":
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainDelivery = 1"
        else:
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainInvoicing = 1"

        rows = cls.execute_query(query, (customer_id,))
        return rows[0] if rows else None

# ---------- Address ----------
class Address(ERPDatabaseBase):
    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_id(cls, address_id):
        if address_id is None:
            return None
        query = "SELECT * FROM Address WHERE Id = ?"
        rows = cls.execute_query(query, (address_id,))
        return rows[0] if rows else None

    @classmethod
    @lru_cache(maxsize=1024)
    def get_main_by_customer(cls, customer_id, address_type):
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
    def get_all(cls, since_datetime=None, third_type=None):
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

    @classmethod
    @lru_cache(maxsize=1024)
    def get_by_id(cls, id):
        if id is None:
            return None
        query = "SELECT * FROM ThirdReference WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        return rows[0] if rows else None

    @classmethod
    @lru_cache(maxsize=2048)
    def get_by_item_id_and_third_id(cls, item_id, third_id):
        if not item_id or third_id is None:
            return []
        query = """
            SELECT * FROM ThirdReference
            WHERE ItemId = ? AND ThirdId = ? AND ReferenceThirdType = 1
        """
        rows = cls.execute_query(query, (item_id, third_id))
        return rows or []

# ---------- Central Client Wrapper ----------
class ERPDatabaseClient:
    Customer = Customer
    Contact = Contact
    Address = Address
    CustomerSubFamily = CustomerSubFamily
    ThirdReference = ThirdReference

    @staticmethod
    def close_all_connections():
        """Close all connections in the connection pool."""
        ConnectionPool.close_all()

# Register cleanup on program exit
import atexit
atexit.register(ERPDatabaseClient.close_all_connections)