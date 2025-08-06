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
            return cls.execute_query(query, (since_datetime,))
        return cls.execute_query("SELECT * FROM Customer")
    
    @classmethod
    def get_by_id(cls, id):
        query = "SELECT * FROM Customer WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        if not rows:
            raise ValueError(f"Customer not found for ID: {id}")
        return rows[0]

# ---------- CustomerSubFamily ----------
class CustomerSubFamily(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM CustomerSubFamily"
        if since_datetime:
            query += " WHERE sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,))
        return cls.execute_query(query)
    @classmethod
    def get_by_id(cls, id):
        query = "SELECT * FROM CustomerSubFamily WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        if not rows:
            raise ValueError(f"CustomerSubFamily not found for ID: {id}")
        return rows[0]
    @classmethod
    def get_by_caption(cls, caption):
        query = "SELECT * FROM CustomerSubFamily WHERE Caption = ?"
        rows = cls.execute_query(query, (caption,))
        if not rows:
            raise ValueError(f"CustomerSubFamily not found for caption: {caption}")
        return rows[0]


# ---------- Contact ----------
class Contact(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None,is_web_contact=None):
        query = "SELECT * FROM Contact"
        params = []
        if since_datetime:
            query += " WHERE sysModifiedDate > ?"
            params.append(since_datetime)
        if is_web_contact:
            query += " AND IsWebContact = ?"
            params.append(is_web_contact)
        return cls.execute_query(query, params)

    @classmethod
    def get_by_id(cls, contact_id):
        query = "SELECT * FROM Contact WHERE Id = ?"
        rows = cls.execute_query(query, (contact_id,))
        if not rows:
            raise ValueError(f"Contact not found for ID: {contact_id}")
        return rows[0]
    @classmethod
    def get_by_customer(cls, customer_id):
        query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ?"
        rows = cls.execute_query(query, (customer_id,))
        if not rows:
            raise ValueError(f"Contact not found for AssociatedCustomerId: {customer_id}")
        return rows
    @classmethod
    def get_main_by_customer(cls, customer_id, contact_type):
        if contact_type == "delivery":
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainDelivery = 1"
        elif contact_type == "invoicing":
            query = "SELECT * FROM Contact WHERE AssociatedCustomerId = ? AND IsMainInvoicing = 1"
        else:
            raise ValueError("Invalid contact_type, must be 'delivery' or 'invoicing'")
        rows = cls.execute_query(query, (customer_id,))
        if not rows:
            raise ValueError(f"Contact not found for AssociatedCustomerId: {customer_id}")
        return rows[0]
# ---------- Address ----------
class Address(ERPDatabaseBase):
    @classmethod
    def get_by_id(cls, address_id):
        query = "SELECT * FROM Address WHERE Id = ?"
        rows = cls.execute_query(query, (address_id,))
        if not rows:
            raise ValueError(f"Address not found for ID: {address_id}")
        return rows[0]
    
    @classmethod
    def get_main_by_customer(cls, customer_id, address_type):
        if address_type == "delivery":
            query = "SELECT * FROM Address WHERE AssociatedCustomerId = ? AND IsMainDelivery = 1"
        elif address_type == "invoicing":
            query = "SELECT * FROM Address WHERE AssociatedCustomerId = ? AND IsMainInvoicing = 1"
        else:
            raise ValueError("Invalid address_type, must be 'delivery' or 'invoicing'")
        rows = cls.execute_query(query, (customer_id,))
        if not rows:
            raise ValueError(f"Address not found for AssociatedCustomerId: {customer_id}")
        return rows[0]

# ---------- ThirdReference ----------
class ThirdReference(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None,third_type=None):
        query = "SELECT * FROM ThirdReference"
        params = []
        if third_type:
            query += " WHERE ReferenceThirdType = ?"
            params.append(third_type)
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            params.append(since_datetime)
        return cls.execute_query(query, params)

    @classmethod
    def get_by_id(cls, id):
        query = "SELECT * FROM ThirdReference WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        if not rows:
            raise ValueError(f"ThirdReference not found for ID: {id}")
        return rows[0]

    @classmethod
    def get_by_reference_and_third_id(cls, reference, third_id):
        query = """
            SELECT * FROM ThirdReference
            WHERE Reference = ? AND ThirdId = ? AND ReferenceThirdType = 1
        """
        rows = cls.execute_query(query, (reference, third_id))
        if not rows:
            raise ValueError(f"ThirdReference not found for Reference: {reference} and ThirdId: {third_id}")
        return rows[0]


# ---------- Order ----------
class Order(ERPDatabaseBase):
    @classmethod
    def get_by_document_number(cls, document_number):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 8 AND DocumentNumber = ?"
        rows = cls.execute_query(query, (document_number,))
        if not rows:
            raise ValueError(f"Order not found for DocumentNumber: {document_number}")
        return rows[0]
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 8"
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,))
        return cls.execute_query(query)

# ---------- Invoice ----------
class Invoice(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 2"
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,))
        return cls.execute_query(query)

# ---------- Quote ----------
class Quote(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 1"
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,))
        return cls.execute_query(query)

# ---------- Credit Note ----------
class CreditNote(ERPDatabaseBase):
    @classmethod
    def get_all(cls, since_datetime=None):
        query = "SELECT * FROM SaleDocument WHERE DocumentType = 3"
        if since_datetime:
            query += " AND sysModifiedDate > ?"
            return cls.execute_query(query, (since_datetime,))
        return cls.execute_query(query)
# ---------- SaleDocumentLine ----------
class SaleDocumentLine(ERPDatabaseBase):
    @classmethod
    def get_by_document(cls, document_id):
        query = "SELECT * FROM SaleDocumentLine WHERE DocumentId = ?"
        rows = cls.execute_query(query, (document_id,))
        if not rows:
            raise ValueError(f"SaleDocumentLine not found for DocumentId: {document_id}")
        return rows

# ---------- Central Client Wrapper ----------
class ERPDatabaseClient:
    Customer = Customer
    Contact = Contact
    Address = Address
    CustomerSubFamily = CustomerSubFamily
    ThirdReference = ThirdReference
    Order = Order
    SaleDocumentLine = SaleDocumentLine