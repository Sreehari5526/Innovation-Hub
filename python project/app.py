import os
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///ideabox.db")
# Some hosts provide postgres://; SQLAlchemy expects postgresql://
if app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgres://"):
    app.config["SQLALCHEMY_DATABASE_URI"] = app.config["SQLALCHEMY_DATABASE_URI"].replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "info"


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    ideas = db.relationship("Idea", backref="author", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Idea(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(80), nullable=False, default="General")
    college_name = db.Column(db.String(150), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    votes = db.relationship("Vote", backref="idea", lazy=True, cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="idea", lazy=True, cascade="all, delete-orphan")
    bookmarks = db.relationship("Bookmark", backref="idea", lazy=True, cascade="all, delete-orphan")


class Vote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    idea_id = db.Column(db.Integer, db.ForeignKey("idea.id"), nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "idea_id", name="unique_user_idea_vote"),)


class StudentProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    full_name = db.Column(db.String(120), default="")
    college = db.Column(db.String(150), default="")
    department = db.Column(db.String(100), default="")
    year = db.Column(db.String(30), default="")
    skills = db.Column(db.String(300), default="")
    interests = db.Column(db.String(300), default="")
    bio = db.Column(db.Text, default="")
    user = db.relationship("User", backref=db.backref("profile", uselist=False))


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    idea_id = db.Column(db.Integer, db.ForeignKey("idea.id"), nullable=False)
    user = db.relationship("User", backref="comments")


class Bookmark(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    idea_id = db.Column(db.Integer, db.ForeignKey("idea.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", backref="bookmarks")
    __table_args__ = (db.UniqueConstraint("user_id", "idea_id", name="unique_user_idea_bookmark"),)


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    technologies = db.Column(db.String(250), default="")
    project_url = db.Column(db.String(300), default="")
    looking_for_teammates = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", backref="projects")


class Competition(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    event_date = db.Column(db.String(40), default="")
    registration_url = db.Column(db.String(300), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.context_processor
def inject_counts():
    return {"nav_idea_count": Idea.query.count(), "nav_project_count": Project.query.count()}


@app.route("/")
def index():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    ideas_query = Idea.query
    if query:
        search = f"%{query}%"
        ideas_query = ideas_query.filter(db.or_(Idea.title.ilike(search), Idea.description.ilike(search), Idea.college_name.ilike(search)))
    if category:
        ideas_query = ideas_query.filter_by(category=category)
    ideas = ideas_query.order_by(Idea.created_at.desc()).all()
    categories = [row[0] for row in db.session.query(Idea.category).distinct().order_by(Idea.category).all()]
    return render_template("index.html", ideas=ideas, categories=categories, query=query, selected_category=category,
                           total_users=User.query.count(), total_ideas=Idea.query.count(),
                           total_votes=Vote.query.count(), total_projects=Project.query.count())


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(password) < 6:
            flash("Username must be at least 3 characters and password at least 6 characters.", "error")
        elif User.query.filter_by(username=username).first():
            flash("That username is already taken.", "error")
        else:
            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            db.session.add(StudentProfile(user_id=user.id, full_name=username))
            db.session.commit()
            login_user(user)
            flash("Welcome to the Innovation Hub!", "success")
            return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            flash("You are now logged in.", "success")
            next_page = request.args.get("next")
            return redirect(next_page if next_page and next_page.startswith("/") else url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/submit", methods=["GET", "POST"])
@login_required
def submit_idea():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "General").strip() or "General"
        college_name = request.form.get("college_name", "").strip()
        if not title or not description:
            flash("Please enter both a title and a description.", "error")
        else:
            idea = Idea(title=title, description=description, category=category,
                        college_name=college_name, user_id=current_user.id)
            db.session.add(idea)
            db.session.commit()
            flash("Your idea has been shared!", "success")
            return redirect(url_for("idea_detail", idea_id=idea.id))
    return render_template("submit.html")


@app.route("/idea/<int:idea_id>", methods=["GET", "POST"])
def idea_detail(idea_id):
    idea = db.get_or_404(Idea, idea_id)
    if request.method == "POST":
        if not current_user.is_authenticated:
            return redirect(url_for("login", next=request.path))
        body = request.form.get("body", "").strip()
        if body:
            db.session.add(Comment(body=body, user_id=current_user.id, idea_id=idea.id))
            db.session.commit()
            flash("Comment added.", "success")
            return redirect(url_for("idea_detail", idea_id=idea.id))
        flash("Comment cannot be empty.", "error")
    return render_template("idea_detail.html", idea=idea)


@app.route("/vote/<int:idea_id>", methods=["POST"])
@login_required
def vote(idea_id):
    idea = db.get_or_404(Idea, idea_id)
    existing = Vote.query.filter_by(user_id=current_user.id, idea_id=idea.id).first()
    if existing:
        flash("You have already voted for this idea.", "info")
    else:
        db.session.add(Vote(user_id=current_user.id, idea_id=idea.id))
        db.session.commit()
        flash("Vote recorded. Thanks for supporting an idea!", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/bookmark/<int:idea_id>", methods=["POST"])
@login_required
def bookmark(idea_id):
    idea = db.get_or_404(Idea, idea_id)
    saved = Bookmark.query.filter_by(user_id=current_user.id, idea_id=idea.id).first()
    if saved:
        db.session.delete(saved)
        flash("Bookmark removed.", "info")
    else:
        db.session.add(Bookmark(user_id=current_user.id, idea_id=idea.id))
        flash("Idea saved to your bookmarks.", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("index"))


@app.route("/delete/<int:idea_id>", methods=["POST"])
@login_required
def delete_idea(idea_id):
    idea = db.get_or_404(Idea, idea_id)
    if idea.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(idea)
    db.session.commit()
    flash("Idea deleted.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    my_ideas = Idea.query.filter_by(user_id=current_user.id).order_by(Idea.created_at.desc()).all()
    my_projects = Project.query.filter_by(user_id=current_user.id).order_by(Project.created_at.desc()).all()
    my_votes = Vote.query.filter_by(user_id=current_user.id).count()
    return render_template("dashboard.html", my_ideas=my_ideas, my_projects=my_projects, my_votes=my_votes)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if not profile:
        profile = StudentProfile(user_id=current_user.id, full_name=current_user.username)
        db.session.add(profile)
        db.session.commit()
    if request.method == "POST":
        profile.full_name = request.form.get("full_name", "").strip()
        profile.college = request.form.get("college", "").strip()
        profile.department = request.form.get("department", "").strip()
        profile.year = request.form.get("year", "").strip()
        profile.skills = request.form.get("skills", "").strip()
        profile.interests = request.form.get("interests", "").strip()
        profile.bio = request.form.get("bio", "").strip()
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))
    return render_template("profile.html", profile=profile)


@app.route("/bookmarks")
@login_required
def bookmarks():
    saved = Bookmark.query.filter_by(user_id=current_user.id).order_by(Bookmark.created_at.desc()).all()
    return render_template("bookmarks.html", saved=saved)


@app.route("/projects")
def projects():
    all_projects = Project.query.order_by(Project.created_at.desc()).all()
    return render_template("projects.html", projects=all_projects)


@app.route("/projects/new", methods=["GET", "POST"])
@login_required
def new_project():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        if not title or not description:
            flash("Project title and description are required.", "error")
        else:
            project = Project(title=title, description=description,
                              technologies=request.form.get("technologies", "").strip(),
                              project_url=request.form.get("project_url", "").strip(),
                              looking_for_teammates=request.form.get("looking_for_teammates") == "on",
                              user_id=current_user.id)
            db.session.add(project)
            db.session.commit()
            flash("Project published!", "success")
            return redirect(url_for("projects"))
    return render_template("project_form.html")


@app.route("/teammates")
def teammates():
    profiles = StudentProfile.query.join(User).order_by(StudentProfile.full_name).all()
    return render_template("teammates.html", profiles=profiles)


@app.route("/competitions")
def competitions():
    events = Competition.query.order_by(Competition.created_at.desc()).all()
    return render_template("competitions.html", events=events)


@app.route("/admin", methods=["GET", "POST"])
@login_required
def admin():
    if not current_user.is_admin:
        abort(403)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        if title and description:
            event = Competition(title=title, description=description,
                                event_date=request.form.get("event_date", "").strip(),
                                registration_url=request.form.get("registration_url", "").strip())
            db.session.add(event)
            db.session.commit()
            flash("Competition/event added.", "success")
            return redirect(url_for("admin"))
        flash("Event title and description are required.", "error")
    return render_template("admin.html", users=User.query.order_by(User.username).all(),
                           ideas=Idea.query.order_by(Idea.created_at.desc()).all(),
                           projects=Project.query.order_by(Project.created_at.desc()).all(),
                           events=Competition.query.order_by(Competition.created_at.desc()).all())


@app.route("/admin/user/<int:user_id>/toggle", methods=["POST"])
@login_required
def toggle_admin(user_id):
    if not current_user.is_admin:
        abort(403)
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("You cannot change your own admin status here.", "error")
    else:
        user.is_admin = not user.is_admin
        db.session.commit()
        flash("User permissions updated.", "success")
    return redirect(url_for("admin"))


@app.route("/admin/event/<int:event_id>/delete", methods=["POST"])
@login_required
def delete_event(event_id):
    if not current_user.is_admin:
        abort(403)
    event = db.get_or_404(Competition, event_id)
    db.session.delete(event)
    db.session.commit()
    flash("Event deleted.", "success")
    return redirect(url_for("admin"))


@app.route("/project/<int:project_id>/delete", methods=["POST"])
@login_required
def delete_project(project_id):
    project = db.get_or_404(Project, project_id)
    if project.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(project)
    db.session.commit()
    flash("Project deleted.", "success")
    return redirect(request.referrer or url_for("projects"))


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="You don't have permission to access this page."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="The page you requested could not be found."), 404


with app.app_context():
    db.create_all()
    # Existing users get a profile without changing the existing user table.
    for user in User.query.all():
        if not StudentProfile.query.filter_by(user_id=user.id).first():
            db.session.add(StudentProfile(user_id=user.id, full_name=user.username))
    db.session.commit()


if __name__ == "__main__":
    with app.app_context():
        db.create_all()

        admin = User.query.filter_by(username="admin123").first()

        if admin is None:
            admin = User(
                username="admin123",
                password_hash=generate_password_hash("admin123"),
                is_admin=True
            )
            db.session.add(admin)
        else:
            admin.password_hash = generate_password_hash("admin123")
            admin.is_admin = True

        db.session.commit()

    app.run(debug=True)

