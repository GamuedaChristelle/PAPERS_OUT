
from getpass import getpass
from database import get_db_connection
from auth import hash_password

email = "operator@example.com"

password = getpass("Enter new password: ")
confirm = getpass("Confirm new password: ")

if len(password) < 8:
    raise SystemExit("Password must have at least 8 characters.")

if password != confirm:
    raise SystemExit("Passwords do not match. Please try again.")

connection = get_db_connection()
cursor = connection.cursor()

try:
    cursor.execute(
        """
        UPDATE users
        SET password_hash = %s
        WHERE email = %s AND role = 'Operator'
        """,
        (hash_password(password), email)
    )

    if cursor.rowcount == 0:
        print("Operator account not found.")
    else:
        connection.commit()
        print("Operator password successfully reset!")

finally:
    cursor.close()
    connection.close()
