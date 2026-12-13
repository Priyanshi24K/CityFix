# CityFix – A Web-Based Civic Complaint Management System

## Project Overview

CityFix is a web-based Civic Complaint Management System designed to make the process of reporting and managing public complaints easier and more organized.

The system allows citizens to submit complaints related to civic issues, while administrators can manage complaints and assign them to officers. Officers can view their assigned complaints, update their progress, and add work remarks.

The main objective of CityFix is to improve communication, complaint tracking, and management of civic issues through a centralized web application.

## Key Features

### Citizen Module
- Citizen registration and login.
- Submit new civic complaints.
- Upload images related to complaints.
- View submitted complaints.
- Track complaint status.
- View complaint details and update history.

### Admin Module
- Admin login and dashboard.
- View and manage all complaints.
- Search and filter complaints.
- Assign complaints to officers.
- Manage departments.
- Add, edit, and manage officers.
- Update complaint status and priority.
- View complaint analytics.

### Officer Module
- Officer login and dashboard.
- View assigned complaints.
- Access complaint details.
- Update complaint status.
- Add work remarks.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Flask | Web application framework |
| HTML5 | Web page structure |
| CSS3 | Styling and design |
| JavaScript | Frontend functionality |
| Bootstrap 5 | Responsive UI components |
| SQLite | Database management |
| Pillow | Image validation |
| Flask-WTF | CSRF protection |
| GitHub | Source code management |

## Project Structure

```text
CityFix/
│
├── app/
│   ├── static/
│   │   ├── css/
│   │   ├── js/
│   │   └── uploads/
│   │
│   ├── templates/
│   └── database.py
│
├── create_admin.py
├── requirements.txt
├── run.py
├── .gitignore
└── README.md
```

## Installation and Setup

Follow these steps to run CityFix locally.

**1. Clone the repository**

```bash
git clone https://github.com/Priy​​anshi24K/CityFix.git
```

**2. Open the project directory**

```bash
cd CityFix
```

**3. Create a virtual environment**

```bash
python -m venv .venv
```

**4. Activate the virtual environment**

For Windows:

```bash
.venv\Scripts\activate
```

**5. Install the required dependencies**

```bash
pip install -r requirements.txt
```

**6. Configure environment variables**

Create a `.env` file in the project root directory and add a secure secret key:

```text
CITYFIX_SECRET_KEY=your-secret-key
```

Use your own secret key and do not upload the `.env` file to GitHub.

**7. Run the application**

```bash
python run.py
```

**8. Open the application**

Visit the following address in your browser:

```text
http://127.0.0.1:5000
```

## Security Features

- Password hashing.
- Role-based access control.
- CSRF protection.
- Secure session cookie settings.
- Image file validation.
- File upload size restrictions.
- Environment-based secret key configuration.

## Project Objective

CityFix aims to provide a simple and organized platform for citizens, administrators, and officers to manage civic complaints and improve the complaint resolution process.

## Repository

GitHub: https://github.com/Priy​​anshi24K/CityFix

---

**Project Name:** CityFix  
**Project Type:** BCA Major Project  
**Category:** Web-Based Application  
**Development Stack:** Python, Flask, HTML, CSS, JavaScript and SQLite
