from flask import Flask, render_template, request, redirect, session, send_from_directory
import sqlite3
import os
from werkzeug.utils import secure_filename

# ===============================
# CREATE APP
# ===============================
app = Flask(__name__)
app.secret_key = "inclusive_jobs_secret"

# ===============================
# UPLOAD CONFIG
# ===============================
UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ===============================
# DATABASE FUNCTION
# ===============================
def get_db():
    db_path = os.path.join(os.path.dirname(__file__), "database.db")
    print("USING DATABASE:", db_path)
    return sqlite3.connect(db_path)

# ===============================
# HOME
# ===============================
@app.route("/")
def home():
    return render_template("index.html")

# ===============================
# SERVE UPLOADED FILES
# ===============================
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

# ===============================
# SIGNUP
# ===============================
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        role = request.form["role"]

        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO users (name, email, password, role)
            VALUES (?, ?, ?, ?)
        """, (name, email, password, role))
        conn.commit()
        conn.close()

        return redirect("/login")

    return render_template("signup.html")

# ===============================
# LOGIN
# ===============================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT id, name, role FROM users
            WHERE email=? AND password=?
        """, (email, password))
        user = cur.fetchone()
        conn.close()

        if user:
            session["user_id"] = user[0]
            session["name"] = user[1]
            session["role"] = user[2]

            if user[2] == "Employer":
              return redirect("/employer")
            elif user[2] == "Admin":
              return redirect("/admin")
            else:
              return redirect("/jobseeker")


        return "Invalid login"

    return render_template("login.html")

# ===============================
# JOB SEEKER DASHBOARD
# ===============================
@app.route("/jobseeker")
def jobseeker():
    if "user_id" not in session:
        return redirect("/login")

    return render_template("jobseeker.html")


# ===============================
# EMPLOYER DASHBOARD
# ===============================
@app.route("/employer")
def employer():
    if "user_id" not in session:
        return redirect("/login")

    return render_template("employer.html")


# ===============================
# POST JOB
# ===============================
@app.route("/post-job", methods=["GET", "POST"])
def post_job():
    if "user_id" not in session or session.get("role") != "Employer":
        return redirect("/login")

    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        location = request.form["location"]
        suitable_for = request.form["suitable_for"]

        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO jobs (title, description, location, suitable_for, employer_id)
            VALUES (?, ?, ?, ?, ?)
        """, (title, description, location, suitable_for, session["user_id"]))
        conn.commit()
        conn.close()

        return redirect("/employer")

    return render_template("post_job.html")

# ===============================
# VIEW JOBS
# ===============================
@app.route("/jobs")
def jobs():
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()
    cur = conn.cursor()

    # Get jobs
    cur.execute("""
        SELECT id, title, description, location, suitable_for
        FROM jobs
    """)
    jobs = cur.fetchall()

    # Get applied job IDs for this user
    cur.execute("""
        SELECT job_id FROM applications
        WHERE user_id = ?
    """, (session["user_id"],))
    applied_jobs = [row[0] for row in cur.fetchall()]

    conn.close()

    return render_template(
        "jobs.html",
        jobs=jobs,
        applied_jobs=applied_jobs
    )


# ===============================
# APPLY JOB
# ===============================

@app.route("/apply", methods=["POST"])
def apply():
    if "user_id" not in session or session.get("role") != "Job Seeker":
        return redirect("/login")

    job_id = request.form["job_id"]
    certificate = request.files["certificate"]

    conn = get_db()
    cur = conn.cursor()

    # 🔒 CHECK IF ALREADY APPLIED
    cur.execute("""
        SELECT id FROM applications
        WHERE user_id = ? AND job_id = ?
    """, (session["user_id"], job_id))

    if cur.fetchone():
        conn.close()
        return redirect("/jobs")

    # ✅ SAVE FILE ONLY IF NOT APPLIED
    filename = secure_filename(certificate.filename)
    path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    certificate.save(path)

    # ✅ INSERT APPLICATION
    cur.execute("""
        INSERT INTO applications (user_id, job_id, medical_certificate)
        VALUES (?, ?, ?)
    """, (session["user_id"], job_id, filename))

    conn.commit()
    conn.close()

    return redirect("/jobs")


# ===============================
# VIEW APPLICATIONS (EMPLOYER)
# ===============================
@app.route("/applications")
def applications():
    if "user_id" not in session or session["role"] != "Employer":
        return redirect("/login")

    employer_id = session["user_id"]

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT 
            u.name,
            j.title,
            a.medical_certificate,
            a.status,
            a.id
        FROM applications a
        JOIN users u ON a.user_id = u.id
        JOIN jobs j ON a.job_id = j.id
        WHERE j.employer_id = ?
    """, (employer_id,))
    applications = cur.fetchall()
    conn.close()

    return render_template("applications.html", applications=applications)

# ===============================
# MY APPLICATIONS (JOB SEEKER)
# ===============================
@app.route("/my-applications")
def my_applications():
    if "user_id" not in session or session["role"] != "Job Seeker":
        return redirect("/login")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT j.title, j.location, a.status, a.medical_certificate
        FROM applications a
        JOIN jobs j ON a.job_id = j.id
        WHERE a.user_id = ?
    """, (session["user_id"],))
    applications = cur.fetchall()
    conn.close()

    return render_template("my_applications.html", applications=applications)

# ===============================
# UPDATE STATUS (APPROVE / REJECT) ✅ POST ONLY
# ===============================
@app.route("/update-status/<int:app_id>/<status>")
def update_status(app_id, status):
    if "user_id" not in session or session["role"] != "Employer":
        return redirect("/login")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        UPDATE applications
        SET status = ?
        WHERE id = ?
    """, (status, app_id))

    conn.commit()
    conn.close()

    return redirect("/applications")


@app.route("/admin")
def admin():
    if "user_id" not in session or session.get("role") != "Admin":
        return redirect("/login")

    conn = get_db()
    cur = conn.cursor()

    # ===== DASHBOARD COUNTS =====
    cur.execute("SELECT COUNT(*) FROM users")
    total_users = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM jobs")
    total_jobs = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM applications")
    total_applications = cur.fetchone()[0]

    # ===== USERS LIST =====
    cur.execute("""
        SELECT id, name, email, role
        FROM users
    """)
    users = cur.fetchall()

    # ===== JOBS LIST =====
    cur.execute("""
        SELECT jobs.id, jobs.title, users.name
        FROM jobs
        JOIN users ON jobs.employer_id = users.id
    """)
    jobs = cur.fetchall()

    # ===== APPLICATIONS LIST =====
    cur.execute("""
        SELECT users.name, jobs.title, applications.status
        FROM applications
        JOIN users ON applications.user_id = users.id
        JOIN jobs ON applications.job_id = jobs.id
    """)
    applications = cur.fetchall()

    conn.close()

    return render_template(
        "admin.html",
        total_users=total_users,
        total_jobs=total_jobs,
        total_applications=total_applications,
        users=users,
        jobs=jobs,
        applications=applications
    )


@app.route("/admin/delete-user/<int:user_id>")
def delete_user(user_id):
    if "user_id" not in session or session["role"] != "Admin":
        return redirect("/login")

    # ❌ Prevent admin from deleting themselves
    if user_id == session["user_id"]:
        return redirect("/admin")

    conn = get_db()
    cur = conn.cursor()

    # Delete applications by user
    cur.execute("DELETE FROM applications WHERE user_id = ?", (user_id,))

    # Delete jobs posted by user
    cur.execute("DELETE FROM jobs WHERE employer_id = ?", (user_id,))

    # Delete user
    cur.execute("DELETE FROM users WHERE id = ?", (user_id,))

    conn.commit()
    conn.close()

    return redirect("/admin")

@app.route("/admin")
def admin_dashboard():
    if "user_id" not in session or session["role"] != "Admin":
        return redirect("/login")

    conn = get_db()
    cur = conn.cursor()

    # USERS
    cur.execute("SELECT COUNT(*) FROM users")
    total_users = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM users WHERE role='Employer'")
    total_employers = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM users WHERE role='Job Seeker'")
    total_jobseekers = cur.fetchone()[0]

    # JOBS
    cur.execute("SELECT COUNT(*) FROM jobs")
    total_jobs = cur.fetchone()[0]

    # APPLICATIONS
    cur.execute("SELECT COUNT(*) FROM applications")
    total_applications = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM applications WHERE status='Pending'")
    pending = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM applications WHERE status='Approved'")
    approved = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM applications WHERE status='Rejected'")
    rejected = cur.fetchone()[0]

    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_employers=total_employers,
        total_jobseekers=total_jobseekers,
        total_jobs=total_jobs,
        total_applications=total_applications,
        pending=pending,
        approved=approved,
        rejected=rejected
    )


@app.route("/admin/delete-job/<int:job_id>")
def admin_delete_job(job_id):
    if "user_id" not in session or session["role"] != "Admin":
        return redirect("/login")

    conn = get_db()
    cur = conn.cursor()

    # delete applications of this job
    cur.execute("DELETE FROM applications WHERE job_id = ?", (job_id,))

    # delete job
    cur.execute("DELETE FROM jobs WHERE id = ?", (job_id,))

    conn.commit()
    conn.close()

    return redirect("/admin")


# ===============================
# LOGOUT
# ===============================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ===============================
# RUN APP
# ===============================
if __name__ == "__main__":
    app.run(debug=True)
