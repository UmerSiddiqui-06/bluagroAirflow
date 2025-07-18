from utils.logger import setup_logger
import pyodbc

class MSSQLDatabase:
    def __init__(self, server, database, username, password, driver="ODBC Driver 17 for SQL Server", port=None):
        self.logger = setup_logger()  # Initialize logger
        self.server = f"{server},{port}" if port else server
        self.database = database
        self.username = username
        self.password = password
        self.driver = driver
        self.connection = None
        self.cursor = None

        self.customer_fields = [
            "Name",
            "MainDeliveryContact_Email",
            "MainInvoicingAddress_Address1",
            "MainInvoicingAddress_Address2",
            "MainInvoicingAddress_Address3",
            "MainInvoicingAddress_Address4",
            "MainInvoicingAddress_ZipCode",
            "MainInvoicingAddress_City",
            "MainInvoicingAddress_State",
            "MainInvoicingAddress_CountryIsoCode",
            "MainInvoicingContact_Phone",
            "MainInvoicingContact_Email",
            "SubFamilyId",
            "IntracommunityVATNumber",
            "SIREN",
            "MainDeliveryAddress_Address1",
            "MainDeliveryAddress_Address2",
            "MainDeliveryAddress_Address3",
            "MainDeliveryAddress_Address4",
            "MainDeliveryAddress_ZipCode",
            "MainDeliveryAddress_City",
            "MainDeliveryAddress_CountryIsoCode",
            "MainDeliveryAddress_State",
            "MainDeliveryContact_Civility",
            "MainDeliveryContact_FirstName",
            "MainDeliveryContact_Name",
            "MainDeliveryContact_Phone",
            "MainDeliveryContact_CellPhone",
            "MainDeliveryContact_Email",
            "SettlementModeId",
            "xx_Seuil_frais_de_port_gratuit_web"
        ]
        self.logger.debug(f"MSSQLDatabase initialized for database: {self.database}")

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()

    def connect(self):
        conn_str = (
            f"DRIVER={{{self.driver}}};"
            f"SERVER={self.server};"
            f"DATABASE={self.database};"
            f"UID={self.username};"
            f"PWD={self.password};"
            "TrustServerCertificate=yes;"
        )
        try:
            self.logger.info(f"Connecting to database: {self.database} on server: {self.server}")
            self.connection = pyodbc.connect(conn_str, timeout=10)
            self.cursor = self.connection.cursor()
            self.logger.info("Connection established successfully")
            return True
        except pyodbc.Error as e:
            self.logger.error(f"Connection failed: {str(e)}", exc_info=True)
            raise ConnectionError(f"Failed to connect to database: {e}")

    def disconnect(self):
        try:
            if self.cursor:
                self.cursor.close()
                self.logger.debug("Database cursor closed")
            if self.connection:
                self.connection.close()
                self.logger.info("Database connection closed")
        except Exception as e:
            self.logger.error(f"Error during disconnection: {str(e)}", exc_info=True)
            raise

    def execute_query(self, query, params=None):
        if not self.connection:
            self.logger.error("Database connection not established")
            raise RuntimeError("Not connected to any database.")

        try:
            self.logger.debug(f"Executing query: {query}")
            if params:
                self.logger.debug(f"Query parameters: {params}")
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)

            if self.cursor.description:  # If it's a SELECT query
                results = self.cursor.fetchall()
                self.logger.debug(f"Query returned {len(results)} rows")
                return results
            else:  # For INSERT, UPDATE, DELETE
                rowcount = self.cursor.rowcount
                self.connection.commit()
                self.logger.debug(f"Query affected {rowcount} rows")
                return rowcount
        except pyodbc.Error as e:
            self.logger.error(f"Query execution failed: {str(e)}", exc_info=True)
            self.connection.rollback()
            raise RuntimeError(f"Query execution failed: {e}")

    def get_one_customer_row(self):
        try:
            fields = ", ".join(self.customer_fields)
            query = f"SELECT TOP 1 {fields} FROM Customer;"
            self.logger.debug(f"Fetching customer record with query: {query}")

            rows = self.execute_query(query)
            if not rows:
                self.logger.info("No customer records found")
                return None

            self.logger.debug("Successfully retrieved customer record")
            return rows[0]
        except Exception as e:
            self.logger.error(f"Failed to get customer record: {str(e)}", exc_info=True)
            raise
    def get_all_customers(self):
        try:
            fields = ", ".join(self.customer_fields)
            query = f"SELECT {fields} FROM Customer;"
            self.logger.debug(f"Fetching all customer records with query: {query}")

            rows = self.execute_query(query)
            if not rows:
                self.logger.info("No customer records found")
                return []

            self.logger.debug(f"Successfully retrieved {len(rows)} customer records")
            return rows
        except Exception as e:
            self.logger.error(f"Failed to get all customer records: {str(e)}", exc_info=True)
            raise
    def get_customersubfamily_caption(self, id):
        try:
            self.logger.debug(f"Retrieving CustomerSubFamily caption for ID: {id}")
            query = "SELECT Caption FROM CustomerSubFamily WHERE Id = ?"
            rows = self.execute_query(query, (id,))

            if not rows:
                error_msg = f"CustomerSubFamily not found for ID: {id}"
                self.logger.warning(error_msg)
                raise ValueError(error_msg)

            caption = rows[0][0]
            self.logger.debug(f"Retrieved caption '{caption}' for ID: {id}")
            return caption
        except Exception as e:
            self.logger.error(f"Error getting CustomerSubFamily caption: {str(e)}", exc_info=True)
            raise

    def get_customer_count(self):
        try:
            self.logger.debug("Getting customer count")
            query = "SELECT COUNT(*) FROM Customer"
            result = self.execute_query(query)
            count = result[0][0]
            self.logger.info(f"Total customers: {count}")
            return count
        except Exception as e:
            self.logger.error(f"Failed to get customer count: {str(e)}", exc_info=True)
            raise