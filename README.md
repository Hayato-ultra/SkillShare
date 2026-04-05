# 📚 SkillShare Platform

A community-driven learning platform where users upload content and earn points.
Built with Flask, SQLite, Flask-Login, and Flask-SocketIO.

---

## 📁 Project Structure

```
skillswap/
├── app.py                  ← Main Flask application (routes, models)
├── requirements.txt        ← Python dependencies
├── skillswap.db            ← SQLite database (auto-created on first run)
├── uploads/                ← Uploaded content files
├── static/
│   ├── css/style.css       ← Full design system
│   └── js/main.js          ← Notifications, UI helpers
└── templates/
    ├── base.html           ← Layout, navbar, flash messages
    ├── index.html          ← Landing page
    ├── signup.html         ← Registration
    ├── login.html          ← Login
    ├── profile.html        ← User profile + badges + content
    ├── edit_profile.html   ← Edit bio, password
    ├── browse.html         ← Discover content + search
    ├── upload.html         ← Upload content form
    ├── content.html        ← Content details + purchase
    ├── blog.html           ← Community blog posts
    ├── create_blog.html    ← Create blog post
    ├── blog_post.html      ← Individual blog post
    └── leaderboard.html    ← Rankings + podium
```

---

## 🚀 Quick Start

### 1. Install Python 3.8+
Make sure Python and pip are installed.

### 2. Navigate to the project folder
```bash
cd skillswap
```

### 3. (Recommended) Create a virtual environment
```bash
python -m venv venv

# Activate on Linux/Mac:
source venv/bin/activate

# Activate on Windows:
venv\Scripts\activate
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. Run the app
```bash
python app.py
```

### 6. Open in your browser
```
http://localhost:5000
```

The database (`skillswap.db`) is automatically created on first run.

---

## 📱 Running on Android (Termux / Pydroid)

### Termux:
```bash
pkg install python
pip install -r requirements.txt
python app.py
```

### Pydroid 3:
1. Open Pydroid 3
2. Install packages: Flask, Flask-SQLAlchemy, Flask-Login, Flask-SocketIO, Werkzeug, eventlet
3. Open `app.py` and tap Run

Access the app at `http://127.0.0.1:5000` in any browser.

---

## ✨ Features

| Feature | Details |
|---|---|
| Authentication | Signup, Login, Logout with password hashing |
| User Profiles | Bio, avatar, points, uploaded content |
| Profile Editing | Update bio, change password |
| Forgot Password | Secure reset flow with tokenized links |
| Content Upload | Upload PDFs, videos, documents with points pricing |
| Content Purchase | Pay points to access premium content |
| Content Discovery | Browse all content, search by title/description |
| Community Blog | Free blog posts for learning and discussion |
| Gamification | Points system, 5 badge types, leaderboard |
| Notifications | Live badge counters in navbar |

---

## 🏅 Badge System

| Badge | Condition |
|---|---|
| 📤 First Upload | Upload your first content |
| 🎥 Content Creator | Upload 5 pieces of content |
| 🏆 Pro Contributor | Upload 10 pieces of content |
| 💯 Century Club | Earn 100 points |
| 🚀 High Roller | Earn 500 points |

---

## ⚡ Points System

- **+10** — Sign up bonus
- **+20** — Upload content
- **Variable** — Points charged for content access (set by uploader)

---

## 🔒 Security Notes

- Passwords are hashed using Werkzeug's `generate_password_hash`
- Session management via Flask-Login
- Change `SECRET_KEY` in `app.py` before deploying to production
- For production: use PostgreSQL (change `SQLALCHEMY_DATABASE_URI`)

---

## 🛠️ Configuration

Edit the top of `app.py`:

```python
app.config["SECRET_KEY"] = "your-production-secret-key"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///skillswap.db"
# For PostgreSQL:
# app.config["SQLALCHEMY_DATABASE_URI"] = "postgresql://user:pass@localhost/skillswap"
```
