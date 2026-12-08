import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
DATABASE = os.path.join(os.path.dirname(__file__), "voting.db")

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'voter',
            has_voted INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            party TEXT NOT NULL,
            manifesto TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voter_id INTEGER NOT NULL UNIQUE,
            candidate_id INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(voter_id) REFERENCES users(id),
            FOREIGN KEY(candidate_id) REFERENCES candidates(id)
        );
    """)
    # Demo admin account. Change the password after first login.
    admin = db.execute("SELECT id FROM users WHERE email = ?", ("admin@voting.local",)).fetchone()
    if not admin:
        db.execute(
            "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
            ("Administrator", "admin@voting.local",
             generate_password_hash("Admin@123"), "admin")
        )
    count = db.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
    if count == 0:
        db.executemany(
            "INSERT INTO candidates(name,party,manifesto) VALUES(?,?,?)",
            [
                ("Ananya Kumar", "Progress Party", "Education and digital access"),
                ("Rahul Sharma", "People's Alliance", "Clean communities and public services"),
                ("Meera Devi", "Future Forum", "Skills, jobs and innovation")
            ]
        )
    db.commit()
    db.close()

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session or session.get("role") != "admin":
            flash("Administrator access is required.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email, and a password of at least 8 characters.", "danger")
            return render_template("register.html")
        try:
            db = get_db()
            db.execute(
                "INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",
                (name, email, generate_password_hash(password))
            )
            db.commit()
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email address is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("admin" if user["role"] == "admin" else "dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():
    user = get_db().execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    candidates = get_db().execute("SELECT * FROM candidates ORDER BY id").fetchall()
    return render_template("dashboard.html", user=user, candidates=candidates)

@app.route("/vote/<int:candidate_id>", methods=["POST"])
@login_required
def cast_vote(candidate_id):
    if session.get("role") == "admin":
        flash("Admin accounts cannot vote in this demo.", "warning")
        return redirect(url_for("admin"))
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        voter = db.execute("SELECT has_voted FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        candidate = db.execute("SELECT id FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
        if not voter or voter["has_voted"]:
            db.rollback()
            flash("You have already voted. Each account can vote only once.", "warning")
            return redirect(url_for("dashboard"))
        if not candidate:
            db.rollback()
            flash("The selected candidate does not exist.", "danger")
            return redirect(url_for("dashboard"))
        db.execute("INSERT INTO votes(voter_id,candidate_id) VALUES(?,?)",
                   (session["user_id"], candidate_id))
        db.execute("UPDATE users SET has_voted = 1 WHERE id = ?", (session["user_id"],))
        db.commit()
        flash("Your vote has been recorded successfully.", "success")
    except sqlite3.IntegrityError:
        db.rollback()
        flash("A vote has already been recorded for this account.", "warning")
    return redirect(url_for("dashboard"))

@app.route("/results")
def results():
    rows = get_db().execute("""
        SELECT c.name, c.party, COUNT(v.id) AS total
        FROM candidates c
        LEFT JOIN votes v ON v.candidate_id = c.id
        GROUP BY c.id, c.name, c.party
        ORDER BY total DESC, c.name
    """).fetchall()
    total_votes = get_db().execute("SELECT COUNT(*) FROM votes").fetchone()[0]
    return render_template("results.html", results=rows, total_votes=total_votes)

@app.route("/admin")
@admin_required
def admin():
    db = get_db()
    candidates = db.execute("""
        SELECT c.id,c.name,c.party,COUNT(v.id) AS votes
        FROM candidates c LEFT JOIN votes v ON v.candidate_id=c.id
        GROUP BY c.id ORDER BY c.id
    """).fetchall()
    total_voters = db.execute("SELECT COUNT(*) FROM users WHERE role='voter'").fetchone()[0]
    total_votes = db.execute("SELECT COUNT(*) FROM votes").fetchone()[0]
    return render_template("admin.html", candidates=candidates,
                           total_voters=total_voters, total_votes=total_votes)

@app.route("/admin/candidates", methods=["POST"])
@admin_required
def add_candidate():
    name = request.form.get("name", "").strip()
    party = request.form.get("party", "").strip()
    manifesto = request.form.get("manifesto", "").strip()
    if name and party:
        get_db().execute(
            "INSERT INTO candidates(name,party,manifesto) VALUES(?,?,?)",
            (name, party, manifesto)
        )
        get_db().commit()
        flash("Candidate added.", "success")
    else:
        flash("Candidate name and party are required.", "danger")
    return redirect(url_for("admin"))

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
