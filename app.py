"""Price It — the real product (v1).

Stack: Python 3.11+ standard library ONLY. No external dependencies.
SQLite for storage, PBKDF2 passwords, signed session cookies.
Run it with:  python3 app.py

Locked scope: 4 tabs only — Jobs, Customers, Money, Paperwork — plus the
quote builder inside Jobs. AI lives inside those tabs, never as a
fifth tab. Deliberately out of v1: invoicing, bank connections,
diary/calendar, materials ordering, team accounts, tax returns,
photo storage.
"""

import json
import os
import re
import sys
import urllib.parse
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from price_it import ai_service, auth, stripe_service
from price_it.db import NEXT_STATUS, STATUSES, connect, init_db, today, trial_window
from price_it.pricing import (DEFAULT_FLOOR_RATE, calculate_quote, gbp,
                              is_overdue, job_balance, job_paid_amount,
                              money_totals)
from price_it.templates import esc, flash, job_card, page

DB_PATH = os.environ.get("PRICE_IT_DB", os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "price-it.db"))
PORT = int(os.environ.get("PORT", "5000"))
HOST = os.environ.get("HOST", "127.0.0.1")


def load_dotenv():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv()
init_db(DB_PATH)


# ---------------------------------------------------------------- helpers

def get_user(conn, handler):
    cookie = handler.cookies.get("priceit_session", "")
    user_id = auth.read_session_cookie(cookie)
    if not user_id:
        return None
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return row


def csrf_token(handler):
    token = handler.cookies.get("priceit_csrf", "")
    if not token:
        token = auth.new_csrf_token()
    return token


def check_csrf(handler, form):
    return form.get("csrf", [""])[0] == handler.cookies.get("priceit_csrf", "")


def user_jobs(conn, user_id):
    rows = conn.execute(
        "SELECT * FROM jobs WHERE user_id = ? ORDER BY due_date, id DESC",
        (user_id,)).fetchall()
    paid = {}
    try:
        for row in conn.execute(
                "SELECT job_id, SUM(amount) AS total FROM payments "
                "WHERE user_id = ? GROUP BY job_id", (user_id,)).fetchall():
            paid[row["job_id"]] = float(row["total"] or 0)
    except Exception:
        paid = {}
    jobs = []
    for row in rows:
        job = dict(row)
        job["_next"] = NEXT_STATUS.get(job["status"], "Quoted")
        job["paid_amount"] = paid.get(job["id"], 0)
        job["balance"] = max(float(job["price"] or 0) - job["paid_amount"], 0)
        jobs.append(job)
    return jobs


def user_payments(conn, user_id):
    try:
        rows = conn.execute(
            "SELECT * FROM payments WHERE user_id = ? "
            "ORDER BY paid_on DESC, id DESC", (user_id,)).fetchall()
    except Exception:
        return []
    return [dict(r) for r in rows]


def find_or_create_customer(conn, user_id, name, address="", phone=""):
    name = (name or "").strip()
    if not name:
        return None
    row = conn.execute(
        "SELECT * FROM customers WHERE user_id = ? AND lower(name) = lower(?)",
        (user_id, name)).fetchone()
    if row:
        conn.execute("UPDATE customers SET address = ?, phone = ?, last_contact = ? "
                     "WHERE id = ?", (address, phone, today(), row["id"]))
        return row["id"]
    cur = conn.execute(
        "INSERT INTO customers (user_id, name, address, phone, notes, "
        "last_contact, created_at) VALUES (?, ?, ?, ?, '', ?, ?)",
        (user_id, name, address, phone, today(), today()))
    return cur.lastrowid


def create_job(conn, user_id, data):
    customer_id = find_or_create_customer(
        conn, user_id, data.get("customer_name", ""),
        data.get("address", ""), data.get("phone", ""))
    cur = conn.execute(
        "INSERT INTO jobs (user_id, customer_id, customer_name, address, phone,"
        " description, price, ex_vat, deposit, status, due_date, paid_date,"
        " notes, quote_json, ai_draft, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, customer_id, data.get("customer_name", ""),
         data.get("address", ""), data.get("phone", ""),
         data.get("description", ""), float(data.get("price") or 0),
         float(data.get("ex_vat") or 0), float(data.get("deposit") or 0),
         data.get("status", "To quote"), data.get("due_date", ""),
         data.get("paid_date", ""), data.get("notes", ""),
         data.get("quote_json", ""), int(data.get("ai_draft") or 0),
         today(), today()))
    return cur.lastrowid


# ---------------------------------------------------------------- handler

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    # -- request plumbing
    @property
    def cookies(self):
        raw = self.headers.get("Cookie", "")
        out = {}
        for part in raw.split(";"):
            if "=" in part:
                key, value = part.strip().split("=", 1)
                out[key] = value
        return out

    def send_html(self, body, status=200, extra_cookies=None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        for cookie in (extra_cookies or []):
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, path, extra_cookies=None, message=None):
        if message:
            path = f"{path}?msg={urllib.parse.quote(message)}"
        self.send_response(303)
        self.send_header("Location", path)
        for cookie in (extra_cookies or []):
            self.send_header("Set-Cookie", cookie)
        self.end_headers()

    def read_form(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" in ctype:
            return self._read_multipart(raw, ctype), raw
        return urllib.parse.parse_qs(raw.decode("utf-8", "ignore")), raw

    def _read_multipart(self, raw, ctype):
        match = re.search(r"boundary=([^;]+)", ctype)
        if not match:
            return {}
        boundary = ("--" + match.group(1).strip()).encode()
        out, files = {}, {}
        for part in raw.split(boundary):
            if b"\r\n\r\n" not in part:
                continue
            head, body = part.split(b"\r\n\r\n", 1)
            body = body.rstrip(b"\r\n")
            name = re.search(rb'name="([^"]+)"', head)
            filename = re.search(rb'filename="([^"]*)"', head)
            if not name:
                continue
            key = name.group(1).decode()
            if filename and filename.group(1):
                files[key] = body  # held in memory only, never written to disk
            else:
                out[key] = [body.decode("utf-8", "ignore")]
        out["_files"] = files
        return out

    def msg(self):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        return query.get("msg", [""])[0]

    # -- routing
    def do_GET(self):
        self._route()

    def do_POST(self):
        self._route()

    def _route(self):
        parsed = urllib.parse.urlparse(self.path)
        path, method = parsed.path, self.command
        conn = connect(DB_PATH)
        try:
            user = get_user(conn, self)
            routes = {
                ("GET", "/"): lambda: self.redirect("/jobs" if user else "/login"),
                ("GET", "/login"): lambda: self.view_login(),
                ("POST", "/login"): lambda: self.do_login(conn),
                ("GET", "/signup"): lambda: self.view_signup(),
                ("POST", "/signup"): lambda: self.do_signup(conn),
                ("GET", "/logout"): lambda: self.do_logout(),
                ("GET", "/privacy"): lambda: self.view_privacy(user),
                ("GET", "/terms"): lambda: self.view_terms(user),
                ("GET", "/jobs"): lambda: self.view_jobs(conn, user),
                ("GET", "/jobs/new"): lambda: self.view_job_new(conn, user),
                ("POST", "/jobs/new"): lambda: self.do_job_new(conn, user),
                ("POST", "/ai/draft"): lambda: self.do_ai_draft(conn, user),
                ("POST", "/ai/photo"): lambda: self.do_ai_photo(conn, user),
                ("GET", "/quote"): lambda: self.view_quote(conn, user),
                ("POST", "/quote"): lambda: self.do_quote(conn, user),
                ("GET", "/customers"): lambda: self.view_customers(conn, user),
                ("GET", "/customers/new"): lambda: self.view_customer_new(conn, user),
                ("POST", "/customers/new"): lambda: self.do_customer_new(conn, user),
                ("GET", "/money"): lambda: self.view_money(conn, user),
                ("GET", "/paperwork"): lambda: self.view_paperwork(conn, user),
                ("GET", "/friday"): lambda: self.redirect("/paperwork"),
                ("GET", "/account"): lambda: self.view_account(conn, user),
                ("POST", "/account"): lambda: self.do_account(conn, user),
                ("GET", "/account/export"): lambda: self.do_export(conn, user),
                ("POST", "/account/delete"): lambda: self.do_delete_account(conn, user),
                ("GET", "/billing/checkout"): lambda: self.do_checkout(conn, user),
                ("GET", "/billing/success"): lambda: self.view_billing(conn, user, True),
                ("GET", "/billing/cancel"): lambda: self.view_billing(conn, user, False),
                ("POST", "/stripe/webhook"): lambda: self.do_webhook(conn),
            }
            # /jobs/<id>/move, /jobs/<id>/delete and /jobs/<id>/pay
            move = re.match(r"^/jobs/(\d+)/move$", path)
            delete = re.match(r"^/jobs/(\d+)/delete$", path)
            pay = re.match(r"^/jobs/(\d+)/pay$", path)
            if method == "POST" and move:
                return self.do_job_move(conn, user, int(move.group(1)))
            if method == "POST" and delete:
                return self.do_job_delete(conn, user, int(delete.group(1)))
            if method == "GET" and pay:
                return self.view_job_pay(conn, user, int(pay.group(1)))
            if method == "POST" and pay:
                return self.do_job_pay(conn, user, int(pay.group(1)))
            handler = routes.get((method, path))
            if handler:
                return handler()
            self.send_html(page("Not found", user, "<p>That page does not exist.</p>"), 404)
        finally:
            conn.close()

    def need_login(self, user):
        if not user:
            self.redirect("/login", message="Please log in first.")
            return True
        return False

    # -- auth pages
    def view_login(self):
        body = (flash(self.msg()) + "<div class=\"card\"><h2>Log in</h2>"
                "<form method=\"post\" action=\"/login\">"
                "<label>Email</label><input name=\"email\" type=\"email\" required>"
                "<label>Password</label><input name=\"password\" type=\"password\" required>"
                "<button type=\"submit\">Log in</button></form>"
                "<p>No account yet? <a href=\"/signup\">Sign up — free for 4 weeks, "
                "then £5 a month.</a></p></div>")
        self.send_html(page("Log in", None, body))

    def do_login(self, conn):
        form, _ = self.read_form()
        email = form.get("email", [""])[0].strip().lower()
        password = form.get("password", [""])[0]
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row or not auth.check_password(password, row["password_hash"]):
            return self.redirect("/login", message="Email or password did not match.")
        cookie = f"priceit_session={auth.make_session_cookie(row['id'])}; Path=/; HttpOnly"
        self.redirect("/jobs", extra_cookies=[cookie])

    def view_signup(self):
        body = (flash(self.msg()) + "<div class=\"card\"><h2>Sign up</h2>"
                "<p>Free for 4 weeks. After that, £5 a month, locked in for "
                "founding users. Cancel any time.</p>"
                "<form method=\"post\" action=\"/signup\">"
                "<label>Your name</label><input name=\"name\" required>"
                "<label>Email</label><input name=\"email\" type=\"email\" required>"
                "<label>Password (8+ characters)</label>"
                "<input name=\"password\" type=\"password\" required minlength=\"8\">"
                "<button type=\"submit\">Create my account</button></form></div>")
        self.send_html(page("Sign up", None, body))

    def do_signup(self, conn):
        form, _ = self.read_form()
        name = form.get("name", [""])[0].strip()
        email = form.get("email", [""])[0].strip().lower()
        password = form.get("password", [""])[0]
        if len(password) < 8 or not name or "@" not in email:
            return self.redirect("/signup", message="Please fill in a name, a real email and a password of 8+ characters.")
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            return self.redirect("/signup", message="That email already has an account. Try logging in.")
        start, end = trial_window()
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, name, floor_rate,"
            " subscription_status, trial_start, trial_end, created_at)"
            " VALUES (?, ?, ?, 52.63, 'trial', ?, ?, ?)",
            (email, auth.hash_password(password), name, start, end, today()))
        conn.commit()
        cookie = f"priceit_session={auth.make_session_cookie(cur.lastrowid)}; Path=/; HttpOnly"
        self.redirect("/jobs", extra_cookies=[cookie],
                      message="Welcome to Price It — your free 4 weeks start now.")

    def do_logout(self):
        self.redirect("/login", extra_cookies=[
            "priceit_session=; Path=/; Max-Age=0",
            "priceit_csrf=; Path=/; Max-Age=0"])

    # -- static pages
    def view_privacy(self, user):
        body = """<div class="card"><h2>Privacy — in plain English</h2>
        <p>Price It stores what you put in: your jobs, your customers' names,
        addresses and phone numbers, and your money totals. That data belongs to you.</p>
        <ul><li>We never sell your data, and we never show it to another user.
        Each account only ever sees its own jobs and customers.</li>
        <li>If you use the built-in AI (voice notes, pad photos, paperwork drafts),
        the text or photo is sent to our AI provider to be read, and is not kept
        by them for training. Pad photos are never stored by Price It.</li>
        <li>Payments are handled by Stripe. Price It never sees or stores your
        card details.</li>
        <li>You can export all your data as a file, or delete your whole account
        and everything in it, from the Account page. Deleting is permanent.</li></ul></div>"""
        self.send_html(page("Privacy", user, body))

    def view_terms(self, user):
        body = """<div class="card"><h2>Terms — in plain English</h2>
        <ul><li>Price It is £5 a month after a free 4-week trial, locked in for
        founding users. You can cancel any time; you keep access until the end
        of the month you paid for.</li>
        <li>The quote builder is a guide based on your own floor rate. Check
        every quote before you send it — Price It is not responsible for a
        price you send to a customer.</li>
        <li>AI drafts are drafts. Nothing is sent to a customer without you
        approving it first. Check names, prices and dates before you save.</li>
        <li>Keep your login safe. If someone else gets in, they can see your
        jobs and customers.</li></ul></div>"""
        self.send_html(page("Terms", user, body))
    # -- Jobs tab
    def view_jobs(self, conn, user):
        if self.need_login(user):
            return
        csrf = csrf_token(self)
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        status_filter = query.get("status", [""])[0]
        jobs = user_jobs(conn, user["id"])
        if status_filter in STATUSES:
            jobs = [j for j in jobs if j["status"] == status_filter]
        elif status_filter == "Overdue":
            jobs = [j for j in jobs if is_overdue(j)]
        chips = ""
        for label, value in [("All", "")] + [(s, s) for s in STATUSES] + [("Overdue", "Overdue")]:
            if value == "" and not status_filter:
                selected = " selected"
            elif value == "Overdue" and status_filter == "Overdue":
                selected = " selected-overdue"
            elif value and value == status_filter:
                selected = " selected"
            else:
                selected = ""
            href = "/jobs" if value == "" else "/jobs?status=" + value
            chips += f'<a href="{href}" class="filter-pill{selected}">{label}</a>'
        cards = "".join(job_card(j, csrf) for j in jobs) or \
            "<p>No jobs yet. Add your first one — it takes under 30 seconds.</p>"
        ai_note = ("<p class=\"muted\">AI: " +
                   ("on — voice notes and pad photos are read by the built-in AI."
                    if ai_service.ai_configured() else
                    "off — no AI key is set, so drafts use the rule-based fallback. "
                    "See README to turn AI on.") + "</p>")
        body = (flash(self.msg()) +
                "<div class=\"card\"><h2>Jobs</h2>"
                "<div class=\"filter-row\">" + chips + "</div>"
                "<a class=\"btn\" href=\"/jobs/new\">+ Add a job</a>"
                "<a class=\"btn btn-secondary\" href=\"/quote\">Quote builder</a></div>"
                "<div class=\"card draft\"><h3>Let Muse do the paperwork</h3>"
                "<p class=\"muted\">Talk it in — AI draft. Say it or type it, like a voice note. "
                "The AI drafts the job; you check it before saving. "
                "Nothing is sent to a customer.</p>"
                "<form method=\"post\" action=\"/ai/draft\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                "<textarea name=\"text\" rows=\"3\" placeholder=\"e.g. Smiths, bathroom, quoted £2,800, start Monday\"></textarea>"
                "<button type=\"button\" id=\"mic\" class=\"btn-secondary\">Use my voice</button> "
                "<button type=\"submit\">Draft this job</button></form>"
                "<form method=\"post\" action=\"/ai/photo\" enctype=\"multipart/form-data\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                "<label>Or a photo of your pad notes (read once, never stored)</label>"
                "<input type=\"file\" name=\"photo\" accept=\"image/*\">"
                "<button type=\"submit\">Read photo and draft job</button></form>"
                f"{ai_note}</div>"
                "<script>var b=document.getElementById('mic');"
                "if(b && ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)){"
                "b.onclick=function(){var R=window.SpeechRecognition||window.webkitSpeechRecognition;"
                "var r=new R();r.lang='en-GB';r.onresult=function(e){"
                "document.querySelector('textarea[name=text]').value=e.results[0][0].transcript;};"
                "r.start();};}else if(b){b.style.display='none';}</script>"
                + cards)
        self.send_html(page("Jobs", user, body, active="Jobs"),
                       extra_cookies=[f"priceit_csrf={csrf}; Path=/"])

    def view_job_new(self, conn, user):
        if self.need_login(user):
            return
        csrf = csrf_token(self)
        body = ("<div class=\"card\"><h2>Add a job</h2>"
                "<form method=\"post\" action=\"/jobs/new\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                "<label>Customer name</label><input name=\"customer_name\" required>"
                "<label>Address</label><input name=\"address\">"
                "<label>Phone</label><input name=\"phone\" type=\"tel\">"
                "<label>What is the job?</label><input name=\"description\" required>"
                "<label>Price (inc VAT, £)</label><input name=\"price\" type=\"number\" step=\"0.01\" min=\"0\">"
                "<label>Due date</label><input name=\"due_date\" type=\"date\">"
                "<label>Status</label><select name=\"status\">" +
                "".join(f"<option>{s}</option>" for s in STATUSES) + "</select>"
                "<label>Notes</label><textarea name=\"notes\" rows=\"3\"></textarea>"
                "<button type=\"submit\">Save job</button></form></div>")
        self.send_html(page("Add a job", user, body, active="Jobs"))

    def do_job_new(self, conn, user):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/jobs", message="That form had expired — please try again.")
        data = {k: form.get(k, [""])[0] for k in
                ("customer_name", "address", "phone", "description", "price",
                 "status", "due_date", "notes")}
        if not data["customer_name"] or not data["description"]:
            return self.redirect("/jobs/new", message="A job needs a customer and a short description.")
        if data["status"] not in STATUSES:
            data["status"] = "To quote"
        create_job(conn, user["id"], data)
        conn.commit()
        self.redirect("/jobs", message="Job saved.")

    def do_job_move(self, conn, user, job_id):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/jobs", message="That form had expired — please try again.")
        row = conn.execute(
            "SELECT * FROM jobs WHERE id = ? AND user_id = ?", (job_id, user["id"])).fetchone()
        if not row:
            return self.redirect("/jobs", message="That job was not found.")
        nxt = NEXT_STATUS.get(row["status"], "Quoted")
        paid = today() if nxt == "Paid" else ""
        conn.execute("UPDATE jobs SET status = ?, paid_date = ?, updated_at = ? "
                     "WHERE id = ?", (nxt, paid, today(), job_id))
        conn.commit()
        self.redirect("/jobs", message=f"Job moved to {nxt}.")

    def do_job_delete(self, conn, user, job_id):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/jobs", message="That form had expired — please try again.")
        conn.execute("DELETE FROM jobs WHERE id = ? AND user_id = ?", (job_id, user["id"]))
        conn.execute("DELETE FROM payments WHERE job_id = ? AND user_id = ?",
                     (job_id, user["id"]))
        conn.commit()
        self.redirect("/jobs", message="Job deleted.")

    # -- Part payments: record a deposit or a payment on a job
    def view_job_pay(self, conn, user, job_id):
        if self.need_login(user):
            return
        csrf = csrf_token(self)
        jobs = {j["id"]: j for j in user_jobs(conn, user["id"])}
        job = jobs.get(job_id)
        if not job:
            return self.redirect("/jobs", message="That job was not found.")
        balance = job["balance"]
        if balance <= 0:
            return self.redirect("/jobs", message="That job is already paid in full.")
        payments = [p for p in user_payments(conn, user["id"])
                    if p["job_id"] == job_id]
        history = "".join(
            f"<li>{esc(p['paid_on'])} — {gbp(p['amount'])}"
            + (f" — {esc(p['note'])}" if p.get("note") else "") + "</li>"
            for p in payments) or "<li>No payments recorded yet.</li>"
        body = ("<div class=\"card\"><h2>Record a payment</h2>"
                f"<p><strong>{esc(job['description'])}</strong> — {esc(job['customer_name'])}</p>"
                f"<p>Job price: <strong>{gbp(job['price'])}</strong> · "
                f"Already paid: <strong>{gbp(job['paid_amount'])}</strong> · "
                f"Left to pay: <strong>{gbp(balance)}</strong></p>"
                "<form method=\"post\" action=\"/jobs/" + str(job_id) + "/pay\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                "<label>Amount received (£)</label>"
                f"<input name=\"amount\" type=\"number\" step=\"0.01\" min=\"0.01\" max=\"{balance:.2f}\" "
                f"value=\"{balance:.2f}\" required>"
                "<label>Date received</label>"
                f"<input name=\"paid_on\" type=\"date\" value=\"{today()}\">"
                "<label>Note (optional — e.g. deposit, bank transfer)</label>"
                "<input name=\"note\" placeholder=\"Deposit\">"
                "<button type=\"submit\">Record payment</button></form>"
                "<p class=\"muted\">If this payment covers the whole balance, "
                "the job is marked Paid automatically.</p></div>"
                f"<div class=\"card\"><h3>Payments so far</h3><ul>{history}</ul></div>")
        self.send_html(page("Record a payment", user, body, active="Jobs"))

    def do_job_pay(self, conn, user, job_id):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/jobs", message="That form had expired — please try again.")
        jobs = {j["id"]: j for j in user_jobs(conn, user["id"])}
        job = jobs.get(job_id)
        if not job:
            return self.redirect("/jobs", message="That job was not found.")
        data = {k: form.get(k, [""])[0] for k in ("amount", "paid_on", "note")}
        try:
            amount = float(data["amount"])
        except (TypeError, ValueError):
            amount = 0
        balance = job["balance"]
        if amount <= 0 or amount > balance + 0.005:
            return self.redirect(f"/jobs/{job_id}/pay",
                                 message=f"Enter an amount between £0.01 and {gbp(balance)}.")
        paid_on = (data["paid_on"] or "").strip() or today()
        conn.execute(
            "INSERT INTO payments (user_id, job_id, amount, paid_on, note, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (user["id"], job_id, round(amount, 2), paid_on,
             (data["note"] or "").strip(), today()))
        new_paid = round(job["paid_amount"] + amount, 2)
        if new_paid >= float(job["price"] or 0) - 0.005:
            conn.execute("UPDATE jobs SET status = 'Paid', paid_date = ?, updated_at = ? "
                         "WHERE id = ?", (paid_on, today(), job_id))
            message = (f"Payment of {gbp(amount)} recorded — "
                       f"{job['description']} is now paid in full.")
        else:
            left = float(job["price"] or 0) - new_paid
            message = (f"Payment of {gbp(amount)} recorded — "
                       f"{gbp(left)} left on {job['description']}.")
        conn.commit()
        self.redirect("/jobs", message=message)

    # -- AI drafts (inside Jobs; drafts are never saved automatically)
    def _draft_review(self, user, draft, source, note=""):
        csrf = csrf_token(self)
        label = ("AI draft" if source == "ai" else
                 "Draft — rule-based fallback (no AI key set)")
        body = (f"<div class=\"card draft\"><h2>{label}</h2>"
                f"{('<p>' + esc(note) + '</p>') if note else ''}"
                "<p class=\"muted\">Check every field before saving. "
                "Nothing is sent to a customer.</p>"
                "<form method=\"post\" action=\"/jobs/new\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                "<label>Customer name</label>"
                f"<input name=\"customer_name\" value=\"{esc(draft.get('customer_name'))}\" required>"
                "<label>What is the job?</label>"
                f"<input name=\"description\" value=\"{esc(draft.get('description'))}\" required>"
                "<label>Price (inc VAT, £)</label>"
                f"<input name=\"price\" type=\"number\" step=\"0.01\" value=\"{esc(draft.get('price'))}\">"
                "<label>Due date</label>"
                f"<input name=\"due_date\" type=\"date\" value=\"{esc(draft.get('due_date'))}\">"
                f"<input type=\"hidden\" name=\"status\" value=\"{esc(draft.get('status') or 'To quote')}\">"
                "<input type=\"hidden\" name=\"ai_draft\" value=\"1\">"
                "<button type=\"submit\">Save this job</button> "
                "<a class=\"btn btn-secondary\" href=\"/jobs\">Discard</a></form></div>")
        self.send_html(page("Review draft", user, body, active="Jobs"))

    def do_ai_draft(self, conn, user):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/jobs", message="That form had expired — please try again.")
        text = form.get("text", [""])[0]
        if not text.strip():
            return self.redirect("/jobs", message="Type or say a note first.")
        draft, source = ai_service.draft_job_from_text(text, user["floor_rate"])
        self._draft_review(user, draft, source)

    def do_ai_photo(self, conn, user):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/jobs", message="That form had expired — please try again.")
        files = form.get("_files", {})
        image = files.get("photo", b"")
        draft, source, note = ai_service.draft_job_from_photo(image)
        if draft is None:
            return self.redirect("/jobs", message=note)
        self._draft_review(user, draft, source, note=note)

    # -- Quote builder
    def view_quote(self, conn, user):
        if self.need_login(user):
            return
        self._quote_page(user, None, None)

    def do_quote(self, conn, user):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/quote", message="That form had expired — please try again.")
        inputs = {k: form.get(k, [""])[0] for k in
                  ("materials", "markup_pc", "consumables", "travel", "hours",
                   "floor_rate", "contingency_pc", "profit_pc", "vat_pc", "deposit_pc")}
        if not inputs["floor_rate"]:
            inputs["floor_rate"] = str(user["floor_rate"])
        result = calculate_quote(**inputs)
        self._quote_page(user, inputs, result)

    def _quote_page(self, user, inputs, result):
        csrf = csrf_token(self)
        defaults = {"materials": "850", "markup_pc": "15", "consumables": "35",
                    "travel": "45", "hours": "20", "floor_rate": str(user["floor_rate"]),
                    "contingency_pc": "10", "profit_pc": "20", "vat_pc": "20",
                    "deposit_pc": "30"}
        values = {**defaults, **(inputs or {})}
        fields = "".join(
            f"<label>{label}</label><input name=\"{name}\" type=\"number\" "
            f"step=\"0.01\" value=\"{esc(values[name])}\">"
            for name, label in [
                ("materials", "Materials (£)"), ("markup_pc", "Markup on materials (%)"),
                ("consumables", "Consumables (£)"), ("travel", "Travel (£)"),
                ("hours", "Labour hours"), ("floor_rate", "Your floor rate (£/hour)"),
                ("contingency_pc", "Contingency (%)"), ("profit_pc", "Profit (%)"),
                ("vat_pc", "VAT (%)"), ("deposit_pc", "Deposit (%)")])
        out = ""
        if result:
            out = ("<div class=\"card\"><h3>Your price</h3><table>"
                   f"<tr><td>Materials + markup</td><td>{gbp(result['materials_total'])}</td></tr>"
                   f"<tr><td>Labour ({esc(values['hours'])} hrs at {gbp(result['floor_rate'])}/hr)</td><td>{gbp(result['labour'])}</td></tr>"
                   f"<tr><td>Subtotal</td><td>{gbp(result['subtotal'])}</td></tr>"
                   f"<tr><td>Contingency</td><td>{gbp(result['contingency'])}</td></tr>"
                   f"<tr><td>Profit</td><td>{gbp(result['profit'])}</td></tr>"
                   f"<tr><td><strong>Total ex VAT</strong></td><td><strong>{gbp(result['ex_vat'])}</strong></td></tr>"
                   f"<tr><td>VAT</td><td>{gbp(result['vat'])}</td></tr>"
                   f"<tr><td><strong>Total inc VAT</strong></td><td><strong>{gbp(result['inc_vat'])}</strong></td></tr>"
                   f"<tr><td>Deposit ({esc(values['deposit_pc'])}%)</td><td>{gbp(result['deposit'])}</td></tr>"
                   f"<tr><td>Balance</td><td>{gbp(result['balance'])}</td></tr></table>"
                   "<p class=\"muted\">Your floor rate already includes overheads — "
                   "never add them again on top.</p>"
                   "<form method=\"post\" action=\"/jobs/new\">"
                   f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                   "<label>Customer name for this quote</label>"
                   "<input name=\"customer_name\" required>"
                   "<label>What is the job?</label><input name=\"description\" required>"
                   f"<input type=\"hidden\" name=\"price\" value=\"{result['inc_vat']}\">"
                   f"<input type=\"hidden\" name=\"ex_vat\" value=\"{result['ex_vat']}\">"
                   f"<input type=\"hidden\" name=\"deposit\" value=\"{result['deposit']}\">"
                   "<input type=\"hidden\" name=\"status\" value=\"Quoted\">"
                   f"<input type=\"hidden\" name=\"quote_json\" value=\"{esc(json.dumps({k: str(v) for k, v in result.items()}))}\">"
                   "<button type=\"submit\">Save as a quoted job</button></form></div>")
        body = ("<div class=\"card\"><h2>Quote builder</h2>"
                "<p class=\"muted\">The book's worked example is filled in — "
                "materials £850, 20 hours — so you can check it: it should come to "
                "<strong>£2,785.37 ex VAT / £3,342.45 inc VAT</strong>.</p>"
                "<form method=\"post\" action=\"/quote\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">{fields}"
                "<button type=\"submit\">Work out my price</button></form></div>" + out)
        self.send_html(page("Quote builder", user, body, active="Jobs"),
                       extra_cookies=[f"priceit_csrf={csrf}; Path=/"])

    # -- Customers tab
    def view_customers(self, conn, user):
        if self.need_login(user):
            return
        rows = conn.execute(
            "SELECT * FROM customers WHERE user_id = ? ORDER BY name", (user["id"],)).fetchall()
        cards = ""
        for row in rows:
            jobs = conn.execute(
                "SELECT description, status, price FROM jobs WHERE customer_id = ? "
                "ORDER BY id DESC", (row["id"],)).fetchall()
            job_list = "".join(
                f"<li>{esc(j['description'])} — {esc(j['status'])} — {gbp(j['price'])}</li>"
                for j in jobs) or "<li>No jobs yet.</li>"
            cards += (f"<div class=\"card\"><h3>{esc(row['name'])}</h3>"
                      f"<p>{esc(row['address'])} · {esc(row['phone'])}</p>"
                      f"<p class=\"muted\">Last contact: {esc(row['last_contact'] or '—')}</p>"
                      f"{('<p>' + esc(row['notes']) + '</p>') if row['notes'] else ''}"
                      f"<ul>{job_list}</ul></div>")
        body = (flash(self.msg()) + "<div class=\"card\"><h2>Customers</h2>"
                "<p><a class=\"btn\" href=\"/customers/new\">+ Add a customer</a></p></div>"
                + (cards or "<p>No customers yet — they appear here when you add a job.</p>"))
        self.send_html(page("Customers", user, body, active="Customers"))

    def view_customer_new(self, conn, user):
        if self.need_login(user):
            return
        csrf = csrf_token(self)
        body = ("<div class=\"card\"><h2>Add a customer</h2>"
                "<form method=\"post\" action=\"/customers/new\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                "<label>Name</label><input name=\"name\" required>"
                "<label>Address</label><input name=\"address\">"
                "<label>Phone</label><input name=\"phone\" type=\"tel\">"
                "<label>Notes</label><textarea name=\"notes\" rows=\"3\"></textarea>"
                "<button type=\"submit\">Save customer</button></form></div>")
        self.send_html(page("Add a customer", user, body, active="Customers"))

    def do_customer_new(self, conn, user):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/customers", message="That form had expired — please try again.")
        name = form.get("name", [""])[0].strip()
        if not name:
            return self.redirect("/customers/new", message="A customer needs a name.")
        conn.execute(
            "INSERT INTO customers (user_id, name, address, phone, notes, last_contact, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user["id"], name, form.get("address", [""])[0],
             form.get("phone", [""])[0], form.get("notes", [""])[0], today(), today()))
        conn.commit()
        self.redirect("/customers", message="Customer saved.")

    # -- Money tab
    def view_money(self, conn, user):
        if self.need_login(user):
            return
        jobs = user_jobs(conn, user["id"])
        payments = user_payments(conn, user["id"])
        totals = money_totals(jobs, payments)
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        answer = ""
        if "q" in query:
            overdue_jobs = [j for j in jobs if is_overdue(j)]
            answer = ("<div class=\"card\"><h3>What's owed?</h3>"
                      f"<p>You are owed <strong>{gbp(totals['owed'])}</strong> in total, "
                      f"of which <strong class=\"red\">{gbp(totals['overdue'])}</strong> is overdue.</p>"
                      + ("".join(f"<p>• {esc(j['customer_name'])} — {esc(j['description'])} — "
                                 f"{gbp(job_balance(j, payments))} left "
                                 f"(due {esc(j['due_date'])})</p>"
                                 for j in overdue_jobs) or "<p>Nothing overdue. Good going.</p>")
                      + "<p class=\"muted\">Calculated from your jobs — not a guess.</p></div>")
        overdue_list = "".join(
            f"<li>{esc(j['customer_name'])} — {esc(j['description'])} — {gbp(job_balance(j, payments))} left (due {esc(j['due_date'])})</li>"
            for j in jobs if is_overdue(j, payments)) or "<li>Nothing overdue.</li>"
        overdue_class = " red" if totals["overdue"] > 0 else ""
        body = (flash(self.msg()) + "<h2>Money</h2>"
                "<div class=\"stat-grid\">"
                "<div class=\"stat-card\"><p class=\"stat-label\">Total quoted</p>"
                f"<p class=\"stat-value\">{gbp(totals['quoted'])}</p></div>"
                "<div class=\"stat-card\"><p class=\"stat-label\">Paid</p>"
                f"<p class=\"stat-value green\">{gbp(totals['paid'])}</p></div>"
                "<div class=\"stat-card\"><p class=\"stat-label\">Owed</p>"
                f"<p class=\"stat-value\">{gbp(totals['owed'])}</p></div>"
                "<div class=\"stat-card\"><p class=\"stat-label\">Overdue</p>"
                f"<p class=\"stat-value{overdue_class}\">{gbp(totals['overdue'])}</p></div>"
                "<div class=\"stat-card\"><p class=\"stat-label\">Paid this month</p>"
                f"<p class=\"stat-value\">{gbp(totals['this_month_paid'])}</p></div>"
                "</div>"
                "<div class=\"card\"><h3>Ask Price It</h3>"
                "<p class=\"muted\">The built-in AI answers from your own jobs.</p>"
                "<form method=\"get\" action=\"/money\">"
                "<input type=\"hidden\" name=\"q\" value=\"owed\">"
                "<button type=\"submit\">What's owed?</button></form></div>" + answer +
                f"<div class=\"card\"><h3>Overdue</h3><ul>{overdue_list}</ul></div>")
        self.send_html(page("Money", user, body, active="Money"))

    # -- Paperwork tab
    def view_paperwork(self, conn, user):
        if self.need_login(user):
            return
        jobs = user_jobs(conn, user["id"])
        payments = user_payments(conn, user["id"])
        draft = ai_service.draft_paperwork(jobs, payments)
        source = ("AI-assisted" if draft["source"] == "ai" else "Calculated from your jobs")
        lines = "".join(f"<li>{esc(line)}</li>" for line in draft["summary_lines"])
        invoice_list = "".join(
            f"<li>{esc(j['customer_name'])} — {esc(j['description'])} — {gbp(job_balance(j, payments))} left to invoice</li>"
            for j in draft["to_invoice"]) or "<li>Nothing to invoice.</li>"
        chase_list = "".join(
            f"<li>{esc(j['customer_name'])} — {esc(j['description'])} — {gbp(job_balance(j, payments))} left "
            f"(due {esc(j['due_date'])})<br><span class=\"muted\">Draft chase: "
            f"“Hi {esc(j['customer_name'])}, just checking in on {gbp(job_balance(j, payments))} "
            f"for the {esc(j['description'])}. Could you let me know when you can pay? "
            f"Thanks.” — check it and send it yourself; Price It never sends messages.</span></li>"
            for j in draft["chases"]) or "<li>No chases overdue.</li>"
        body = (flash(self.msg()) + "<div class=\"card\"><h2>Paperwork</h2>"
                f"<p class=\"muted\">{source}. These are drafts for you to approve — "
                "nothing is sent without you.</p><ul>" + lines + "</ul></div>"
                f"<div class=\"card\"><h3>Invoices to send</h3><ul>{invoice_list}</ul></div>"
                f"<div class=\"card\"><h3>Overdue chases</h3><ul>{chase_list}</ul></div>")
        self.send_html(page("Paperwork", user, body, active="Paperwork"))

    # -- Account, billing, export, delete
    def view_account(self, conn, user):
        if self.need_login(user):
            return
        csrf = csrf_token(self)
        sub = user["subscription_status"]
        body = (flash(self.msg()) + "<div class=\"card\"><h2>Account</h2>"
                f"<p><strong>{esc(user['name'])}</strong> · {esc(user['email'])}</p>"
                f"<p>Subscription: <strong>{esc(sub)}</strong> · "
                f"Free trial until {esc(user['trial_end'])} · "
                "then £5 a month, locked in for founding users.</p>"
                "<p><a class=\"btn\" href=\"/billing/checkout\">Set up £5/month payment (Stripe test mode)</a></p>"
                "<form method=\"post\" action=\"/account\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                "<label>Your floor rate (£/hour) — already includes overheads</label>"
                f"<input name=\"floor_rate\" type=\"number\" step=\"0.01\" value=\"{esc(user['floor_rate'])}\">"
                "<button type=\"submit\">Save floor rate</button></form></div>"
                "<div class=\"card\"><h3>Your data</h3>"
                "<p><a class=\"btn btn-secondary\" href=\"/account/export\">Download all my data (JSON)</a></p>"
                "<form method=\"post\" action=\"/account/delete\" "
                "onsubmit=\"return confirm('Delete your whole account and all your jobs and customers? This cannot be undone.')\">"
                f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
                "<button type=\"submit\" class=\"btn-secondary\">Delete my account</button></form></div>")
        self.send_html(page("Account", user, body))

    def do_account(self, conn, user):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/account", message="That form had expired — please try again.")
        try:
            rate = float(form.get("floor_rate", ["52.63"])[0])
        except ValueError:
            rate = 52.63
        conn.execute("UPDATE users SET floor_rate = ? WHERE id = ?", (rate, user["id"]))
        conn.commit()
        self.redirect("/account", message="Floor rate saved.")

    def do_export(self, conn, user):
        if self.need_login(user):
            return
        jobs = [dict(r) for r in conn.execute(
            "SELECT * FROM jobs WHERE user_id = ?", (user["id"],)).fetchall()]
        customers = [dict(r) for r in conn.execute(
            "SELECT * FROM customers WHERE user_id = ?", (user["id"],)).fetchall()]
        payments = [dict(r) for r in conn.execute(
            "SELECT * FROM payments WHERE user_id = ?", (user["id"],)).fetchall()]
        data = json.dumps({"user": user["email"], "name": user["name"],
                           "floor_rate": user["floor_rate"],
                           "customers": customers, "jobs": jobs,
                           "payments": payments}, indent=2).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Disposition", "attachment; filename=price-it-export.json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_delete_account(self, conn, user):
        if self.need_login(user):
            return
        form, _ = self.read_form()
        if not check_csrf(self, form):
            return self.redirect("/account", message="That form had expired — please try again.")
        conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        conn.commit()
        self.redirect("/login", extra_cookies=["priceit_session=; Path=/; Max-Age=0"],
                      message="Your account and all your data have been deleted.")

    def do_checkout(self, conn, user):
        if self.need_login(user):
            return
        base = f"http://{self.headers.get('Host', 'localhost:5000')}"
        url, error = stripe_service.create_checkout_session(
            user_email=user["email"],
            success_url=f"{base}/billing/success",
            cancel_url=f"{base}/billing/cancel")
        if url:
            self.redirect(url)
        else:
            body = ("<div class=\"card\"><h2>Payments are not set up yet</h2>"
                    f"<p>{esc(error)}</p>"
                    "<p>To take real payments you need, in Stripe test mode first: "
                    "a £5/month price (STRIPE_PRICE_ID) and a test secret key "
                    "(STRIPE_SECRET_KEY). See the README. No money has been taken.</p>"
                    "<p><a href=\"/account\">Back to Account</a></p></div>")
            self.send_html(page("Billing", user, body))

    def view_billing(self, conn, user, success):
        if self.need_login(user):
            return
        if success:
            conn.execute("UPDATE users SET subscription_status = 'active' WHERE id = ?",
                         (user["id"],))
            conn.commit()
            body = ("<div class=\"card\"><h2>Thank you</h2>"
                    "<p>Your £5 a month subscription is set up. Welcome aboard.</p></div>")
        else:
            body = ("<div class=\"card\"><h2>Checkout cancelled</h2>"
                    "<p>No payment was taken. You can try again any time from Account.</p></div>")
        self.send_html(page("Billing", user, body))

    def do_webhook(self, conn):
        # Test-only helper: with PRICE_IT_TEST_MODE=1, a JSON body
        # {"email": "...", "subscription_status": "active"} simulates a
        # Stripe event. In production, verify the Stripe signature.
        if os.environ.get("PRICE_IT_TEST_MODE") != "1":
            self.send_html("Webhook requires a verified Stripe signature. "
                           "See README.", status=400)
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            payload = {}
        email = payload.get("email", "")
        status = payload.get("subscription_status", "active")
        conn.execute("UPDATE users SET subscription_status = ? WHERE email = ?",
                     (status, email))
        conn.commit()
        self.send_html("ok")


def main():
    print(f"Price It running at http://{HOST}:{PORT}  (DB: {DB_PATH})")
    print("AI configured:", ai_service.ai_configured())
    print("Stripe configured:", stripe_service.stripe_configured())
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
