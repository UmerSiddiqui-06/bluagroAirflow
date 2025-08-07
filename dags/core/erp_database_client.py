import os
import pyodbc
from time import time
from utils.logger import logger
# ---------- Base Database Handler ----------
class ERPDatabaseBase:
    @classmethod
    def _get_connection(cls):
        """Establish a connection to SQL Server with improved error handling."""
        # Get environment variables with fallbacks
        server = os.getenv("DB_SERVER")
        port = os.getenv("DB_PORT", "1433")  # Default SQL Server port
        database = os.getenv("DB_NAME")
        username = os.getenv("DB_USER")
        password = os.getenv("DB_PASSWORD")
        driver = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
        timeout = int(os.getenv("DB_TIMEOUT", "30"))  # Default timeout in seconds

        # Validate required parameters
        if not all([server, database, username, password]):
            missing = [var for var in ["DB_SERVER", "DB_NAME", "DB_USER", "DB_PASSWORD"] 
                      if not os.getenv(var)]
            raise ValueError(f"Missing required DB environment variables: {', '.join(missing)}")

        # Build connection string
        server_with_port = f"{server},{port}" if port and port != "1433" else server
        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={server_with_port};"
            f"DATABASE={database};"
            f"UID={username};"
            f"PWD={password};"
            f"LoginTimeout={timeout};"
            "TrustServerCertificate=yes;"
            "ApplicationIntent=ReadOnly;"  # If appropriate for your use case
        )

        # Attempt connection with detailed error handling
        start_time = time()
        try:
            logger.info(f"Attempting to connect to {server_with_port}...")
            connection = pyodbc.connect(conn_str, timeout=timeout)
            logger.info(f"Successfully connected to {database} in {time()-start_time:.2f}s")
            return connection
        except pyodbc.OperationalError as e:
            error_msg = (f"Connection failed after {time()-start_time:.2f}s. "
                       f"Server: {server_with_port}, Database: {database}. "
                       f"Error: {str(e)}")
            logger.error(error_msg)
            raise ConnectionError(error_msg) from e
        except pyodbc.Error as e:
            error_msg = f"Database error: {str(e)}"
            logger.error(error_msg)
            raise ConnectionError(error_msg) from e

    @classmethod
    def execute_query(cls, query, params=None):
        with cls._get_connection() as conn:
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

# ---------- Customer ----------
class Customer(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        if since_datetime:
            query = "SELECT * FROM Customer WHERE sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query("SELECT * FROM Customer") or []

    @classmethod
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
    def get_by_id(cls, id):
        if id is None:
            return None
        query = "SELECT * FROM CustomerSubFamily WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        return rows[0] if rows else None

    @classmethod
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
        return cls.execute_query(query, (customer_id,)) or []

    @classmethod
    def get_main_by_customer(cls, customer_id, contact_type):
        if customer_id is None or contact_type not in {"delivery", "invoicing"}:
            return None

        if contact_type == "delivery":
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainDelivery = 1"
        else:  # contact_type == "invoicing"
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainInvoicing = 1"

        rows = cls.execute_query(query, (customer_id,))
        return rows[0] if rows else None


# ---------- Address ----------
class Address(ERPDatabaseBase):
    @classmethod
    def get_by_id(cls, address_id):
        if address_id is None:
            return None
        query = "SELECT * FROM Address WHERE Id = ?"
        rows = cls.execute_query(query, (address_id,))
        return rows[0] if rows else None

    @classmethod
    def get_main_by_customer(cls, customer_id, address_type):
        if customer_id is None or address_type not in {"delivery", "invoicing"}:
            return None

        if address_type == "delivery":
            query = "SELECT * FROM Address WHERE AssociatedCustomerId = ? AND IsMainDelivery = 1"
        else:  # invoicing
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
    def get_by_id(cls, id):
        if id is None:
            return None
        query = "SELECT * FROM ThirdReference WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        return rows[0] if rows else None

    @classmethod
    def get_by_reference_and_third_id(cls, reference, third_id):
        if not reference or third_id is None:
            return []
        query = """
            SELECT * FROM ThirdReference
            WHERE Reference = ? AND ThirdId = ? AND ReferenceThirdType = 1
        """
        rows = cls.execute_query(query, (reference, third_id))
        return rows or []


# ---------- Order ----------
class Order(ERPDatabaseBase):
    @classmethod
    def get_by_document_number(cls, document_number):
        if not document_number:
            return None
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 8 AND DocumentNumber = ?"
        rows = cls.execute_query(query, (document_number,))
        return rows[0] if rows else None

    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 8"
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query(query) or []


# ---------- Invoice ----------
class Invoice(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 2"
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query(query) or []

class Quote(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 1"
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query(query) or []

class CreditNote(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 3"
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,)) or []
        return cls.execute_query(query) or []

# ---------- SaleDocumentLine ----------
class SaleDocumentLine(ERPDatabaseBase):
    @classmethod
    def get_by_document(cls, document_id):
        if document_id is None:
            return []
        query = "SELECT * FROM SaleDocumentLine WHERE DocumentId = ?"
        return cls.execute_query(query, (document_id,)) or []

# ---------- Central Client Wrapper ----------
class ERPDatabaseClient:
    Customer = Customer
    Contact = Contact
    Address = Address
    CustomerSubFamily = CustomerSubFamily
    ThirdReference = ThirdReference
    Order = Order
    SaleDocumentLine = SaleDocumentLine