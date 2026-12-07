"""Price It — SQLite storage.

One database file, one schema. Every row carries a user_id, and every
query filters on it: a user only ever sees their own jobs, customers
and money. There is no cross-user query anywhere in the app.
"""

import sqlite3
from datetime import date, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    floor_rate REAL NOT NULL DEFAULT 52.63,
    subscription_status TEXT NOT NULL DEFAULT 'trial',
    trial_start TEXT NOT NULL,
    trial_end TEXT NOT NULL,
    stripe_customer_id TEXT DEFAULT '',
    stripe_subscription_id TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    address TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    last_contact TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    customer_name TEXT NOT NULL DEFAULT '',
    address TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    price REAL NOT NULL DEFAULT 0,
    ex_vat REAL DEFAULT 0,
    deposit REAL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'To quote',
    due_date TEXT DEFAULT '',
    paid_date TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    quote_json TEXT DEFAULT '',
    ai_draft INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    amount REAL NOT NULL DEFAULT 0,
    paid_on TEXT NOT NULL DEFAULT '',
    note TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
"""

STATUSES = ["To quote", "Quoted", "Booked", "Done", "Paid"]
# One-tap advance: each status moves to the next, Paid stays Paid.
NEXT_STATUS = {
    "To quote": "Quoted",
    "Quoted": "Booked",
    "Booked": "Done",
    "Done": "Paid",
    "Paid": "Paid",
}


def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path):
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def today():
    return date.today().isoformat()


def trial_window():
    start = date.today()
    return start.isoformat(), (start + timedelta(days=28)).isoformat()
