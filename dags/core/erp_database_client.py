import os
import pyodbc

class ERPDatabaseClient:
    CUSTOMER_FIELDS = [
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
    
    THIRD_REFERENCE_FIELDS = [
        "ThirdId",
        "ItemId",
        "Reference",
    ]

    @classmethod
    def _get_connection(cls):
        server = os.getenv("DB_SERVER")
        port = os.getenv("DB_PORT")
        database = os.getenv("DB_NAME")
        username = os.getenv("DB_USER")
        password = os.getenv("DB_PASSWORD")
        driver = "ODBC Driver 17 for SQL Server"

        if not all([server, database, username, password]):
            raise ValueError("Missing one or more required DB environment variables")

        server = f"{server},{port}" if port else server

        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={server};"
            f"DATABASE={database};"
            f"UID={username};"
            f"PWD={password};"
            "TrustServerCertificate=yes;"
        )

        return pyodbc.connect(conn_str, timeout=10)

    @classmethod
    def execute_query(cls, query, params=None):
        with cls._get_connection() as conn:
            cursor = conn.cursor()
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)

            if cursor.description:
                return cursor.fetchall()
            else:
                conn.commit()
                return cursor.rowcount

    # Customer methods
    @classmethod
    def get_customers(cls, since_datetime=None):
        fields = ", ".join(cls.CUSTOMER_FIELDS)
        if since_datetime:
            query = f"""
                SELECT {fields}
                FROM Customer
                WHERE sysModifiedDate > ?
            """
            rows = cls.execute_query(query, (since_datetime,))
        else:
            query = f"SELECT {fields} FROM Customer;"
            rows = cls.execute_query(query)
        return rows or []

    # Customer SubFamily methods
    @classmethod
    def get_customersubfamilies(cls, since_datetime=None):
        if since_datetime:
            query = "SELECT Id, Caption FROM CustomerSubFamily WHERE sysModifiedDate > ?"
            rows = cls.execute_query(query, (since_datetime,))
        else:
            query = "SELECT Id, Caption FROM CustomerSubFamily"
            rows = cls.execute_query(query)
        return rows or []

    @classmethod
    def get_customersubfamily_caption(cls, id):
        query = "SELECT Caption FROM CustomerSubFamily WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        if not rows:
            raise ValueError(f"CustomerSubFamily not found for ID: {id}")
        return rows[0][0]

    @classmethod
    def get_customersubfamily_id_by_caption(cls, caption):
        query = "SELECT Id FROM CustomerSubFamily WHERE Caption = ?"
        rows = cls.execute_query(query, (caption,))
        if not rows:
            raise ValueError(f"CustomerSubFamily not found for caption: {caption}")
        return rows[0][0]

    # Contact methods
    @classmethod
    def get_main_delivery_contact_by_email(cls, email):
        query = "SELECT * FROM Contact WHERE ContactFields_Email = ? AND IsMainDelivery = 1"
        rows = cls.execute_query(query, (email,))
        if not rows:
            raise ValueError(f"Delivery contact not found for email: {email}")
        return rows[0]
    
    @classmethod
    def get_main_invoicing_contact_by_email(cls, email):
        query = "SELECT * FROM Contact WHERE ContactFields_Email = ? AND IsMainInvoicing = 1"
        rows = cls.execute_query(query, (email,))
        if not rows:
            raise ValueError(f"Invoicing contact not found for email: {email}")
        return rows[0]

    @classmethod 
    def get_main_delivery_contact_id_by_email(cls, email):
        query = "SELECT Id FROM Contact WHERE ContactFields_Email = ? AND IsMainDelivery = 1"
        rows = cls.execute_query(query, (email,))
        if not rows:
            raise ValueError(f"Delivery contact not found for email: {email}")
        return rows[0][0]
    # ThirdReference methods
    @classmethod
    def get_third_references(cls, since_datetime=None):
        fields = ", ".join(cls.THIRD_REFERENCE_FIELDS)
        if since_datetime:
            query = f"""
                SELECT {fields}
                FROM ThirdReference
                WHERE sysModifiedDate > ? AND ReferenceThirdType = 1
            """
            rows = cls.execute_query(query, (since_datetime,))
        else:
            query = f"SELECT {fields} FROM ThirdReference WHERE ReferenceThirdType = 1;"
            rows = cls.execute_query(query)
        return rows or []

    @classmethod
    def get_third_reference_by_id(cls, id):
        fields = ", ".join(cls.THIRD_REFERENCE_FIELDS)
        query = f"SELECT {fields} FROM ThirdReference WHERE Id = ?"
        rows = cls.execute_query(query, (id,))
        if not rows:
            raise ValueError(f"ThirdReference not found for ID: {id}")
        return rows[0]

    @classmethod
    def get_third_reference_by_reference_and_third_id(cls, reference, third_id):
        fields = ", ".join(cls.THIRD_REFERENCE_FIELDS)
        query = f"""
            SELECT {fields}
            FROM ThirdReference
            WHERE Reference = ? AND ThirdId = ? AND ReferenceThirdType = 1
        """
        rows = cls.execute_query(query, (reference, third_id))
        if not rows:
            raise ValueError(f"ThirdReference not found for Reference: {reference} and ThirdId: {third_id}")
        return rows[0]