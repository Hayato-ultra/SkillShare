"""
SkillShare Platform - Main Application
A community-driven skill exchange platform with gamification.
"""

import os
import json
from datetime import datetime
from flask import (
    Flask, render_template, redirect, url_for,
    request, flash, jsonify, session, current_app
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user,
    logout_user, login_required, current_user
)
from flask_socketio import SocketIO, emit, join_room, leave_room
from itsdangerous import URLSafeTimedSerializer, BadData
from werkzeug.security import generate_password_hash, check_password_hash
import smtplib
from email.message import EmailMessage

# ─────────────────────────────────────────────
# App Configuration
# ─────────────────────────────────────────────

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)

app.config["SECRET_KEY"] = "skillshare-secret-key-change-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(BASE_DIR, 'skillswap.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "uploads")

# Optional email settings for password reset delivery
app.config["MAIL_SERVER"] = os.environ.get("MAIL_SERVER")
app.config["MAIL_PORT"] = int(os.environ.get("MAIL_PORT", 587)) if os.environ.get("MAIL_PORT") else 587
app.config["MAIL_USE_TLS"] = os.environ.get("MAIL_USE_TLS", "true").lower() in ("true", "1", "yes")
app.config["MAIL_USERNAME"] = os.environ.get("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.environ.get("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@skillshare.local")

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "info"
socketio = SocketIO(app, cors_allowed_origins="*",async_mode="threading")

# ─────────────────────────────────────────────
# Database Models
# ─────────────────────────────────────────────

class User(db.Model, UserMixin):
    """User model — stores profile and gamification data."""
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80), unique=True, nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    bio           = db.Column(db.Text, default="")
    avatar_color  = db.Column(db.String(7), default="#6c63ff")  # hex color for avatar
    points        = db.Column(db.Integer, default=0)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    badges         = db.relationship("UserBadge", backref="user", lazy=True)
    sent_messages  = db.relationship("Message", foreign_keys="Message.sender_id", backref="sender", lazy=True)
    uploaded_content = db.relationship("Content", backref="uploader", lazy=True)
    blog_posts     = db.relationship("BlogPost", backref="author", lazy=True)
    purchases      = db.relationship("Purchase", backref="buyer", lazy=True)
    
    # Follow relationships
    followers = db.relationship(
        "Follow",
        foreign_keys="Follow.following_id",
        backref="following_user",
        lazy=True,
        cascade="all, delete-orphan"
    )
    following = db.relationship(
        "Follow",
        foreign_keys="Follow.follower_id",
        backref="follower_user",
        lazy=True,
        cascade="all, delete-orphan"
    )
    
    # Notifications
    notifications = db.relationship("Notification", foreign_keys="Notification.user_id", backref="user", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_skills_offered_list(self):
        return []

    def add_points(self, amount):
        self.points += amount
        db.session.commit()
        self._check_badges()

    def _check_badges(self):
        """Award badges based on milestones."""
        existing = {ub.badge_id for ub in self.badges}

        # Count uploaded content
        uploaded = Content.query.filter_by(uploader_id=self.id).count()

        badge_rules = [
            ("first_upload", uploaded >= 1, "First Upload", "Uploaded your first content!"),
            ("five_uploads", uploaded >= 5, "Content Creator", "Uploaded 5 pieces of content!"),
            ("ten_uploads",  uploaded >= 10, "Pro Contributor", "Uploaded 10 pieces of content!"),
            ("point_100",    self.points >= 100, "Century Club", "Earned 100 points!"),
            ("point_500",    self.points >= 500, "High Roller", "Earned 500 points!"),
        ]

        for badge_id, condition, name, desc in badge_rules:
            if condition and badge_id not in existing:
                badge = Badge.query.filter_by(badge_id=badge_id).first()
                if not badge:
                    badge = Badge(badge_id=badge_id, name=name, description=desc)
                    db.session.add(badge)
                    db.session.flush()
                ub = UserBadge(user_id=self.id, badge_id=badge.id)
                db.session.add(ub)
                db.session.commit()

    def is_following(self, user):
        """Check if this user follows another user."""
        return Follow.query.filter_by(follower_id=self.id, following_id=user.id).first() is not None

    def follow(self, user):
        """Follow another user."""
        if not self.is_following(user) and user.id != self.id:
            follow = Follow(follower_id=self.id, following_id=user.id)
            db.session.add(follow)
            db.session.commit()
            # Create notification for the followed user
            notification = Notification(
                user_id=user.id,
                notification_type="follow",
                related_user_id=self.id,
                message=f"{self.username} started following you!"
            )
            db.session.add(notification)
            db.session.commit()

    def unfollow(self, user):
        """Unfollow another user."""
        follow = Follow.query.filter_by(follower_id=self.id, following_id=user.id).first()
        if follow:
            db.session.delete(follow)
            db.session.commit()

    def get_followers_count(self):
        """Get number of followers."""
        return Follow.query.filter_by(following_id=self.id).count()

    def get_following_count(self):
        """Get number of users this user is following."""
        return Follow.query.filter_by(follower_id=self.id).count()

    def __repr__(self):
        return f"<User {self.username}>"


class Content(db.Model):
    """Content model — uploaded teaching materials."""
    __tablename__ = "content"

    id            = db.Column(db.Integer, primary_key=True)
    uploader_id   = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title         = db.Column(db.String(200), nullable=False)
    description   = db.Column(db.Text, default="")
    file_path     = db.Column(db.String(500), nullable=False)  # path to uploaded file
    content_type  = db.Column(db.String(50), nullable=False)   # pdf, video, document, etc.
    points_required = db.Column(db.Integer, default=10)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    purchases     = db.relationship("Purchase", backref="content", lazy=True)

    def __repr__(self):
        return f"<Content {self.title} by {self.uploader_id}>"


class Purchase(db.Model):
    """Purchase model — tracks content access purchases."""
    __tablename__ = "purchases"

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    content_id = db.Column(db.Integer, db.ForeignKey("content.id"), nullable=False)
    purchased_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Purchase {self.user_id} bought {self.content_id}>"


class BlogPost(db.Model):
    """Blog post model — community articles."""
    __tablename__ = "blog_posts"

    id         = db.Column(db.Integer, primary_key=True)
    author_id  = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title      = db.Column(db.String(200), nullable=False)
    content    = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<BlogPost {self.title} by {self.author_id}>"


class Message(db.Model):
    """Message model — for blog comments."""
    __tablename__ = "messages"

    id         = db.Column(db.Integer, primary_key=True)
    sender_id  = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    blog_post_id = db.Column(db.Integer, db.ForeignKey("blog_posts.id"), nullable=True)  # for comments
    content    = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Message {self.sender_id}>"


class Badge(db.Model):
    """Badge definition."""
    __tablename__ = "badges"

    id          = db.Column(db.Integer, primary_key=True)
    badge_id    = db.Column(db.String(50), unique=True, nullable=False)
    name        = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(200), default="")
    icon        = db.Column(db.String(10), default="🏅")


class UserBadge(db.Model):
    """Junction — which users have which badges."""
    __tablename__ = "user_badges"

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    badge_id   = db.Column(db.Integer, db.ForeignKey("badges.id"), nullable=False)
    awarded_at = db.Column(db.DateTime, default=datetime.utcnow)
    badge_obj  = db.relationship("Badge", backref="user_badges")


class Follow(db.Model):
    """Follow model — tracks which users follow which users."""
    __tablename__ = "follows"

    id            = db.Column(db.Integer, primary_key=True)
    follower_id   = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    following_id  = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Follow {self.follower_id} follows {self.following_id}>"


class Notification(db.Model):
    """Notification model — stores user notifications."""
    __tablename__ = "notifications"

    id                  = db.Column(db.Integer, primary_key=True)
    user_id             = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    notification_type   = db.Column(db.String(50), nullable=False)  # follow, purchase, comment, etc.
    related_user_id     = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)  # who triggered it
    related_content_id  = db.Column(db.Integer, db.ForeignKey("content.id"), nullable=True)
    related_blog_id     = db.Column(db.Integer, db.ForeignKey("blog_posts.id"), nullable=True)
    message             = db.Column(db.String(500), nullable=False)
    is_read             = db.Column(db.Boolean, default=False)
    created_at          = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Notification {self.notification_type} for user {self.user_id}>"


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ─────────────────────────────────────────────
# Helper Functions
# ─────────────────────────────────────────────

def get_unread_count(user_id):
    """Count unread notifications for a user."""
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()

def get_pending_notifications_count(user_id):
    """Count pending notifications for a user."""
    return get_unread_count(user_id)


# ─────────────────────────────────────────────
# Context Processor — inject data into all templates
# ─────────────────────────────────────────────

def get_serializer():
    return URLSafeTimedSerializer(app.config["SECRET_KEY"])


def generate_password_reset_token(email):
    return get_serializer().dumps(email, salt="password-reset-salt")


def verify_password_reset_token(token, expiration=3600):
    try:
        email = get_serializer().loads(token, salt="password-reset-salt", max_age=expiration)
    except BadData:
        return None
    return email


def send_password_reset_email(user, token):
    reset_url = url_for("reset_password", token=token, _external=True)
    subject = "SkillShare Password Reset"
    body = (
        f"Hello {user.username},\n\n"
        "A password reset was requested for your account.\n"
        "Click the link below to reset your password:\n\n"
        f"{reset_url}\n\n"
        "If you did not request this, you can safely ignore this message.\n"
    )

    mail_server = app.config.get("MAIL_SERVER")
    if mail_server:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = app.config.get("MAIL_DEFAULT_SENDER", "noreply@skillshare.local")
        message["To"] = user.email
        message.set_content(body)

        try:
            smtp_port = app.config.get("MAIL_PORT", 587)
            use_tls = app.config.get("MAIL_USE_TLS", True)
            with smtplib.SMTP(mail_server, smtp_port) as mail:
                if use_tls:
                    mail.starttls()
                mail.login(app.config.get("MAIL_USERNAME"), app.config.get("MAIL_PASSWORD"))
                mail.send_message(message)
            flash("Password reset instructions have been sent to your email.", "info")
        except Exception:
            print("Failed to send reset email. Reset link:", reset_url)
            flash("Unable to send email. The reset link was printed to the server console.", "warning")
    else:
        print("Password reset URL:", reset_url)
        flash(
            "Password reset instructions have been generated. "
            "Check the server console for the reset link in development.",
            "info"
        )


@app.context_processor
def inject_notifications():
    if current_user.is_authenticated:
        return {
            "unread_messages": get_unread_count(current_user.id),
            "pending_notifications": get_pending_notifications_count(current_user.id),
        }
    return {"unread_messages": 0, "pending_notifications": 0}


# ─────────────────────────────────────────────
# Auth Routes
# ─────────────────────────────────────────────

@app.route("/")
def index():
    """Landing page with platform stats."""
    user_count  = User.query.count()
    content_count = Content.query.count()
    blog_count = BlogPost.query.count()
    top_users   = User.query.order_by(User.points.desc()).limit(3).all()
    # Recent content for the homepage
    recent_content = Content.query.order_by(Content.created_at.desc()).limit(5).all()
    if current_user.is_authenticated:
        flash(f"Welcome back, {current_user.username}! 👋", "success")
        return render_template(
            "browse.html",
            content=recent_content,
            user_count=user_count,
            content_count=content_count,
            blog_count=blog_count,
            top_users=top_users,
        )
    else:
        flash("Welcome to SkillShare! Create an account to start sharing and learning skills. 🎉", "info")
        return render_template(
            "index.html",
            user_count=user_count,
            content_count=content_count,
            blog_count=blog_count,
            top_users=top_users,
            recent_content=recent_content,
        )


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("browse"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Validation
        if not username or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("signup.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("signup.html")

        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
            return render_template("signup.html")

        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
            return render_template("signup.html")

        # Avatar colors palette
        colors = ["#6c63ff","#ff6584","#43b89c","#f7b731","#a55eea","#fd9644","#26de81"]
        color  = colors[User.query.count() % len(colors)]

        user = User(
            username=username,
            email=email,
            avatar_color=color,
            points=10,  # welcome bonus
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Account created! Welcome to SkillShare 🎉 You've earned 10 welcome points!", "success")
        login_user(user)
        return redirect(url_for("profile", username=user.username))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("browse"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user, remember=remember)
            next_page = request.args.get("next")
            flash(f"Welcome back, {user.username}! 👋", "success")
            return redirect(next_page or url_for("browse"))
        else:
            flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("browse"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if not email:
            flash("Please enter your email address.", "danger")
            return render_template("forgot_password.html")

        user = User.query.filter_by(email=email).first()
        if user:
            token = generate_password_reset_token(user.email)
            send_password_reset_email(user, token)
        else:
            flash("If that email exists, password reset instructions have been sent.", "info")
            return redirect(url_for("login"))

        return redirect(url_for("login"))

    return render_template("forgot_password.html")


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for("browse"))

    email = verify_password_reset_token(token)
    if not email:
        flash("The password reset link is invalid or has expired.", "danger")
        return redirect(url_for("forgot_password"))

    user = User.query.filter_by(email=email).first()
    if not user:
        flash("Invalid password reset request.", "danger")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not password or len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("reset_password.html", token=token)
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html", token=token)

        user.set_password(password)
        db.session.commit()
        flash("Your password has been reset. You can now log in.", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html", token=token)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You've been logged out. See you soon!", "info")
    return redirect(url_for("index"))


# ─────────────────────────────────────────────
# Profile Routes
# ─────────────────────────────────────────────

@app.route("/profile/<username>")
@login_required
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    content = Content.query.filter_by(uploader_id=user.id).order_by(Content.created_at.desc()).limit(10).all()

    user_badges = UserBadge.query.filter_by(user_id=user.id).all()
    is_own = (current_user.id == user.id)
    is_following = current_user.is_following(user) if current_user.is_authenticated else False
    followers_count = user.get_followers_count()
    following_count = user.get_following_count()

    return render_template(
        "profile.html",
        user=user,
        content=content,
        user_badges=user_badges,
        is_own=is_own,
        is_following=is_following,
        followers_count=followers_count,
        following_count=following_count,
    )


@app.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":
        current_user.bio = request.form.get("bio", "").strip()

        new_password = request.form.get("new_password", "")
        if new_password:
            if len(new_password) < 6:
                flash("New password must be at least 6 characters.", "danger")
                return render_template("edit_profile.html")
            current_user.set_password(new_password)

        db.session.commit()
        flash("Profile updated successfully! ✅", "success")
        return redirect(url_for("profile", username=current_user.username))

    return render_template("edit_profile.html")


# ─────────────────────────────────────────────
# Follow Routes
# ─────────────────────────────────────────────

@app.route("/follow/<username>")
@login_required
def follow_user(username):
    user = User.query.filter_by(username=username).first_or_404()
    
    if user.id == current_user.id:
        flash("You can't follow yourself.", "warning")
        return redirect(url_for("profile", username=username))
    
    if current_user.is_following(user):
        flash("You are already following this user.", "info")
        return redirect(url_for("profile", username=username))
    
    current_user.follow(user)
    flash(f"You are now following {user.username}! 👋", "success")
    return redirect(url_for("profile", username=username))


@app.route("/unfollow/<username>")
@login_required
def unfollow_user(username):
    user = User.query.filter_by(username=username).first_or_404()
    
    if not current_user.is_following(user):
        flash("You are not following this user.", "info")
        return redirect(url_for("profile", username=username))
    
    current_user.unfollow(user)
    flash(f"You unfollowed {user.username}.", "info")
    return redirect(url_for("profile", username=username))


@app.route("/followers/<username>")
@login_required
def followers(username):
    """View list of followers for a user."""
    user = User.query.filter_by(username=username).first_or_404()
    followers_list = db.session.query(User).join(
        Follow, Follow.follower_id == User.id
    ).filter(Follow.following_id == user.id).all()
    return render_template("followers.html", user=user, followers=followers_list)


@app.route("/following/<username>")
@login_required
def following(username):
    """View list of users that a user is following."""
    user = User.query.filter_by(username=username).first_or_404()
    following_list = db.session.query(User).join(
        Follow, Follow.following_id == User.id
    ).filter(Follow.follower_id == user.id).all()
    return render_template("following.html", user=user, following=following_list)


# ─────────────────────────────────────────────
# Browse / Discovery Routes
# ─────────────────────────────────────────────

@app.route("/browse")
@login_required
def browse():
    query = request.args.get("q", "").strip()

    content_query = Content.query

    if query:
        like = f"%{query}%"
        content_query = content_query.filter(
            (Content.title.ilike(like)) |
            (Content.description.ilike(like))
        )

    content = content_query.order_by(Content.created_at.desc()).all()
    return render_template("browse.html", content=content, query=query)


# ─────────────────────────────────────────────
# Content Routes
# ─────────────────────────────────────────────

@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload_content():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        points_required = int(request.form.get("points_required", 10))
        file = request.files.get("file")

        if not title or not file:
            flash("Title and file are required.", "danger")
            return render_template("upload.html")

        # Save file
        filename = f"{current_user.id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{file.filename}"
        file_path = os.path.join(app.root_path, "uploads", filename)
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        file.save(file_path)

        # Determine content type
        content_type = "document"
        if file.filename.lower().endswith(('.pdf')):
            content_type = "pdf"
        elif file.filename.lower().endswith(('.mp4', '.avi', '.mov')):
            content_type = "video"

        content = Content(
            uploader_id=current_user.id,
            title=title,
            description=description,
            file_path=filename,
            content_type=content_type,
            points_required=points_required,
        )
        db.session.add(content)
        db.session.commit()

        # Award points to uploader based on content
        points_award = 100 # base points for upload
        current_user.add_points(points_award)

        flash(f"Content uploaded successfully! You earned {points_award} points. 🎉", "success")
        return redirect(url_for("browse"))

    return render_template("upload.html")


@app.route("/content/<int:content_id>")
@login_required
def view_content(content_id):
    content = Content.query.get_or_404(content_id)
    purchased = Purchase.query.filter_by(user_id=current_user.id, content_id=content_id).first() is not None
    can_access = purchased or (content.uploader_id == current_user.id)

    return render_template("content.html", content=content, can_access=can_access, purchased=purchased)


@app.route("/content/<int:content_id>/purchase")
@login_required
def purchase_content(content_id):
    content = Content.query.get_or_404(content_id)

    if content.uploader_id == current_user.id:
        flash("You can't purchase your own content.", "warning")
        return redirect(url_for("view_content", content_id=content_id))

    if Purchase.query.filter_by(user_id=current_user.id, content_id=content_id).first():
        flash("You already purchased this content.", "info")
        return redirect(url_for("view_content", content_id=content_id))

    if current_user.points < content.points_required:
        flash("Not enough points to purchase this content.", "danger")
        return redirect(url_for("view_content", content_id=content_id))

    author = User.query.get(content.uploader_id)
    if not author:
        flash("Content author not found. Purchase cannot be completed.", "danger")
        return redirect(url_for("view_content", content_id=content_id))

    # Deduct points from the buyer
    current_user.points -= content.points_required
    db.session.commit()

    # Record purchase
    purchase = Purchase(user_id=current_user.id, content_id=content_id)
    db.session.add(purchase)
    db.session.commit()

    # Transfer points to the author
    author.add_points(content.points_required)
    
    # Create notification for the content author
    notification = Notification(
        user_id=author.id,
        notification_type="purchase",
        related_user_id=current_user.id,
        related_content_id=content_id,
        message=f"{current_user.username} purchased your content: {content.title}"
    )
    db.session.add(notification)
    db.session.commit()

    flash("Content purchased successfully! now you can access it.", "success")
    return redirect(url_for("view_content", content_id=content_id))


@app.route("/content/<int:content_id>/download")
@login_required
def download_content(content_id):
    content = Content.query.get_or_404(content_id)

    if not Purchase.query.filter_by(user_id=current_user.id, content_id=content_id).first() and content.uploader_id != current_user.id:
        flash("You don't have access to this content.", "danger")
        return redirect(url_for("view_content", content_id=content_id))

    file_path = os.path.join(app.root_path, "uploads", content.file_path)
    if not os.path.exists(file_path):
        flash("File not found.", "danger")
        return redirect(url_for("view_content", content_id=content_id))

    from flask import send_file
    return send_file(file_path, as_attachment=True, download_name=content.title + os.path.splitext(content.file_path)[1])


# ─────────────────────────────────────────────
# Blog Routes
# ─────────────────────────────────────────────

@app.route("/blog")
def blog():
    posts = BlogPost.query.order_by(BlogPost.created_at.desc()).all()
    return render_template("blog.html", posts=posts)


@app.route("/blog/create", methods=["GET", "POST"])
@login_required
def create_blog_post():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()

        if not title or not content:
            flash("Title and content are required.", "danger")
            return render_template("create_blog.html")

        post = BlogPost(author_id=current_user.id, title=title, content=content)
        db.session.add(post)
        db.session.commit()

        flash("Blog post created successfully!", "success")
        return redirect(url_for("blog"))

    return render_template("create_blog.html")


@app.route("/blog/<int:post_id>")
def view_blog_post(post_id):
    post = BlogPost.query.get_or_404(post_id)
    comments = Message.query.filter_by(blog_post_id=post_id).order_by(Message.created_at.asc()).all()
    return render_template("blog_post.html", post=post, comments=comments)


@app.route("/blog/<int:post_id>/comment", methods=["POST"])
@login_required
def comment_blog_post(post_id):
    post = BlogPost.query.get_or_404(post_id)  # ensure exists

    content = request.form.get("content", "").strip()
    if not content:
        flash("Comment cannot be empty.", "danger")
        return redirect(url_for("view_blog_post", post_id=post_id))

    comment = Message(sender_id=current_user.id, blog_post_id=post_id, content=content)
    db.session.add(comment)
    db.session.commit()
    
    # Create notification for the blog post author
    if post.author_id != current_user.id:
        notification = Notification(
            user_id=post.author_id,
            notification_type="comment",
            related_user_id=current_user.id,
            related_blog_id=post_id,
            message=f"{current_user.username} commented on your blog post: {post.title}"
        )
        db.session.add(notification)
        db.session.commit()

    flash("Comment added!", "success")
    return redirect(url_for("view_blog_post", post_id=post_id))





# ─────────────────────────────────────────────
# Leaderboard
# ─────────────────────────────────────────────

@app.route("/leaderboard")
@login_required
def leaderboard():
    top_users = User.query.order_by(User.points.desc()).limit(20).all()
    user_rank = None
    for i, u in enumerate(top_users):
        if u.id == current_user.id:
            user_rank = i + 1
            break

    if user_rank is None:
        # Find actual rank
        higher = User.query.filter(User.points > current_user.points).count()
        user_rank = higher + 1

    return render_template("leaderboard.html", top_users=top_users, user_rank=user_rank)


# ─────────────────────────────────────────────
# Notifications Routes
# ─────────────────────────────────────────────

@app.route("/notifications")
@login_required
def view_notifications():
    """View all notifications for the current user."""
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(
        Notification.created_at.desc()
    ).all()
    
    # Mark all as read
    for notif in notifications:
        if not notif.is_read:
            notif.is_read = True
    db.session.commit()
    
    return render_template("notifications.html", notifications=notifications)


@app.route("/notifications/clear")
@login_required
def clear_notifications():
    """Clear all notifications for the current user."""
    Notification.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    flash("All notifications cleared.", "info")
    return redirect(url_for("view_notifications") if request.referrer and "notifications" in request.referrer else url_for("browse"))


# ─────────────────────────────────────────────
# API Endpoints (AJAX)
# ─────────────────────────────────────────────

@app.route("/api/notifications")
@login_required
def api_notifications():
    """Get notifications data as JSON."""
    notifications = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).order_by(Notification.created_at.desc()).limit(5).all()
    
    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    
    return jsonify({
        "unread_count": unread_count,
        "notifications": [
            {
                "id": n.id,
                "message": n.message,
                "type": n.notification_type,
                "created_at": n.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "related_user_id": n.related_user_id,
                "related_content_id": n.related_content_id,
                "related_blog_id": n.related_blog_id,
            }
            for n in notifications
        ]
    })


@app.route("/api/follow/<int:user_id>", methods=["POST"])
@login_required
def api_follow(user_id):
    """API to follow a user (AJAX)."""
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        return jsonify({"error": "You can't follow yourself."}), 400
    
    if current_user.is_following(user):
        return jsonify({"error": "Already following this user."}), 400
    
    current_user.follow(user)
    return jsonify({
        "success": True,
        "message": f"Now following {user.username}",
        "followers_count": user.get_followers_count()
    })


@app.route("/api/unfollow/<int:user_id>", methods=["POST"])
@login_required
def api_unfollow(user_id):
    """API to unfollow a user (AJAX)."""
    user = User.query.get_or_404(user_id)
    
    if not current_user.is_following(user):
        return jsonify({"error": "Not following this user."}), 400
    
    current_user.unfollow(user)
    return jsonify({
        "success": True,
        "message": f"Unfollowed {user.username}",
        "followers_count": user.get_followers_count()
    })





# ─────────────────────────────────────────────
# Database Init
# ─────────────────────────────────────────────

def init_db():
    """Create tables and seed initial badge definitions."""
    with app.app_context():
        db.create_all()

        # Seed badge definitions
        seed_badges = [
            ("first_upload",  "First Upload",   "Uploaded your first content!",   "📤"),
            ("five_uploads",  "Content Creator", "Uploaded 5 pieces of content!", "🎥"),
            ("ten_uploads",   "Pro Contributor", "Uploaded 10 pieces of content!", "🏆"),
            ("point_100",     "Century Club", "Earned 100 points!",             "💯"),
            ("point_500",     "High Roller",  "Earned 500 points!",             "🚀"),
        ]
        for bid, name, desc, icon in seed_badges:
            if not Badge.query.filter_by(badge_id=bid).first():
                db.session.add(Badge(badge_id=bid, name=name, description=desc, icon=icon))
        db.session.commit()
        print("✅ Database initialized.")


# ─────────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    socketio.run(app, debug=True, host="0.0.0.0", port=5000)
