# database.py
import sqlite3

DB_NAME = "jobs.db"

# ---------- Database Setup ----------
def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                company TEXT,
                location TEXT,
                description TEXT,
                UNIQUE(title, company, location)
            )
        """)
        # Create saved_jobs table for persistent storage
        c.execute("""
            CREATE TABLE IF NOT EXISTS saved_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                job_id INTEGER,
                title TEXT,
                company TEXT,
                location TEXT,
                description TEXT,
                saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(username, title, company, location)
            )
        """)
        conn.commit()

# ---------- Insert / Update ----------
def save_jobs(jobs):
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        for job in jobs:
            title = job.get("title")
            company = job.get("company")
            location = job.get("location")
            description = job.get("description", "")

            c.execute("""
                INSERT OR IGNORE INTO jobs (title, company, location, description)
                VALUES (?, ?, ?, ?)
            """, (title, company, location, description))
        conn.commit()

# ---------- Query Helpers ----------
def get_all_jobs():
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM jobs ORDER BY id DESC")
        rows = c.fetchall()
        return [dict(row) for row in rows]

def get_job_by_id(job_id):
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        row = c.fetchone()
        return dict(row) if row else None

# ---------- Saved Jobs Functions ----------
def save_user_job(username, job_data):
    """Save a job for a user"""
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        try:
            c.execute("""
                INSERT OR IGNORE INTO saved_jobs (username, job_id, title, company, location, description)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                username,
                job_data.get("id"),
                job_data.get("title"),
                job_data.get("company"),
                job_data.get("location"),
                job_data.get("description", "")
            ))
            conn.commit()
            return c.rowcount > 0
        except Exception:
            return False

def unsave_user_job(username, job_id):
    """Remove a saved job for a user"""
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute("DELETE FROM saved_jobs WHERE username = ? AND id = ?", (username, job_id))
        conn.commit()
        return c.rowcount > 0

def get_saved_jobs(username):
    """Get all saved jobs for a user"""
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM saved_jobs WHERE username = ? ORDER BY saved_at DESC", (username,))
        rows = c.fetchall()
        return [dict(row) for row in rows]

def is_job_saved(username, title, company, location):
    """Check if a job is already saved by the user"""
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute("""
            SELECT id FROM saved_jobs 
            WHERE username = ? AND title = ? AND company = ? AND location = ?
        """, (username, title, company, location))
        return c.fetchone() is not None
