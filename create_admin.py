
from werkzeug.security import generate_password_hash
from app.database import get_db_connection
from getpass import getpass


# Admin account details
name = "CityFix Administrator"
email = "cityfix.admin@gmail.com"

# Ask for password securely
password = getpass("Enter a unique admin password: ")

if len(password) < 12:
    print("Password must contain at least 12 characters.")

else:
    conn = get_db_connection()

    try:
        user = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if user:
            print("This admin account already exists.")
            print("No changes were made.")

        else:
            conn.execute("""
                INSERT INTO users (name, email, password_hash, role)
                VALUES (?, ?, ?, 'admin')
            """, (
                name,
                email,
                generate_password_hash(password)
            ))

            conn.commit()

            print("New Admin account created successfully!")
            print("Email:", email)

    finally:
        conn.close()
