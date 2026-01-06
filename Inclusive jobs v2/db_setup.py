import sqlite3

conn = sqlite3.connect("database.db")
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    email TEXT,
    password TEXT,
    role TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    description TEXT,
    location TEXT,
    suitable_for TEXT,
    employer_id INTEGER
)
""")

cur.execute("""
    SELECT 
        users.name,
        jobs.title,
        applications.medical_certificate
    FROM applications
    JOIN users ON users.id = applications.user_id
    JOIN jobs ON jobs.id = applications.job_id
""")



conn.commit()
conn.close()

print("Database setup complete")
