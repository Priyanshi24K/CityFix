
from werkzeug.security import generate_password_hash
from app.database import get_db_connection
from getpass import getpass


# Officer account details
email = "yuvikabatra@cityfix.com"

# Ask for a new password securely
new_password = getpass("Enter the new officer password: ")

if len(new_password) < 12:

    print("Password must contain at least 12 characters.")

else:

    connection = get_db_connection()

    try:

        # Check whether the officer exists
        officer = connection.execute("""
            SELECT id, name, role
            FROM users
            WHERE email = ?
        """, (email,)).fetchone()

        if officer and officer["role"] == "officer":

            # Update officer password
            connection.execute("""
                UPDATE users
                SET password_hash = ?
                WHERE email = ? AND role = 'officer'
            """, (
                generate_password_hash(new_password),
                email
            ))

            connection.commit()

            print("Officer password reset successfully!")
            print("Officer Name:", officer["name"])
            print("Email:", email)

        else:
            print("Officer account not found or role is incorrect.")

    finally:
        connection.close()
