
import os
import uuid
import sqlite3

from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

from flask import Flask, render_template, request, redirect, url_for, flash, session

from flask_wtf.csrf import CSRFProtect

from app.database import create_tables, get_db_connection

from PIL import Image, UnidentifiedImageError


# =========================================
# CITYFIX APPLICATION CONFIGURATION
# =========================================

# Load environment variables from .env
load_dotenv()

app = Flask(
    __name__,
    template_folder="app/templates",
    static_folder="app/static"
)

# Load permanent secret key from .env
app.secret_key = os.environ.get("CITYFIX_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "CITYFIX_SECRET_KEY is missing. Please check your .env file."
    )

# Session security settings
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Enable global CSRF protection
csrf = CSRFProtect(app)

# Complaint image upload settings
UPLOAD_FOLDER = os.path.join(app.static_folder, "uploads")

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024 

@app.errorhandler(413)
def request_entity_too_large(error):
    flash(
        "File is too large. Please upload an image smaller than 5 MB.",
        "danger"
    )
    return redirect(url_for("submit_complaint"))

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}



# Check allowed image extensions
def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# =========================================
# HOMEPAGE
# =========================================

@app.route("/")
def home():
    return render_template("index.html")


# =========================================
# CITIZEN REGISTRATION
# =========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill in all required fields.", "danger")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
            return redirect(url_for("register"))

        password_hash = generate_password_hash(password)

        connection = get_db_connection()

        try:
            connection.execute(
                """
                INSERT INTO users
                (name, email, phone, password_hash, role)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name, email, phone, password_hash, "citizen")
            )

            connection.commit()

            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("This email address is already registered.", "danger")
            return redirect(url_for("register"))

        finally:
            connection.close()

    return render_template("register.html")


# =========================================
# CITIZEN LOGIN
# =========================================


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        connection = get_db_connection()

        try:
            user = connection.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()

        finally:
            connection.close()

        if user and check_password_hash(user["password_hash"], password):

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]

            flash("Login successful!", "success")

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))

            elif user["role"] == "officer":
                return redirect(url_for("officer_dashboard"))

            else:
                return redirect(url_for("citizen_dashboard"))

        flash("Invalid email or password.", "danger")
        return redirect(url_for("login"))

    return render_template("login.html")


# =========================================
# CITIZEN DASHBOARD
# =========================================

@app.route("/citizen-dashboard")
def citizen_dashboard():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT * FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "citizen":
            flash("You are not authorized to access this page.", "danger")
            return redirect(url_for("home"))

        # Count complaints
        total = connection.execute(
            "SELECT COUNT(*) FROM complaints WHERE citizen_id = ?",
            (user["id"],)
        ).fetchone()[0]

        pending = connection.execute(
            """
            SELECT COUNT(*) FROM complaints
            WHERE citizen_id = ? AND status = 'Pending'
            """,
            (user["id"],)
        ).fetchone()[0]

        progress = connection.execute(
            """
            SELECT COUNT(*) FROM complaints
            WHERE citizen_id = ? AND status = 'In Progress'
            """,
            (user["id"],)
        ).fetchone()[0]

        resolved = connection.execute(
            """
            SELECT COUNT(*) FROM complaints
            WHERE citizen_id = ? AND status = 'Resolved'
            """,
            (user["id"],)
        ).fetchone()[0]

        # Get recent complaints
        recent_complaints = connection.execute(
            """
            SELECT * FROM complaints
            WHERE citizen_id = ?
            ORDER BY created_at DESC
            LIMIT 5
            """,
            (user["id"],)
        ).fetchall()

    finally:
        connection.close()

    stats = {
        "total": total,
        "pending": pending,
        "progress": progress,
        "resolved": resolved
    }

    return render_template(
        "citizen_dashboard.html",
        user=user,
        stats=stats,
        recent_complaints=recent_complaints
    )
# =========================================
# SUBMIT CITIZEN COMPLAINT
# =========================================


@app.route("/submit-complaint", methods=["GET", "POST"])
def submit_complaint():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

    finally:
        connection.close()

    if not user:
        session.clear()
        flash("Please log in again.", "warning")
        return redirect(url_for("login"))

    if user["role"] != "citizen":
        flash("You are not authorized to submit complaints.", "danger")
        return redirect(url_for("home"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()

        image = request.files.get("image")
        image_filename = None

        if not title or not category or not description or not location:
            flash("Please fill in all required fields.", "danger")
            return redirect(url_for("submit_complaint"))

        if (
            len(title) > 150
            or len(location) > 255
            or len(description) < 10
        ):
            flash("Please check the complaint details.", "danger")
            return redirect(url_for("submit_complaint"))

        # Handle optional image
        if image and image.filename:

            if not allowed_file(image.filename):
                flash(
                    "Only JPG, JPEG, PNG and WebP images are allowed.",
                    "danger"
                )
                return redirect(url_for("submit_complaint"))

            original_name = secure_filename(image.filename)

            if "." not in original_name:
                flash("Invalid image filename.", "danger")
                return redirect(url_for("submit_complaint"))

            extension = original_name.rsplit(".", 1)[1].lower()

            try:
                with Image.open(image.stream) as uploaded_image:

                    actual_format = uploaded_image.format
                    uploaded_image.verify()

                allowed_formats = {
                    "jpg": "JPEG",
                    "jpeg": "JPEG",
                    "png": "PNG",
                    "webp": "WEBP"
                }

                if actual_format != allowed_formats.get(extension):
                    flash(
                        "Image content does not match its file extension.",
                        "danger"
                    )
                    return redirect(url_for("submit_complaint"))

                image.stream.seek(0)

            except (UnidentifiedImageError, OSError, ValueError):
                flash(
                    "Please upload a valid image file.",
                    "danger"
                )
                return redirect(url_for("submit_complaint"))

            os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

            image_filename = f"uploads/{uuid.uuid4().hex}.{extension}"

            image_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                os.path.basename(image_filename)
            )

            image.save(image_path)

        connection = get_db_connection()

        try:
            cursor = connection.execute(
                """
                INSERT INTO complaints
                (citizen_id, title, category, description, location, image)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session["user_id"],
                    title,
                    category,
                    description,
                    location,
                    image_filename
                )
            )

            complaint_id = cursor.lastrowid

            connection.execute(
                """
                INSERT INTO complaint_updates
                (complaint_id, updated_by, status, message)
                VALUES (?, ?, ?, ?)
                """,
                (
                    complaint_id,
                    session["user_id"],
                    "Pending",
                    "Complaint submitted successfully."
                )
            )

            connection.commit()

            flash(
                "Your complaint has been submitted successfully!",
                "success"
            )

            return redirect(url_for("citizen_dashboard"))

        except sqlite3.Error:

            connection.rollback()

            if image_filename:
                image_path = os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    os.path.basename(image_filename)
                )

                if os.path.exists(image_path):
                    os.remove(image_path)

            flash(
                "Something went wrong. Please try again.",
                "danger"
            )

            return redirect(url_for("submit_complaint"))

        finally:
            connection.close()

    return render_template("submit_complaint.html")
# =========================================
# VIEW ALL CITIZEN COMPLAINTS
# =========================================


@app.route("/my-complaints")
def my_complaints():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "citizen":
            flash("You are not authorized to access this page.", "danger")
            return redirect(url_for("home"))

        complaints = connection.execute(
            """
            SELECT * FROM complaints
            WHERE citizen_id = ?
            ORDER BY created_at DESC
            """,
            (session["user_id"],)
        ).fetchall()

    finally:
        connection.close()

    return render_template(
        "my_complaints.html",
        complaints=complaints
    )


# =========================================
# VIEW INDIVIDUAL COMPLAINT DETAILS
# =========================================


@app.route("/complaint/<int:complaint_id>")
def complaint_details(complaint_id):

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "citizen":
            flash("You are not authorized to access this page.", "danger")
            return redirect(url_for("home"))

        complaint = connection.execute(
            """
            SELECT
                complaints.*,
                users.name AS officer_name
            FROM complaints
            LEFT JOIN users
                ON complaints.assigned_officer_id = users.id
            WHERE complaints.id = ?
            AND complaints.citizen_id = ?
            """,
            (complaint_id, session["user_id"])
        ).fetchone()

        if complaint:

            progress_history = connection.execute(
                """
                SELECT
                    complaint_updates.*,
                    users.name AS updated_by_name
                FROM complaint_updates
                LEFT JOIN users
                    ON complaint_updates.updated_by = users.id
                WHERE complaint_updates.complaint_id = ?
                ORDER BY complaint_updates.created_at DESC
                """
            , (complaint_id,)).fetchall()

        else:
            progress_history = []

    finally:
        connection.close()

    if not complaint:
        flash("Complaint not found.", "danger")
        return redirect(url_for("my_complaints"))

    return render_template(
        "complaint_details.html",
        complaint=complaint,
        progress_history=progress_history
    )


# =========================================
# CITIZEN LOGOUT
# =========================================

@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("home"))

# =========================================
# ADMIN DASHBOARD
# =========================================


@app.route("/admin-dashboard")
def admin_dashboard():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()

    try:

        user = conn.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "admin":
            flash("Access denied. Admin only.", "danger")
            return redirect(url_for("home"))

        total_complaints = conn.execute(
            "SELECT COUNT(*) FROM complaints"
        ).fetchone()[0]

        pending_complaints = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE status = 'Pending'"
        ).fetchone()[0]

        in_progress_complaints = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE status = 'In Progress'"
        ).fetchone()[0]

        resolved_complaints = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE status = 'Resolved'"
        ).fetchone()[0]

        recent_complaints = conn.execute(
            """
            SELECT complaints.*, users.name AS citizen_name
            FROM complaints
            JOIN users ON complaints.citizen_id = users.id
            ORDER BY complaints.created_at DESC
            LIMIT 5
            """
        ).fetchall()

    finally:
        conn.close()

    return render_template(
        "admin_dashboard.html",
        total_complaints=total_complaints,
        pending_complaints=pending_complaints,
        in_progress_complaints=in_progress_complaints,
        resolved_complaints=resolved_complaints,
        recent_complaints=recent_complaints
    )


# =========================================
# ADMIN - MANAGE ALL COMPLAINTS
# =========================================


@app.route("/admin/complaints")
def manage_complaints():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "admin":
            flash("Access denied. Admin only.", "danger")
            return redirect(url_for("home"))

        search = request.args.get("search", "").strip()
        status = request.args.get("status", "").strip()
        priority = request.args.get("priority", "").strip()

        query = """
            SELECT
                complaints.*,
                users.name AS citizen_name
            FROM complaints
            JOIN users ON complaints.citizen_id = users.id
            WHERE 1 = 1
        """

        params = []

        # Search by exact complaint ID or partial location
        if search:

            if search.isdigit():
                query += " AND complaints.id = ?"
                params.append(int(search))

            else:
                query += " AND complaints.location LIKE ?"
                params.append(f"%{search}%")

        # Filter by status
        if status:
            query += " AND complaints.status = ?"
            params.append(status)

        # Filter by priority
        if priority:
            query += " AND complaints.priority = ?"
            params.append(priority)

        query += " ORDER BY complaints.created_at DESC"

        complaints = connection.execute(
            query, params
        ).fetchall()

    finally:
        connection.close()

    return render_template(
        "manage_complaints.html",
        complaints=complaints
    )

@app.route("/admin/complaint/<int:complaint_id>")
def admin_complaint_details(complaint_id):

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "admin":
            flash("Access denied. Admin only.", "danger")
            return redirect(url_for("home"))

        complaint = connection.execute(
            """
            SELECT complaints.*,
                   users.name AS citizen_name
            FROM complaints
            JOIN users ON complaints.citizen_id = users.id
            WHERE complaints.id = ?
            """,
            (complaint_id,)
        ).fetchone()

        if complaint is None:
            flash("Complaint not found.", "danger")
            return redirect(url_for("manage_complaints"))

        departments = connection.execute(
            """
            SELECT * FROM departments
            WHERE status = 'Active'
            ORDER BY name
            """
        ).fetchall()

        officers = connection.execute(
            """
            SELECT id, name FROM users
            WHERE role = 'officer'
            ORDER BY name
            """
        ).fetchall()

        progress_history = connection.execute(
            """
            SELECT complaint_updates.*,
                   users.name AS updated_by_name
            FROM complaint_updates
            LEFT JOIN users ON complaint_updates.updated_by = users.id
            WHERE complaint_updates.complaint_id = ?
            ORDER BY complaint_updates.created_at DESC
            """,
            (complaint_id,)
        ).fetchall()

    finally:
        connection.close()

    return render_template(
        "admin_complaint_details.html",
        complaint=complaint,
        departments=departments,
        officers=officers,
        progress_history=progress_history
    )



@app.route("/admin/complaint/<int:complaint_id>/update", methods=["POST"])
def admin_update_complaint(complaint_id):

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        # Verify administrator role
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "admin":
            flash("Access denied. Admin only.", "danger")
            return redirect(url_for("home"))

        # Get form data
        status = request.form.get("status", "").strip()
        department_id = request.form.get("department_id", "").strip()
        assigned_officer_id = request.form.get("assigned_officer_id", "").strip()
        message = request.form.get("message", "").strip()

        allowed_statuses = ["Pending", "In Progress", "Resolved"]

        if status not in allowed_statuses:
            flash("Invalid complaint status.", "danger")
            return redirect(url_for(
                "admin_complaint_details",
                complaint_id=complaint_id
            ))

        # Check complaint existence
        complaint = connection.execute(
            "SELECT id FROM complaints WHERE id = ?",
            (complaint_id,)
        ).fetchone()

        if complaint is None:
            flash("Complaint not found.", "danger")
            return redirect(url_for("manage_complaints"))

        # Validate department ID
        try:
            department_id = int(department_id) if department_id else None
            assigned_officer_id = int(assigned_officer_id) if assigned_officer_id else None

        except ValueError:
            flash("Invalid department or officer selection.", "danger")
            return redirect(url_for(
                "admin_complaint_details",
                complaint_id=complaint_id
            ))

        if department_id is not None:
            department = connection.execute(
                """
                SELECT id FROM departments
                WHERE id = ? AND status = 'Active'
                """,
                (department_id,)
            ).fetchone()

            if not department:
                flash("Please select a valid active department.", "danger")
                return redirect(url_for(
                    "admin_complaint_details",
                    complaint_id=complaint_id
                ))

        # Validate assigned officer
        if assigned_officer_id is not None:
            officer = connection.execute(
                """
                SELECT id FROM users
                WHERE id = ? AND role = 'officer'
                """,
                (assigned_officer_id,)
            ).fetchone()

            if not officer:
                flash("Please select a valid officer.", "danger")
                return redirect(url_for(
                    "admin_complaint_details",
                    complaint_id=complaint_id
                ))

        # Update complaint
        connection.execute(
            """
            UPDATE complaints
            SET status = ?,
                department_id = ?,
                assigned_officer_id = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                status,
                department_id,
                assigned_officer_id,
                complaint_id
            )
        )

        # Save progress history
        connection.execute(
            """
            INSERT INTO complaint_updates
            (complaint_id, updated_by, status, message)
            VALUES (?, ?, ?, ?)
            """,
            (
                complaint_id,
                session["user_id"],
                status,
                message
            )
        )

        connection.commit()

        flash("Complaint updated successfully!", "success")

    except Exception:
        connection.rollback()
        flash(
            "Unable to update complaint. Please check the details.",
            "danger"
        )

    finally:
        connection.close()

    return redirect(url_for(
        "admin_complaint_details",
        complaint_id=complaint_id
    ))



@app.route("/admin/departments", methods=["GET", "POST"])
def manage_departments():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        # Verify administrator role
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "admin":
            flash("Access denied. Admin only.", "danger")
            return redirect(url_for("home"))

        # Handle department form
        if request.method == "POST":

            name = request.form.get("name", "").strip()
            description = request.form.get("description", "").strip()

            if not name:
                flash("Department name is required.", "danger")

            elif len(name) > 100:
                flash("Department name cannot exceed 100 characters.", "danger")

            elif len(description) > 500:
                flash("Description cannot exceed 500 characters.", "danger")

            else:
                try:
                    connection.execute(
                        """
                        INSERT INTO departments (name, description, status)
                        VALUES (?, ?, 'Active')
                        """,
                        (name, description)
                    )

                    connection.commit()
                    flash("Department added successfully!", "success")

                except sqlite3.IntegrityError:
                    connection.rollback()
                    flash("This department already exists.", "danger")

        # Fetch departments
        departments = connection.execute(
            """
            SELECT * FROM departments
            ORDER BY id DESC
            """
        ).fetchall()

    finally:
        connection.close()

    return render_template(
        "manage_departments.html",
        departments=departments
    )



@app.route("/admin/officers", methods=["GET", "POST"])
def manage_officers():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        # Verify administrator role
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "admin":
            flash("Access denied. Admin only.", "danger")
            return redirect(url_for("home"))

        # Handle officer registration
        if request.method == "POST":

            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            password = request.form.get("password", "")

            if not name or not email or not phone or not password:
                flash("Please fill in all fields.", "danger")

            elif len(name) > 100:
                flash("Officer name cannot exceed 100 characters.", "danger")

            elif len(email) > 150:
                flash("Email cannot exceed 150 characters.", "danger")

            elif len(phone) > 20:
                flash("Phone number cannot exceed 20 characters.", "danger")

            elif len(password) < 12:
                flash("Password must contain at least 12 characters.", "danger")

            elif len(password) > 128:
                flash("Password cannot exceed 128 characters.", "danger")

            else:
                try:
                    password_hash = generate_password_hash(password)

                    connection.execute(
                        """
                        INSERT INTO users
                        (name, email, phone, password_hash, role)
                        VALUES (?, ?, ?, ?, 'officer')
                        """,
                        (name, email, phone, password_hash)
                    )

                    connection.commit()
                    flash("Officer added successfully!", "success")

                except sqlite3.IntegrityError:
                    connection.rollback()
                    flash(
                        "An account with this email already exists.",
                        "danger"
                    )

                except sqlite3.Error:
                    connection.rollback()
                    flash("Unable to add officer. Please try again.", "danger")

        # Fetch all officers
        officers = connection.execute(
            """
            SELECT id, name, email, phone
            FROM users
            WHERE role = 'officer'
            ORDER BY id DESC
            """
        ).fetchall()

    finally:
        connection.close()

    return render_template(
        "manage_officers.html",
        officers=officers
    )



@app.route("/admin/officer/<int:officer_id>/edit", methods=["GET", "POST"])
def edit_officer(officer_id):

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        # Verify administrator role
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "admin":
            flash("Access denied. Admin only.", "danger")
            return redirect(url_for("home"))

        # Find officer
        officer = connection.execute(
            """
            SELECT id, name, email, phone
            FROM users
            WHERE id = ? AND role = 'officer'
            """,
            (officer_id,)
        ).fetchone()

        if officer is None:
            flash("Officer not found.", "danger")
            return redirect(url_for("manage_officers"))

        # Handle officer update
        if request.method == "POST":

            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()

            if not name or not email or not phone:
                flash("Please fill in all fields.", "danger")

            elif len(name) > 100:
                flash("Officer name cannot exceed 100 characters.", "danger")

            elif len(email) > 150:
                flash("Email cannot exceed 150 characters.", "danger")

            elif len(phone) > 20:
                flash("Phone number cannot exceed 20 characters.", "danger")

            else:
                try:
                    connection.execute(
                        """
                        UPDATE users
                        SET name = ?, email = ?, phone = ?
                        WHERE id = ? AND role = 'officer'
                        """,
                        (name, email, phone, officer_id)
                    )

                    connection.commit()

                    flash(
                        "Officer details updated successfully!",
                        "success"
                    )

                    return redirect(url_for("manage_officers"))

                except sqlite3.IntegrityError:
                    connection.rollback()
                    flash(
                        "This email address is already registered.",
                        "danger"
                    )

                except sqlite3.Error:
                    connection.rollback()
                    flash(
                        "Unable to update officer details. Please try again.",
                        "danger"
                    )

    finally:
        connection.close()

    return render_template(
        "edit_officer.html",
        officer=officer
    )



@app.route("/admin/officer/<int:officer_id>/delete", methods=["POST"])
def delete_officer(officer_id):

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        # Verify administrator role
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "admin":
            flash("Access denied. Admin only.", "danger")
            return redirect(url_for("home"))

        # Check whether officer exists
        officer = connection.execute(
            """
            SELECT id FROM users
            WHERE id = ? AND role = 'officer'
            """,
            (officer_id,)
        ).fetchone()

        if officer is None:
            flash("Officer not found.", "danger")

        else:

            # Check assigned complaints
            assigned = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM complaints
                WHERE assigned_officer_id = ?
                """,
                (officer_id,)
            ).fetchone()["total"]

            if assigned > 0:
                flash(
                    "This officer has assigned complaints. "
                    "Reassign those complaints before deleting.",
                    "warning"
                )

            else:

                connection.execute(
                    """
                    DELETE FROM users
                    WHERE id = ? AND role = 'officer'
                    """,
                    (officer_id,)
                )

                connection.commit()

                flash("Officer deleted successfully!", "success")

    except sqlite3.Error:
        connection.rollback()
        flash("Unable to delete officer. Please try again.", "danger")

    finally:
        connection.close()

    return redirect(url_for("manage_officers"))


@app.route("/officer-dashboard")
def officer_dashboard():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:

        # Verify officer role
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("Please log in again.", "warning")
            return redirect(url_for("login"))

        if user["role"] != "officer":
            flash("Access denied. Officers only.", "danger")
            return redirect(url_for("home"))

        officer_id = session["user_id"]

        # Fetch complaints assigned to this officer
        complaints = connection.execute(
            """
            SELECT complaints.*, departments.name AS department_name
            FROM complaints
            LEFT JOIN departments
                ON complaints.department_id = departments.id
            WHERE complaints.assigned_officer_id = ?
            ORDER BY complaints.created_at DESC
            """,
            (officer_id,)
        ).fetchall()

        # Calculate complaint statistics
        total_complaints = len(complaints)

        pending_complaints = sum(
            1 for c in complaints if c["status"] == "Pending"
        )

        in_progress_complaints = sum(
            1 for c in complaints if c["status"] == "In Progress"
        )

        resolved_complaints = sum(
            1 for c in complaints if c["status"] == "Resolved"
        )

    finally:
        connection.close()

    return render_template(
        "officer_dashboard.html",
        complaints=complaints,
        total_complaints=total_complaints,
        pending_complaints=pending_complaints,
        in_progress_complaints=in_progress_complaints,
        resolved_complaints=resolved_complaints
    )


@app.route("/officer/complaint/<int:complaint_id>")
def officer_complaint_details(complaint_id):

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        # Verify officer role directly from the database
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user or user["role"] != "officer":
            flash("Access denied. Officers only.", "danger")
            return redirect(url_for("login"))

        # Fetch only complaints assigned to this officer
        complaint = connection.execute("""
            SELECT complaints.*,
                   departments.name AS department_name
            FROM complaints
            LEFT JOIN departments
                ON complaints.department_id = departments.id
            WHERE complaints.id = ?
            AND complaints.assigned_officer_id = ?
        """, (complaint_id, session["user_id"])).fetchone()

        if not complaint:
            flash("Complaint not found or not assigned to you.", "danger")
            return redirect(url_for("officer_dashboard"))

        # Fetch complaint progress history
        progress_history = connection.execute("""
            SELECT complaint_updates.*,
                   users.name AS updated_by_name
            FROM complaint_updates
            LEFT JOIN users
                ON complaint_updates.updated_by = users.id
            WHERE complaint_updates.complaint_id = ?
            ORDER BY complaint_updates.created_at DESC
        """, (complaint_id,)).fetchall()

    finally:
        connection.close()

    return render_template(
        "officer_complaint_details.html",
        complaint=complaint,
        progress_history=progress_history
    )

@app.route("/officer/complaint/<int:complaint_id>/update", methods=["POST"])
def officer_update_complaint(complaint_id):

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        # Verify officer role directly from the database
        officer = connection.execute("""
            SELECT id
            FROM users
            WHERE id = ?
            AND role = 'officer'
        """, (session["user_id"],)).fetchone()

        if not officer:
            session.clear()
            flash("Access denied. Officers only.", "danger")
            return redirect(url_for("login"))

        status = request.form.get("status", "").strip()
        message = request.form.get("message", "").strip()

        allowed_statuses = ["Pending", "In Progress", "Resolved"]

        if status not in allowed_statuses or not message:
            flash(
                "Please select a valid status and enter work remarks.",
                "danger"
            )
            return redirect(url_for(
                "officer_complaint_details",
                complaint_id=complaint_id
            ))

        # Verify that this complaint belongs to the logged-in officer
        complaint = connection.execute("""
            SELECT id
            FROM complaints
            WHERE id = ?
            AND assigned_officer_id = ?
        """, (complaint_id, session["user_id"])).fetchone()

        if not complaint:
            flash("Complaint not found or not assigned to you.", "danger")
            return redirect(url_for("officer_dashboard"))

        # Update complaint status
        connection.execute("""
            UPDATE complaints
            SET status = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND assigned_officer_id = ?
        """, (status, complaint_id, session["user_id"]))

        # Save complaint progress history
        connection.execute("""
            INSERT INTO complaint_updates
            (complaint_id, updated_by, status, message)
            VALUES (?, ?, ?, ?)
        """, (complaint_id, session["user_id"], status, message))

        connection.commit()

        flash("Complaint updated successfully!", "success")

    except sqlite3.Error:
        connection.rollback()
        flash("A database error occurred. Please try again.", "danger")

    finally:
        connection.close()

    return redirect(url_for(
        "officer_complaint_details",
        complaint_id=complaint_id
    ))

@app.route("/admin/analytics")
def analytics():

    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        # Verify admin role directly from the database
        admin = connection.execute("""
            SELECT id
            FROM users
            WHERE id = ?
            AND role = 'admin'
        """, (session["user_id"],)).fetchone()

        if not admin:
            session.clear()
            flash("Access denied. Admins only.", "danger")
            return redirect(url_for("login"))

        # Overall complaint statistics
        stats = connection.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
                SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved
            FROM complaints
        """).fetchone()

        # Category-wise complaints
        category_data = connection.execute("""
            SELECT
                category,
                COUNT(*) AS total
            FROM complaints
            GROUP BY category
            ORDER BY total DESC
        """).fetchall()

        # Frequently reported locations
        hotspots = connection.execute("""
            SELECT
                location,
                COUNT(*) AS total
            FROM complaints
            GROUP BY location
            ORDER BY total DESC
            LIMIT 5
        """).fetchall()

        # Monthly complaint trends
        trends = connection.execute("""
            SELECT
                strftime('%Y-%m', created_at) AS period,
                COUNT(*) AS total
            FROM complaints
            GROUP BY strftime('%Y-%m', created_at)
            ORDER BY period DESC
            LIMIT 6
        """).fetchall()

    finally:
        connection.close()

    return render_template(
        "analytics.html",
        stats=stats,
        category_data=category_data,
        hotspots=hotspots,
        trends=trends
    )
# =========================================
# RUN CITYFIX APPLICATION
# =========================================

if __name__ == "__main__":
    create_tables()
    app.run(debug=False)