import os
import sqlite3
from werkzeug.security import generate_password_hash


def get_db_path():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "library.db")


def init_db():
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'General',
            status TEXT NOT NULL DEFAULT 'Available'
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS borrowed_books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            borrow_date TEXT NOT NULL,
            return_date TEXT,
            status TEXT NOT NULL DEFAULT 'Borrowed',
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (book_id) REFERENCES books (id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS study_resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            resource_type TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL DEFAULT '',
            file_name TEXT,
            link_label TEXT NOT NULL
        )
    """)

    book_count = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    if book_count == 0:
        sample_books = [
            ("Introduction to Algorithms", "Thomas H. Cormen", "Algorithms", "Available"),
            ("Clean Code", "Robert C. Martin", "Programming", "Available"),
            ("Database System Concepts", "Abraham Silberschatz", "Database", "Available"),
        ]
        conn.executemany(
            "INSERT INTO books (title, author, category, status) VALUES (?, ?, ?, ?)",
            sample_books
        )

    res_count = conn.execute("SELECT COUNT(*) FROM study_resources").fetchone()[0]
    if res_count == 0:
        sample_resources = [
            (
                "note",
                "Data Structures - Chapter 1 Notes",
                "Arrays, Linked Lists, Stacks, Queues এবং Time Complexity-এর মূল ধারণা এখানে দেওয়া আছে।",
                None,
                "View Notes"
            ),
            (
                "question",
                "Midterm Exam Question Paper 2025",
                "Section A (Short Questions) এবং Section B (Problem Solving) — বিগত মিডটার্ম পরীক্ষার প্রশ্নপত্র।",
                None,
                "View Paper"
            ),
        ]
        conn.executemany(
            """
            INSERT INTO study_resources (resource_type, title, content, file_name, link_label)
            VALUES (?, ?, ?, ?, ?)
            """,
            sample_resources
        )

    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        conn.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            ("2420662", generate_password_hash("1234"))
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")