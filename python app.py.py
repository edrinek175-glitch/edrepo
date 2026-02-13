# ==========================
# IMPORT REQUIRED MODULES
# ==========================

from flask import Flask, render_template, request, redirect, session
import sqlite3
import hashlib

# ==========================
# CREATE FLASK APP
# ==========================

app = Flask(__name__)
app.secret_key = "very_secure_secret_key"

# ==========================
# DATABASE INITIALIZATION
# ==========================

def init_db():
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    # USERS TABLE
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT,
        balance REAL DEFAULT 0,
        attempts INTEGER DEFAULT 0
    )
    """)

    # TRANSACTIONS TABLE
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender TEXT,
        receiver TEXT,
        amount REAL,
        type TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ==========================
# PASSWORD HASH FUNCTION
# ==========================

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# ==========================
# CREATE DEFAULT ADMIN
# ==========================

def create_admin():
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE username='admin'")
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            ("admin", hash_password("admin123"), "admin")
        )
        conn.commit()

    conn.close()

create_admin()

# ==========================
# LOGIN ROUTE
# ==========================

@app.route("/", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        username = request.form["username"]
        password = hash_password(request.form["password"])

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE username=?", (username,))
        user = cursor.fetchone()

        if user:
            if user[5] >= 3:
                return "Account Locked. Contact Admin."

            if password == user[2]:
                session["user"] = username
                session["role"] = user[3]

                cursor.execute("UPDATE users SET attempts=0 WHERE username=?", (username,))
                conn.commit()

                if user[3] == "admin":
                    return redirect("/admin")
                else:
                    return redirect("/dashboard")
            else:
                cursor.execute("UPDATE users SET attempts=attempts+1 WHERE username=?", (username,))
                conn.commit()
                return "Invalid credentials"

        conn.close()

    return render_template("login.html")

# ==========================
# USER DASHBOARD
# ==========================

@app.route("/dashboard")
def dashboard():

    if "user" not in session:
        return redirect("/")

    username = session["user"]

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("SELECT balance FROM users WHERE username=?", (username,))
    balance = cursor.fetchone()[0]

    cursor.execute("SELECT * FROM transactions WHERE sender=? OR receiver=?", (username, username))
    transactions = cursor.fetchall()

    conn.close()

    return render_template("user_dashboard.html",
                           user=username,
                           balance=balance,
                           transactions=transactions)

# ==========================
# ADMIN DASHBOARD
# ==========================

@app.route("/admin")
def admin():

    if session.get("role") != "admin":
        return redirect("/")

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("SELECT username, role, balance FROM users")
    users = cursor.fetchall()

    conn.close()

    return render_template("admin_dashboard.html", users=users)

# ==========================
# CREATE USER
# ==========================

@app.route("/create_user", methods=["POST"])
def create_user():

    if session.get("role") != "admin":
        return redirect("/")

    username = request.form["username"]
    password = hash_password(request.form["password"])

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        (username, password, "user")
    )

    conn.commit()
    conn.close()

    return redirect("/admin")

# ==========================
# DEPOSIT
# ==========================

@app.route("/deposit", methods=["POST"])
def deposit():

    amount = float(request.form["amount"])
    username = session["user"]

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("UPDATE users SET balance=balance+? WHERE username=?", (amount, username))
    cursor.execute("INSERT INTO transactions (sender, receiver, amount, type) VALUES (?, ?, ?, ?)",
                   (username, username, amount, "Deposit"))

    conn.commit()
    conn.close()

    return redirect("/dashboard")

# ==========================
# WITHDRAW
# ==========================

@app.route("/withdraw", methods=["POST"])
def withdraw():

    amount = float(request.form["amount"])
    username = session["user"]

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("SELECT balance FROM users WHERE username=?", (username,))
    balance = cursor.fetchone()[0]

    if balance >= amount:
        cursor.execute("UPDATE users SET balance=balance-? WHERE username=?", (amount, username))
        cursor.execute("INSERT INTO transactions (sender, receiver, amount, type) VALUES (?, ?, ?, ?)",
                       (username, username, amount, "Withdraw"))
        conn.commit()

    conn.close()
    return redirect("/dashboard")

# ==========================
# TRANSFER
# ==========================

@app.route("/transfer", methods=["POST"])
def transfer():

    receiver = request.form["receiver"]
    amount = float(request.form["amount"])
    sender = session["user"]

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("SELECT balance FROM users WHERE username=?", (sender,))
    sender_balance = cursor.fetchone()[0]

    if sender_balance >= amount:
        cursor.execute("UPDATE users SET balance=balance-? WHERE username=?", (amount, sender))
        cursor.execute("UPDATE users SET balance=balance+? WHERE username=?", (amount, receiver))
        cursor.execute("INSERT INTO transactions (sender, receiver, amount, type) VALUES (?, ?, ?, ?)",
                       (sender, receiver, amount, "Transfer"))
        conn.commit()

    conn.close()
    return redirect("/dashboard")

# ==========================
# LOGOUT
# ==========================

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ==========================
# RUN SERVER
# ==========================

if __name__ == "__main__":
    app.run(debug=True)
