# ApplyBuddy - Setup & Run Guide

## ✅ Quick Start (Already Done!)

The app is now running! Open your browser and go to:
**http://127.0.0.1:5000**

## 📋 What Was Set Up

1. ✅ Created Python virtual environment (`venv/`)
2. ✅ Installed all dependencies from `requirements.txt`
3. ✅ Fixed a bug in `scraper.py` (environment variable name)
4. ✅ Started the Flask application

## 🔑 API Keys Configuration (Optional but Recommended)

To use AI features (cover letters, resume optimization, match scoring), you'll need an OpenAI API key:

1. Get your OpenAI API key from: https://platform.openai.com/api-keys
2. Create a `.env` file in the project root:
   ```bash
   OPENAI_API_KEY=your_actual_openai_key_here
   RAPIDAPI_KEY=93e88201b0mshf78c813cebeac51p10d9ffjsn78ac82a797d7
   ```

**Note:** The app will work for job searching without OpenAI, but AI features won't work.

## 🚀 How to Run the App

### First Time Setup (Already Done!)
```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Running the App
```bash
# Navigate to project directory
cd /Users/muhammedadeyemi/Desktop/theosaas/projects/ai-resume-builder/applybuddy

# Activate virtual environment
source venv/bin/activate

# Run the app
python3 app.py
```

The app will start on: **http://127.0.0.1:5000**

## 🎯 Features Available

1. **Job Search** - Search for jobs by keyword and location
2. **Cover Letter Generator** - AI-powered cover letters (requires OpenAI key)
3. **Resume Optimizer** - Optimize your resume for specific jobs (requires OpenAI key)
4. **Match Score** - See how well your resume matches a job (requires OpenAI key)
5. **Resume Builder** - Build a resume from scratch (requires OpenAI key)
6. **Save Jobs** - Login and save jobs for later (demo: username: `student`, password: `1234`)

## 🛑 Stopping the App

Press `Ctrl + C` in the terminal where the app is running.

## 📝 Demo Login Credentials

- **Username:** `student`
- **Password:** `1234`

## ⚠️ Troubleshooting

- **Port already in use?** Change the port in `app.py` line 376: `app.run(host="127.0.0.1", port=5001, debug=True)`
- **API errors?** Make sure your `.env` file has valid API keys
- **Database issues?** The app will create `jobs.db` automatically on first run

