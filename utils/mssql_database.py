# mssql_database.py

import pyodbc

class MSSQLDatabase:
    def __init__(self, server, database, username, password, driver="ODBC Driver 17 for SQL Server", port=None):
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
            self.connection = pyodbc.connect(conn_str, timeout=10)
            self.cursor = self.connection.cursor()
            print(f"Connected to database: {self.database}")
        except Exception as e:
            raise ConnectionError(f"Failed to connect to database: {e}")

    def disconnect(self):
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
        print("Disconnected from database.")

    def execute_query(self, query, params=None):
        if not self.connection:
            raise RuntimeError("Not connected to any database.")
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            return self.cursor.fetchall()
        except Exception as e:
            raise RuntimeError(f"Query execution failed: {e}")

    def get_one_customer_row(self):
        fields = ", ".join(self.customer_fields)
        query = f"SELECT TOP 1 {fields} FROM Customer;"
        rows = self.execute_query(query)
        return rows[0] if rows else None

    def get_customersubfamily_caption(self, id):
        query = f"SELECT Caption FROM CustomerSubFamily WHERE Id = ?"
        rows = self.execute_query(query, (id,))
        if not rows:
            raise ValueError(f"No CustomerSubFamily found with ID: {id}")
        return rows[0][0]

