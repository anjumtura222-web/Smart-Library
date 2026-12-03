import os
import sqlite3
from datetime import date, datetime
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, send_from_directory
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from database import init_db, get_db_path

app = Flask(__name__)
app.secret_key = "smart-library-secret-key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "resources")
ALLOWED_EXTENSIONS = {"pdf", "txt", "doc", "docx", "png", "jpg", "jpeg"}
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
init_db()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_db_connection():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/")
def home():
    q = request.args.get("q", "").strip()
    conn = get_db_connection()

    if q:
        like = f"%{q}%"
        books = conn.execute(
            """
            SELECT * FROM books
            WHERE title LIKE ? OR author LIKE ? OR category LIKE ?
            ORDER BY id DESC
            """,
            (like, like, like)
        ).fetchall()
    else:
        books = conn.execute("SELECT * FROM books ORDER BY id DESC").fetchall()

    notes = conn.execute(
        "SELECT * FROM study_resources WHERE resource_type = 'note' ORDER BY id ASC"
    ).fetchall()

    questions = conn.execute(
        "SELECT * FROM study_resources WHERE resource_type = 'question' ORDER BY id ASC"
    ).fetchall()

    history = []
    if "user_id" in session:
        history = conn.execute(
            """
            SELECT bb.id AS borrow_id, b.title, b.author,
                   bb.borrow_date, bb.return_date, bb.status
            FROM borrowed_books bb
            JOIN books b ON b.id = bb.book_id
            WHERE bb.user_id = ?
            ORDER BY bb.id DESC
            """,
            (session["user_id"],)
        ).fetchall()

    conn.close()
    return render_template(
        "index.html",
        books=books,
        search_query=q,
        notes=notes,
        questions=questions,
        history=history
    )


@app.route("/admin")
def admin():
    return render_template("admin.html")


@app.route("/add_book", methods=["POST"])
def add_book():
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    category = request.form.get("category", "").strip() or "General"

    if not title or not author:
        flash("Book title and author are required.", "error")
        return redirect(url_for("admin"))

    conn = get_db_connection()
    conn.execute(
        "INSERT INTO books (title, author, category, status) VALUES (?, ?, ?, 'Available')",
        (title, author, category)
    )
    conn.commit()
    conn.close()
    flash("Book added to database successfully.", "success")
    return redirect(url_for("home"))


@app.route("/add_resource", methods=["POST"])
def add_resource():
    resource_type = request.form.get("resource_type", "note").strip()
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()

    if resource_type not in ("note", "question"):
        resource_type = "note"

    if not title:
        flash("Resource title is required.", "error")
        return redirect(url_for("admin"))

    saved_filename = None
    uploaded = request.files.get("resource_file")
    if uploaded and uploaded.filename:
        if allowed_file(uploaded.filename):
            safe_name = secure_filename(uploaded.filename)
            unique_name = f"{int(datetime.now().timestamp())}_{safe_name}"
            uploaded.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
            saved_filename = unique_name
        else:
            flash("Unsupported file format. Allowed: pdf, txt, doc, docx, png, jpg, jpeg.", "error")
            return redirect(url_for("admin"))

    link_label = "View Notes" if resource_type == "note" else "View Paper"

    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO study_resources (resource_type, title, content, file_name, link_label)
        VALUES (?, ?, ?, ?, ?)
        """,
        (resource_type, title, content, saved_filename, link_label)
    )
    conn.commit()
    conn.close()

    flash("Study resource added successfully.", "success")
    return redirect(url_for("home"))


@app.route("/resource/<int:res_id>")
def view_resource(res_id):
    conn = get_db_connection()
    resource = conn.execute(
        "SELECT * FROM study_resources WHERE id = ?",
        (res_id,)
    ).fetchone()
    conn.close()

    if not resource:
        flash("Resource not found.", "error")
        return redirect(url_for("home"))

    return render_template("resource_view.html", resource=resource)


@app.route("/resource/file/<path:filename>")
def download_resource_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=False)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not username or not password:
            flash("User ID and password are required.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        elif len(password) < 4:
            flash("Password must be at least 4 characters.", "error")
        else:
            conn = get_db_connection()
            try:
                conn.execute(
                    "INSERT INTO users (username, password) VALUES (?, ?)",
                    (username, generate_password_hash(password))
                )
                conn.commit()
                flash("Account created successfully! Please login.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("User ID already exists.", "error")
            finally:
                conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("Logged in successfully.", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid User ID or password.", "error")

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good Morning"
    elif hour < 17:
        greeting = "Good Afternoon"
    else:
        greeting = "Good Evening"

    conn = get_db_connection()
    borrowed_count = conn.execute(
        "SELECT COUNT(*) FROM borrowed_books WHERE user_id = ? AND status = 'Borrowed'",
        (session["user_id"],)
    ).fetchone()[0]
    total_books = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    conn.close()

    return render_template(
        "dashboard.html",
        greeting=greeting,
        username=session["username"],
        borrowed_count=borrowed_count,
        total_books=total_books
    )


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))


@app.route("/borrow/<int:book_id>", methods=["POST"])
def borrow_book(book_id):
    if "user_id" not in session:
        flash("Please login first to borrow a book.", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()
    book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()

    if book and book["status"] == "Available":
        conn.execute("UPDATE books SET status = 'Borrowed' WHERE id = ?", (book_id,))
        conn.execute(
            """
            INSERT INTO borrowed_books (user_id, book_id, borrow_date, status)
            VALUES (?, ?, ?, 'Borrowed')
            """,
            (session["user_id"], book_id, str(date.today()))
        )
        conn.commit()
        flash(f"'{book['title']}' borrowed successfully.", "success")
    else:
        flash("This book is currently not available.", "error")

    conn.close()
    return redirect(url_for("home"))


@app.route("/borrow_list")
def borrow_list():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    records = conn.execute(
        """
        SELECT bb.id AS borrow_id, b.title, b.author, b.category,
               bb.borrow_date, bb.return_date, bb.status AS borrow_status
        FROM borrowed_books bb
        JOIN books b ON b.id = bb.book_id
        WHERE bb.user_id = ?
        ORDER BY bb.id DESC
        """,
        (session["user_id"],)
    ).fetchall()
    conn.close()
    return render_template("borrow_list.html", records=records)


@app.route("/return/<int:borrow_id>", methods=["POST"])
def return_book(borrow_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    rec = conn.execute(
        "SELECT * FROM borrowed_books WHERE id = ? AND user_id = ?",
        (borrow_id, session["user_id"])
    ).fetchone()

    if rec and rec["status"] == "Borrowed":
        conn.execute(
            "UPDATE borrowed_books SET status = 'Returned', return_date = ? WHERE id = ?",
            (str(date.today()), borrow_id)
        )
        conn.execute("UPDATE books SET status = 'Available' WHERE id = ?", (rec["book_id"],))
        conn.commit()
        flash("Book returned successfully.", "success")

    conn.close()
    return redirect(url_for("borrow_list"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)