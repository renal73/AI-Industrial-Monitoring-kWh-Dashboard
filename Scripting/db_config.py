import mysql.connector
import psycopg2

# def config_db_connection():
#     try :
#         connection = mysql.connector.connect(
#             user = "root",
#             password = "",
#             host = "localhost",
#             database = "energymonitoringsystems"
#         )
#         return connection
#     except mysql.connector.errors as err:
#         print (f"Error : {err}")
#         return None 

def config_db_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            database="energymonitoringsystems"
        )

        print("Berhasil terhubung ke MySQL")
        return connection

    except mysql.connector.Error as err:
        print(f"Error MySQL: {err}")
        return None


def config_db_postgresql():
    try:
        connection = psycopg2.connect(
            host="localhost",
            database="power_monitoring",
            user="postgres",
            password="0000",
            port="5433"
        )

        print("Berhasil terhubung ke PostgreSQL")
        return connection

    except psycopg2.Error as err:
        print(f"Error PostgreSQL: {err}")
        return None