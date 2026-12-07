"""Price It — end-to-end test (no external services needed).

Starts the real server on a throwaway port with a throwaway database
and drives it over HTTP with two users, checking:
  1. sign-up / log-in works for two users, and neither can see the
     other's jobs, customers or money (data isolation);
  2. add a job, move it through statuses (one tap at a time);
  3. quote builder with the book's worked example =
     £2,785.37 ex VAT / £3,342.45 inc VAT, deposit £1,002.73;
  4. Money totals and Paperwork lists;
  5. AI draft flow with NO key set — labelled rule-based fallback,
     draft is NOT saved automatically;
  6. Stripe checkout with no keys — disabled, with a plain message.

Run:  python3 tests/test_end_to_end.py
Exit 0 = all checks passed.
"""

import http.cookiejar
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PORT = 18765
BASE = f"http://127.0.0.1:{PORT}"

CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append((name, bool(condition), detail))
    print(("PASS " if condition else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not condition:
        raise AssertionError(name)


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar))

    def get(self, path):
        with self.opener.open(BASE + path, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8", "ignore")

    def post(self, path, data, files=None):
        if files:
            boundary = "----testboundary"
            body = b""
            for key, value in data.items():
                body += (f"--{boundary}\r\nContent-Disposition: form-data; "
                         f"name=\"{key}\"\r\n\r\n{value}\r\n").encode()
            for key, (filename, content) in files.items():
                body += (f"--{boundary}\r\nContent-Disposition: form-data; "
                         f"name=\"{key}\"; filename=\"{filename}\"\r\n"
                         f"Content-Type: image/jpeg\r\n\r\n").encode() + content + b"\r\n"
            body += f"--{boundary}--\r\n".encode()
            req = urllib.request.Request(
                BASE + path, data=body,
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                method="POST")
        else:
            req = urllib.request.Request(
                BASE + path, data=urllib.parse.urlencode(data).encode(),
                method="POST")
        try:
            with self.opener.open(req, timeout=10) as resp:
                return resp.status, resp.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8", "ignore")

    def csrf(self, html):
        match = re.search(r'name="csrf" value="([^"]+)"', html)
        return match.group(1) if match else ""

    def signup(self, name, email, password):
        return self.post("/signup", {"name": name, "email": email, "password": password})

    def login(self, email, password):
        return self.post("/login", {"email": email, "password": password})


def main():
    tmpdir = tempfile.mkdtemp(prefix="price-it-test-")
    db_path = os.path.join(tmpdir, "test.db")
    env = dict(os.environ, PRICE_IT_DB=db_path, PORT=str(PORT),
               HOST="127.0.0.1", SECRET_KEY="test-secret-key",
               AI_API_KEY="", STRIPE_SECRET_KEY="", STRIPE_PRICE_ID="")
    proc = subprocess.Popen(
        [sys.executable, "app.py"], cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        # Wait for the server to answer.
        for _ in range(50):
            try:
                urllib.request.urlopen(BASE + "/login", timeout=2)
                break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError("server did not start:\n" +
                               proc.stdout.read().decode("utf-8", "ignore"))

        # --- Unit check: quote maths, before any HTTP ---
        from price_it.pricing import calculate_quote
        result = calculate_quote(materials=850, markup_pc=15, consumables=35,
                                 travel=45, hours=20, floor_rate="52.63",
                                 contingency_pc=10, profit_pc=20, vat_pc=20,
                                 deposit_pc=30)
        check("quote maths ex VAT £2,785.37", str(result["ex_vat"]) == "2785.37", str(result))
        check("quote maths inc VAT £3,342.45", str(result["inc_vat"]) == "3342.45")
        check("quote maths deposit £1,002.73", str(result["deposit"]) == "1002.73")
        check("quote maths balance £2,339.72", str(result["balance"]) == "2339.72")

        # --- Two users ---
        alice = Client()
        status, _ = alice.signup("Alice Builder", "alice@example.com", "Password123")
        check("Alice signs up", status in (200, 303), f"status {status}")
        bob = Client()
        status, _ = bob.signup("Bob Builder", "bob@example.com", "Password123")
        check("Bob signs up", status in (200, 303), f"status {status}")

        # --- Alice adds a job, moves it through statuses ---
        _, html = alice.get("/jobs/new")
        csrf = alice.csrf(html)
        status, _ = alice.post("/jobs/new", {
            "csrf": csrf, "customer_name": "Smiths", "address": "1 High Street",
            "phone": "07000 111111", "description": "Bathroom refit",
            "price": "3342.45", "status": "Quoted", "due_date": "2026-12-20",
            "notes": ""})
        check("Alice adds a job", status in (200, 303), f"status {status}")
        _, html = alice.get("/jobs")
        check("Alice sees her job", "Bathroom refit" in html and "Smiths" in html)
        match = re.search(r"/jobs/(\d+)/move", html)
        check("job has a move button", bool(match))
        job_id = match.group(1)
        _, html = alice.get("/jobs")
        status, _ = alice.post(f"/jobs/{job_id}/move", {"csrf": alice.csrf(html)})
        _, html = alice.get("/jobs")
        check("one-tap move Quoted -> Booked", "Booked" in html, f"status {status}")

        # --- Isolation: Bob cannot see Alice's job or money ---
        _, html = bob.get("/jobs")
        check("Bob cannot see Alice's job", "Bathroom refit" not in html)
        _, html = bob.get("/money")
        check("Bob's money is £0.00", "£0.00" in html)
        _, html = alice.get("/money")
        check("Alice's money shows £3,342.45 quoted", "£3,342.45" in html)

        # --- Quote builder over HTTP, worked example ---
        _, html = alice.get("/quote")
        status, html = alice.post("/quote", {
            "csrf": alice.csrf(html), "materials": "850", "markup_pc": "15",
            "consumables": "35", "travel": "45", "hours": "20",
            "floor_rate": "52.63", "contingency_pc": "10", "profit_pc": "20",
            "vat_pc": "20", "deposit_pc": "30"})
        check("quote page shows £2,785.37 ex VAT", "£2,785.37" in html)
        check("quote page shows £3,342.45 inc VAT", "£3,342.45" in html)
        check("quote page shows £1,002.73 deposit", "£1,002.73" in html)

        # --- Part payments: deposit, then the balance ---
        _, html = alice.get(f"/jobs/{job_id}/pay")
        check("record payment page loads", "Record a payment" in html)
        status, _ = alice.post(f"/jobs/{job_id}/pay", {
            "csrf": alice.csrf(html), "amount": "1002.73",
            "paid_on": "2026-12-07", "note": "Deposit"})
        check("deposit payment recorded", status in (200, 303), f"status {status}")
        _, html = alice.get("/jobs")
        check("job card shows deposit paid",
              "Paid £1,002.73 of £3,342.45" in html and "£2,339.72 left" in html)
        _, html = alice.get("/money")
        check("money shows £1,002.73 paid after deposit", "£1,002.73" in html)
        check("money shows £2,339.72 owed after deposit", "£2,339.72" in html)
        _, html = alice.get(f"/jobs/{job_id}/pay")
        status, _ = alice.post(f"/jobs/{job_id}/pay", {
            "csrf": alice.csrf(html), "amount": "2339.72",
            "paid_on": "2026-12-07", "note": "Balance"})
        _, html = alice.get("/money")
        check("money shows £3,342.45 paid after balance", "£3,342.45" in html)
        _, html = alice.get("/jobs")
        check("job is Paid after balance", "Paid" in html)
        _, html = alice.get(f"/jobs/{job_id}/pay")
        check("fully paid job cannot take another payment",
              "already paid in full" in html.lower())

        # --- Paperwork: Alice's job is Paid in full, so nothing is owed ---
        _, html = alice.get("/paperwork")
        check("Paperwork loads", "Paperwork" in html)
        check("Paperwork shows money owed £0.00 after full payment", "£0.00" in html)

        # --- AI draft with no key: labelled fallback, not auto-saved ---
        _, html = alice.get("/jobs")
        status, html = alice.post("/ai/draft", {
            "csrf": alice.csrf(html),
            "text": "Smiths, bathroom, quoted £2800, start Monday"})
        check("AI draft returns a review page, not a save",
              "rule-based fallback" in html and "Smiths" in html)
        check("AI draft is labelled, not presented as real AI",
              "no ai key" in html.lower())
        _, html = alice.get("/jobs")
        check("AI draft was not auto-saved as a second job",
              html.count("Bathroom refit") == 1)

        # --- AI photo with no key: discarded, not stored ---
        _, html = alice.get("/jobs")
        status, html = alice.post("/ai/photo", {"csrf": alice.csrf(html)},
                                  files={"photo": ("notes.jpg", b"fake-jpeg-bytes")})
        check("photo without AI key is rejected honestly",
              "not stored" in html.lower() or "could not be read" in html.lower())

        # --- Stripe with no keys: disabled, plain message ---
        status, html = alice.get("/billing/checkout")
        check("Stripe checkout disabled without keys",
              "not set up yet" in html.lower(), f"status {status}")

        # --- Customers tab: Alice's customer is there, Bob's is empty ---
        _, html = alice.get("/customers")
        check("Alice sees Smiths in Customers", "Smiths" in html)
        _, html = bob.get("/customers")
        check("Bob sees no customers", "Smiths" not in html)

        # --- Export works for Alice, and only her data ---
        status, body = alice.get("/account/export")
        check("Alice can export her data", status == 200 and "Bathroom refit" in body)

        # --- Unauthenticated user is sent to login ---
        anon = Client()
        status, html = anon.get("/jobs")
        check("logged-out user is redirected to login",
              status in (200, 303) and ("Log in" in html or status == 303))

        print(f"\n{sum(1 for _, ok, _ in CHECKS if ok)}/{len(CHECKS)} checks passed.")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
