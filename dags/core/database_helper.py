import pyodbc

class DatabaseHelper:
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
            "MainInvoicingContact_Civility",
            "MainInvoicingContact_FirstName",
            "MainInvoicingContact_Name",
            "MainInvoicingContact_Phone",
            "MainInvoicingContact_CellPhone",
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
            "xx_Seuil_frais_de_port_gratuit_web",
        ]
        self.thirdReference_fields = [
            "ThirdId",
            "ItemId",
            "Reference",
        ]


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
        self.connection = pyodbc.connect(conn_str, timeout=10)
        self.cursor = self.connection.cursor()
        return True

    def disconnect(self):
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()

    def execute_query(self, query, params=None):
        if not self.connection:
            raise RuntimeError("Not connected to any database.")

        if params:
            self.cursor.execute(query, params)
        else:
            self.cursor.execute(query)

        if self.cursor.description:
            return self.cursor.fetchall()
        else:
            rowcount = self.cursor.rowcount
            self.connection.commit()
            return rowcount

    # Customer methods
    def get_one_customer_row(self):
        fields = ", ".join(self.customer_fields)
        query = f"SELECT TOP 1 {fields} FROM Customer;"
        rows = self.execute_query(query)
        if not rows:
            return None
        return rows[0]

    def get_all_customers(self):
        fields = ", ".join(self.customer_fields)
        query = f"SELECT {fields} FROM Customer;"
        rows = self.execute_query(query)
        return rows or []
    def get_modified_customers_since(self, since_datetime):
        fields = ", ".join(self.customer_fields)
        query = f"""
            SELECT {fields}
            FROM Customer
            WHERE sysModifiedDate > ?
        """
        rows = self.execute_query(query, (since_datetime,))
        return rows or []

    def get_customer_count(self):
        query = "SELECT COUNT(*) FROM Customer"
        result = self.execute_query(query)
        return result[0][0]


    # Customer SubFamily methods
    def get_all_customersubfamilies(self):
        query = "SELECT Id, Caption FROM CustomerSubFamily"
        rows = self.execute_query(query)
        return rows or []

    def get_modified_customersubfamilies_since(self, since_datetime):
        query = "SELECT Id, Caption FROM CustomerSubFamily WHERE sysModifiedDate > ?"
        rows = self.execute_query(query, (since_datetime,))
        return rows or []
    def get_customersubfamily_caption(self, id):
        query = "SELECT Caption FROM CustomerSubFamily WHERE Id = ?"
        rows = self.execute_query(query, (id,))
        if not rows:
            raise ValueError(f"CustomerSubFamily not found for ID: {id}")
        return rows[0][0]
    def get_customersubfamily_id_by_caption(self, caption):
        query = "SELECT Id FROM CustomerSubFamily WHERE Caption = ?"
        rows = self.execute_query(query, (caption,))
        if not rows:
            raise ValueError(f"CustomerSubFamily not found for caption: {caption}")
        return rows[0][0]

    # Contact methods
    def get_delivery_contact_by_email(self, email):
        query = "SELECT * FROM Contact WHERE ContactFields_Email = ? AND IsMainDelivery = 1"
        rows = self.execute_query(query, (email,))
        if not rows:
            raise ValueError(f"Delivery contact not found for email: {email}")
        return rows[0]
    
    def get_invoicing_contact_by_email(self, email):
        query = "SELECT * FROM Contact WHERE ContactFields_Email = ? AND IsMainInvoicing = 1"
        rows = self.execute_query(query, (email,))
        if not rows:
            raise ValueError(f"Invoicing contact not found for email: {email}")
        return rows[0]

    # ThirdReference methods
    def get_all_third_references(self):
        fields = ", ".join(self.thirdReference_fields)
        query = f"SELECT {fields} FROM ThirdReference WHERE ReferenceThirdType = 1;"
        rows = self.execute_query(query)
        return rows or []
    def get_modified_third_references_since(self, since_datetime):
        fields = ", ".join(self.thirdReference_fields)
        query = f"""
            SELECT {fields}
            FROM ThirdReference
            WHERE sysModifiedDate > ? AND ReferenceThirdType = 1
        """
        rows = self.execute_query(query, (since_datetime,))
        return rows or []
    def get_third_reference_by_id(self, id):
        fields = ", ".join(self.thirdReference_fields)
        query = f"SELECT {fields} FROM ThirdReference WHERE Id = ?"
        rows = self.execute_query(query, (id,))
        if not rows:
            raise ValueError(f"ThirdReference not found for ID: {id}")
        return rows[0]
    def get_third_reference_by_reference_and_third_id(self, reference, third_id):
        fields = ", ".join(self.thirdReference_fields)
        query = f"""
            SELECT {fields}
            FROM ThirdReference
            WHERE Reference = ? AND ThirdId = ? AND ReferenceThirdType = 1
        """
        rows = self.execute_query(query, (reference, third_id))
        if not rows:
            raise ValueError(f"ThirdReference not found for Reference: {reference} and ThirdId: {third_id}")
        return rows[0]