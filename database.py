
import os
import mysql.connector

from dotenv import load_dotenv
from pathlib import Path


load_dotenv(
    Path(__file__).resolve().parent / ".env"
)


def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        time_zone="+08:00"
    )


if __name__ == "__main__":
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT @@session.time_zone"
        )

        timezone = cursor.fetchone()[0]

        print("Successfully connected to PAPER'S OUT database!")
        print(f"Database timezone: {timezone}")

        cursor.close()

    finally:
        connection.close()
