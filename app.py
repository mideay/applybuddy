# app.py
import os
import re
import tempfile

from flask import (
    Flask, render_template, request, make_response,
    redirect, url_for, session, jsonify
)
from werkzeug.utils import secure_filename
from openai import OpenAI
from dotenv import load_dotenv

from scraper import scrape_jobs
import json

load_dotenv()  # load .env file

app = Flask(__name__)
app.secret_key = "CHANGE_THIS_SECRET_KEY"   # change to something random in real life

JOBS_FILE = "jobs.json"

# ---------- JSON FILE OPERATIONS ----------
def load_jobs_data():
    """Load jobs data from JSON file"""
    try:
        with open(JOBS_FILE, 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        # Initialize with empty structure if file doesn't exist
        default_data = {"jobs": [], "saved_jobs": {}}
        save_jobs_data(default_data)
        return default_data

def save_jobs_data(data):
    """Save jobs data to JSON file"""
    with open(JOBS_FILE, 'w') as f:
        json.dump(data, f, indent=2)

def get_all_jobs():
    """Get all jobs from JSON file"""
    data = load_jobs_data()
    return data.get("jobs", [])

def save_jobs(new_jobs):
    """Save scraped jobs to JSON file"""
    data = load_jobs_data()
    existing_jobs = data.get("jobs", [])
    
    # Add new jobs (avoid duplicates based on title, company, location)
    existing_set = {(j.get("title"), j.get("company"), j.get("location")) for j in existing_jobs}
    
    for job in new_jobs:
        job_key = (job.get("title"), job.get("company"), job.get("location"))
        if job_key not in existing_set:
            # Generate a unique ID if not present
            if not job.get("id"):
                job["id"] = f"job_{len(existing_jobs) + 1:03d}"
            existing_jobs.append(job)
            existing_set.add(job_key)
    
    data["jobs"] = existing_jobs
    save_jobs_data(data)

def search_jobs(keyword="", location=""):
    """Search jobs from JSON based on keyword and location"""
    all_jobs = get_all_jobs()
    
    if not keyword and not location:
        return all_jobs
    
    filtered_jobs = []
    for job in all_jobs:
        keyword_match = True
        location_match = True
        
        if keyword:
            keyword_lower = keyword.lower()
            keyword_match = (
                keyword_lower in job.get("title", "").lower() or
                keyword_lower in job.get("company", "").lower() or
                keyword_lower in job.get("description", "").lower()
            )
        
        if location:
            location_lower = location.lower()
            location_match = location_lower in job.get("location", "").lower()
        
        if keyword_match and location_match:
            filtered_jobs.append(job)
    
    return filtered_jobs

def save_user_job(username, job_data):
    """Save a job for a specific user"""
    data = load_jobs_data()
    saved_jobs = data.get("saved_jobs", {})
    
    if username not in saved_jobs:
        saved_jobs[username] = []
    
    # Check if job already saved
    for saved_job in saved_jobs[username]:
        if (saved_job.get("title") == job_data.get("title") and
            saved_job.get("company") == job_data.get("company") and
            saved_job.get("location") == job_data.get("location")):
            return False  # Already saved
    
    saved_jobs[username].append(job_data)
    data["saved_jobs"] = saved_jobs
    save_jobs_data(data)
    return True

def unsave_user_job(username, job_id):
    """Remove a saved job for a specific user"""
    data = load_jobs_data()
    saved_jobs = data.get("saved_jobs", {})
    
    if username not in saved_jobs:
        return False
    
    # Filter out the job with matching ID
    original_count = len(saved_jobs[username])
    saved_jobs[username] = [j for j in saved_jobs[username] if j.get("id") != job_id]
    
    if len(saved_jobs[username]) < original_count:
        data["saved_jobs"] = saved_jobs
        save_jobs_data(data)
        return True
    
    return False

def get_saved_jobs(username):
    """Get all saved jobs for a specific user"""
    data = load_jobs_data()
    saved_jobs = data.get("saved_jobs", {})
    return saved_jobs.get(username, [])

def is_job_saved(username, title, company, location):
    """Check if a job is saved by a user"""
    saved_jobs = get_saved_jobs(username)
    for job in saved_jobs:
        if (job.get("title") == title and
            job.get("company") == company and
            job.get("location") == location):
            return True
    return False

# ---------- UTIL: CLEAN OUTPUT ----------
def clean_output(text: str) -> str:
    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
    text = text.replace(" --- ", "<br><br>")
    text = text.replace("\n", "<br>")
    return text

# ---------- HOME / JOB SEARCH ----------
@app.route("/")
def index():
    # Get search parameters from URL if present
    keyword = request.args.get("keyword", "")
    location = request.args.get("location", "")
    
    # Search jobs based on parameters
    if keyword or location:
        jobs = search_jobs(keyword, location)
    else:
        jobs = get_all_jobs()
    
    user = session.get("user")
    return render_template(
        "index.html",
        jobs=jobs,
        letter=None,
        message=None,
        match_result=None,
        user=user,
    )

@app.route("/scrape", methods=["GET"])
def scrape():
    keyword = request.args.get("keyword", "developer")
    city = request.args.get("city", "Toronto")
    postal = request.args.get("postal", "")
    location = f"{city} {postal}".strip()

    print(f"🔍 Searching for jobs: keyword='{keyword}', location='{location}'")

    # Search from existing jobs in JSON
    jobs = search_jobs(keyword, location)
    
    # Optionally, try to scrape new jobs from API
    try:
        new_jobs = scrape_jobs(keyword=keyword, city=city)
        if new_jobs:
            save_jobs(new_jobs)
            # Re-search to include new jobs
            jobs = search_jobs(keyword, location)
    except Exception as e:
        print(f"Scraping failed: {e}")
        # Continue with existing jobs from JSON

    message = None if jobs else f"⚠️ No jobs found for '{keyword}' in '{location}'. Try another search."

    return render_template(
        "index.html",
        jobs=jobs,
        letter=None,
        message=message,
        match_result=None,
        user=session.get("user"),
    )

# ---------- GENERATE COVER LETTER ----------
@app.route("/generate", methods=["POST"])
def generate():
    job_title = request.form["title"]
    company = request.form["company"]
    location = request.form["location"]

    try:
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        prompt = (
            f"Write a short professional job application letter for a {job_title} "
            f"position at {company} in {location}. Make it sound confident and polished."
        )

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
        )
        raw_text = resp.choices[0].message.content
        letter = clean_output(raw_text)

        return render_template(
            "index.html",
            jobs=get_all_jobs(),
            letter=letter,
            message=None,
            match_result=None,
            user=session.get("user"),
        )

    except Exception as e:
        return render_template(
            "index.html",
            jobs=get_all_jobs(),
            letter=f"Error generating letter: {e}",
            message=None,
            match_result=None,
            user=session.get("user"),
        )

# ---------- RESUME OPTIMIZER ----------
@app.route("/optimize", methods=["POST"])
def optimize_resume():
    job_title = request.form["title"]
    company = request.form["company"]
    location = request.form["location"]
    file = request.files.get("resume")

    if not file:
        return render_template(
            "index.html",
            jobs=get_all_jobs(),
            letter="⚠️ Please upload a resume file.",
            user=session.get("user"),
        )

    filename = secure_filename(file.filename)
    temp_path = tempfile.mktemp()
    file.save(temp_path)

    try:
        text = ""
        if filename.lower().endswith(".txt"):
            with open(temp_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        elif filename.lower().endswith(".pdf"):
            import PyPDF2
            reader = PyPDF2.PdfReader(temp_path)
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif filename.lower().endswith(".docx"):
            import docx
            doc = docx.Document(temp_path)
            text = "\n".join(p.text for p in doc.paragraphs)
        else:
            return render_template(
                "index.html",
                jobs=get_all_jobs(),
                letter="⚠️ Unsupported file format (use .txt, .pdf, or .docx).",
                user=session.get("user"),
            )

        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        prompt = (
            f"Optimize this resume for a job as '{job_title}' at '{company}' in '{location}'. "
            "Improve clarity, add strong bullet points, and include relevant keywords.\n\n"
            f"Resume:\n{text}"
        )

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
        )

        optimized = clean_output(resp.choices[0].message.content)

        return render_template(
            "index.html",
            jobs=get_all_jobs(),
            letter=optimized,
            message="✅ Resume optimized.",
            match_result=None,
            user=session.get("user"),
        )

    except Exception as e:
        return render_template(
            "index.html",
            jobs=get_all_jobs(),
            letter=f"Error optimizing resume: {e}",
            user=session.get("user"),
        )

    finally:
        try:
            os.remove(temp_path)
        except Exception:
            pass

# ---------- MATCH SCORE ----------
@app.route("/match_score", methods=["POST"])
def match_score():
    resume_file = request.files.get("resume")
    job_title = request.form.get("title", "").strip()
    company = request.form.get("company", "").strip()
    location = request.form.get("location", "").strip()
    job_desc = request.form.get("description", "").strip()

    if not resume_file or not job_desc:
        return render_template(
            "index.html",
            jobs=get_all_jobs(),
            letter=None,
            message="⚠️ Please upload a resume AND include a job description.",
            match_result=None,
            user=session.get("user"),
        )

    try:
        resume_bytes = resume_file.read()
        resume_text = resume_bytes.decode("utf-8", errors="ignore")
    except Exception:
        resume_text = ""

    if resume_text.strip() == "":
        return render_template(
            "index.html",
            jobs=get_all_jobs(),
            message="⚠️ Could not read the resume file.",
            match_result=None,
            user=session.get("user"),
        )

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    prompt = f"""
Compare this resume to the job description and give a match score (0-100%).

Respond ONLY in this format:
Match Score: XX% - explanation

Job Title: {job_title}
Company: {company}
Location: {location}

Job Description:
{job_desc}

Resume:
{resume_text}
"""

    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
        )
        match_result = resp.choices[0].message.content.strip()

    except Exception as e:
        if "insufficient_quota" in str(e):
            match_result = "⚠️ OpenAI API limit reached — add billing or use cheaper model"
        else:
            match_result = f"⚠️ Error computing match score: {e}"

    return render_template(
        "index.html",
        jobs=get_all_jobs(),
        letter=None,
        message=None,
        match_result=match_result,
        user=session.get("user"),
    )

# ---------- DOWNLOAD AS TEXT ----------
@app.route("/download", methods=["POST"])
def download_text():
    text = request.form.get("text", "")
    text = text.replace("<br>", "\n").replace("<b>", "").replace("</b>", "")
    response = make_response(text)
    response.headers["Content-Disposition"] = "attachment; filename=job_letter.txt"
    response.headers["Content-Type"] = "text/plain"
    return response

# ---------- RESUME BUILDER ----------
@app.route("/resume_builder")
def resume_builder():
    return render_template("resume_builder.html", user=session.get("user"))

@app.route("/generate_resume", methods=["POST"])
def generate_resume():
    name = request.form.get("name")
    email = request.form.get("email")
    phone = request.form.get("phone")
    experience = request.form.get("experience")
    skills = request.form.get("skills")
    job_goal = request.form.get("job_goal")

    try:
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        prompt = f"""
Generate a full professional resume based on this information.
Format cleanly with bullet points, resume headings, and clear layout.

Name: {name}
Email: {email}
Phone: {phone}

Career Objective: {job_goal}

Experience:
{experience}

Skills:
{skills}

Do NOT use markdown. Output in formatted plain text.
"""

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
        )
        resume = resp.choices[0].message.content.replace("\n", "<br>")

        return render_template(
            "resume_builder.html",
            resume=resume,
            user=session.get("user"),
        )

    except Exception as e:
        return render_template(
            "resume_builder.html",
            resume=f"⚠️ Error generating resume: {e}",
            user=session.get("user"),
        )

# ---------- LOGIN ----------
DEMO_USER = {"username": "student", "password": "1234"}

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if (
            request.form.get("username") == DEMO_USER["username"]
            and request.form.get("password") == DEMO_USER["password"]
        ):
            session["user"] = DEMO_USER["username"]
            return redirect(url_for("index"))

        return render_template("login.html", error="Invalid username or password.")
    return render_template("login.html", error=None)

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))

# ---------- SAVE JOBS ----------
@app.route("/save_job", methods=["POST"])
def save_job():
    user = session.get("user")
    if not user:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": False, "error": "Please login to save jobs"}), 401
        return redirect(url_for("login"))

    job_data = {
        "id": request.form.get("job_id"),
        "title": request.form["title"],
        "company": request.form["company"],
        "location": request.form["location"],
        "description": request.form.get("description", ""),
    }
    
    success = save_user_job(user, job_data)
    
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"success": True, "message": "Job saved successfully"})
    
    return redirect(url_for("index"))

@app.route("/unsave_job", methods=["POST"])
def unsave_job():
    user = session.get("user")
    if not user:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": False, "error": "Please login"}), 401
        return redirect(url_for("login"))

    job_id = request.form.get("job_id")
    success = unsave_user_job(user, job_id)
    
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"success": success})
    
    return redirect(url_for("view_saved"))

@app.route("/check_saved", methods=["POST"])
def check_saved():
    user = session.get("user")
    if not user:
        return jsonify({"saved": False})
    
    title = request.form.get("title")
    company = request.form.get("company")
    location = request.form.get("location")
    
    saved = is_job_saved(user, title, company, location)
    return jsonify({"saved": saved})

@app.route("/saved")
def view_saved():
    user = session.get("user")
    if not user:
        return redirect(url_for("login"))
    jobs = get_saved_jobs(user)
    return render_template("saved.html", jobs=jobs, user=user)

# ---------- HEALTH CHECK ----------
@app.route("/health")
def health():
    return "ok"

# ---------- RUN APP ----------
if __name__ == "__main__":
    # Ensure jobs.json exists with initial data
    load_jobs_data()
    app.run(host="127.0.0.1", port=5000, debug=True)

