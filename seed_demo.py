"""Seed a demo account for Steven to test Price It.

Demo login:  steven@priceit.example  /  Demo1234!
Change the password after first login (Account page does not yet
offer a password change — delete and re-create, or ask for one).

The demo account has ONE job, clearly labelled as the example from
the Price It Right book, so Steven can see how the tracker works
and then delete it:
    £2,785.37 ex VAT / £3,342.45 inc VAT, 30% deposit £1,002.73.

Usage:  python3 seed_demo.py [--db price-it.db]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from price_it import auth
from price_it.db import connect, init_db, today, trial_window

EMAIL = "steven@priceit.example"
PASSWORD = "Demo1234!"


def main():
    db_path = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else "price-it.db"
    init_db(db_path)
    conn = connect(db_path)
    try:
        row = conn.execute("SELECT id FROM users WHERE email = ?", (EMAIL,)).fetchone()
        if row:
            user_id = row["id"]
            print(f"Demo account already exists: {EMAIL}")
        else:
            start, end = trial_window()
            cur = conn.execute(
                "INSERT INTO users (email, password_hash, name, floor_rate,"
                " subscription_status, trial_start, trial_end, created_at)"
                " VALUES (?, ?, 'Steven (demo)', 52.6316, 'trial', ?, ?, ?)",
                (EMAIL, auth.hash_password(PASSWORD), start, end, today()))
            user_id = cur.lastrowid
            print(f"Demo account created: {EMAIL} / {PASSWORD}")
        existing = conn.execute(
            "SELECT 1 FROM jobs WHERE user_id = ? AND description LIKE 'Example job%'",
            (user_id,)).fetchone()
        if not existing:
            cust = conn.execute(
                "INSERT INTO customers (user_id, name, address, phone, notes,"
                " last_contact, created_at) VALUES (?, 'Example Customer — delete me',"
                " '35 Bedale Road, Aiskew', '07000 000000', 'Example customer from the book.', ?, ?)",
                (user_id, today(), today())).lastrowid
            conn.execute(
                "INSERT INTO jobs (user_id, customer_id, customer_name, address, phone,"
                " description, price, ex_vat, deposit, status, due_date, paid_date,"
                " notes, quote_json, ai_draft, created_at, updated_at)"
                " VALUES (?, ?, 'Example Customer — delete me', '35 Bedale Road, Aiskew',"
                " '07000 000000', 'Example job (book worked example)', 3342.45, 2785.37,"
                " 1002.73, 'Quoted', ?, '', 'Book worked example: materials £850 + 15% markup, "
                "20 hours at £52.63/hour, contingency 10%, profit 20%, VAT 20%.', '', 0, ?, ?)",
                (user_id, cust, today(), today(), today()))
            print("Example job seeded: £2,785.37 ex VAT / £3,342.45 inc VAT.")
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    main()
