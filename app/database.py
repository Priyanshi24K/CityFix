
import sqlite3
from pathlib import Path


# Get the location of the app folder
BASE_DIR = Path(__file__).resolve().parent

# Database file location
DATABASE_PATH = BASE_DIR / "cityfix.db"


# Connect to the CityFix database
def get_db_connection():

    connection = sqlite3.connect(DATABASE_PATH)

    # Enable foreign-key validation
    connection.execute("PRAGMA foreign_keys = ON")

    # Return database records in dictionary-like format
    connection.row_factory = sqlite3.Row

    return connection


# Create all CityFix database tables
def create_tables():

    connection = get_db_connection()

    try:

        connection.executescript("""

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone TEXT,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'citizen',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );


            CREATE TABLE IF NOT EXISTS departments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT,
                status TEXT DEFAULT 'Active'
            );


            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                citizen_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                location TEXT NOT NULL,
                image TEXT,
                priority TEXT DEFAULT 'Medium',
                status TEXT DEFAULT 'Pending',
                department_id INTEGER,
                assigned_officer_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (citizen_id) REFERENCES users(id),
                FOREIGN KEY (department_id) REFERENCES departments(id),
                FOREIGN KEY (assigned_officer_id) REFERENCES users(id)
            );


            CREATE TABLE IF NOT EXISTS complaint_updates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_id INTEGER NOT NULL,
                updated_by INTEGER,
                status TEXT NOT NULL,
                message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (complaint_id) REFERENCES complaints(id),
                FOREIGN KEY (updated_by) REFERENCES users(id)
            );

        """)

        connection.commit()

    finally:
        connection.close()
