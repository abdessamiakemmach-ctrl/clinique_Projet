import pymysql

# Connect to MySQL server (without specifying database)
connection = pymysql.connect(
    host='localhost',
    user='root',
    password=''
)

try:
    with connection.cursor() as cursor:
        # Create database if it doesn't exist
        cursor.execute("CREATE DATABASE IF NOT EXISTS clinique_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        print("Database 'clinique_db' created successfully.")
finally:
    connection.close()