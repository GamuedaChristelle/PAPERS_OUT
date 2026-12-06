
from uuid import uuid4
from getpass import getpass
from mysql.connector import IntegrityError
from database import get_db_connection
from auth import hash_password

username = input("Operator username: ").strip()
email = input("Operator email: ").strip().lower()
password = getpass("Operator password: ")

if len(username) < 3 or len(password) < 8:
    raise SystemExit("Invalid username or password length.")

connection = get_db_connection()
cursor = connection.cursor()

try:
    cursor.execute(
        """
        INSERT INTO users
        (user_id, username, email, password_hash, role)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            str(uuid4()),
            username,
            email,
            hash_password(password),
            "Operator"
        )
    )

    connection.commit()
    print("Operator account created successfully!")

except IntegrityError:
    connection.rollback()
    print("Username or email already exists.")

finally:
    cursor.close()
    connection.close()
