"""Price It — HTML pages. Phone-first, plain trade language, £ formatting.

Restyled to match the Price It prototype: warm-grey page, white flat
cards, burnt-orange primary buttons, Archivo headings, fixed bottom
tab bar, no top header. Styling only — no maths, flow or pricing
changes. Keep this file Python 3.11-compatible: NEVER put a backslash
inside an f-string expression {…}.
"""

import html as html_lib

from .pricing import gbp, is_overdue

CSS = """
:root {
  --bg: #f3f3f1;
  --surface: #ffffff;
  --surface-2: #ececea;
  --text: #1b1e23;
  --dim: #5c6470;
  --border: #d9d9d4;
  --accent: #e8590c;
  --green: #15803d;
  --amber: #b45309;
  --red: #dc2626;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #131517;
    --surface: #1e2126;
    --surface-2: #2a2e35;
    --text: #f2f2ef;
    --dim: #a3abb8;
    --border: #34383f;
    --accent: #f97316;
  }
  .pill-to-quote { background: #2a2e35; color: #a3abb8; }
  .flash { background: #3a2f10; border-color: #8a6d1d; color: #f2f2ef; }
  .draft { background: #1e293b; border-color: #3b82f6; }
}
* { box-sizing: border-box; }
body { font-family: system-ui, -apple-system, sans-serif; margin: 0;
  background: var(--bg); color: var(--text); font-size: 17px; line-height: 1.45; }
h1, h2, h3, .big, .job-title, .job-price, .stat-value, button, .btn {
  font-family: 'Archivo', system-ui, -apple-system, sans-serif; }
h2 { font-size: 22px; font-weight: 800; margin: 0 0 8px; }
h3 { font-size: 18px; font-weight: 700; margin: 0 0 8px; }
main { padding: 20px 16px 112px; max-width: 672px; margin: 0 auto; }
.card { background: var(--surface); border: 1px solid var(--border);
  border-radius: 16px; padding: 16px; margin-bottom: 12px; }
.card h2, .card h3 { margin: 0 0 8px; }
.muted { color: var(--dim); font-size: 14px; }
.big { font-size: 26px; font-weight: 800; }
.red { color: var(--red); font-weight: 700; }
.green { color: var(--green); font-weight: 700; }
.pill { display: inline-block; padding: 4px 10px; border-radius: 999px;
  font-size: 12px; font-weight: 600; }
.pill-to-quote { background: var(--surface-2); color: var(--dim); }
.pill-quoted { background: #fef3c7; color: #92400e; }
.pill-booked { background: #e0f2fe; color: #0c4a6e; }
.pill-done { background: #ffedd5; color: #7c2d12; }
.pill-paid { background: #dcfce7; color: #14532d; }
.badge-overdue { display: inline-block; padding: 4px 10px; border-radius: 999px;
  font-size: 12px; font-weight: 700; background: var(--red); color: #fff; }
.filter-row { display: flex; gap: 8px; overflow-x: auto;
  padding: 2px 2px 8px; margin-bottom: 4px; }
.filter-pill { display: inline-block; padding: 8px 14px; border-radius: 999px;
  font-size: 14px; font-weight: 600; background: var(--surface);
  color: var(--text); border: 1px solid var(--border);
  text-decoration: none; white-space: nowrap; }
.filter-pill.selected { background: #1b1e23; color: #f3f3f1;
  border-color: #1b1e23; }
.filter-pill.selected-overdue { background: var(--red); color: #fff;
  border-color: var(--red); }
label { display: block; margin: 10px 0 4px; font-weight: 600; font-size: 14px; }
input, select, textarea { width: 100%; padding: 11px; font-size: 16px;
  border: 1px solid var(--border); border-radius: 12px;
  background: var(--surface); color: var(--text); }
button, .btn { display: block; width: 100%; background: var(--accent);
  color: #fff; border: 0; padding: 16px; font-size: 16px; font-weight: 700;
  border-radius: 16px; cursor: pointer; text-decoration: none;
  text-align: center; margin-top: 10px; }
.btn-secondary { background: var(--surface-2); color: var(--text); }
table { width: 100%; border-collapse: collapse; }
td, th { padding: 8px 4px; text-align: left; border-bottom: 1px solid var(--border); }
.flash { background: #fff3cd; border: 1px solid #d8b84a; padding: 10px;
  border-radius: 12px; margin-bottom: 12px; }
.draft { background: #eef4ff; border: 1px solid #7aa5e8; }
footer { padding: 20px 0 0; text-align: center; font-size: 14px; color: var(--dim); }
footer a { color: var(--dim); }
.bottomnav { position: fixed; left: 0; right: 0; bottom: 0; z-index: 10;
  display: flex; background: var(--surface);
  border-top: 1px solid var(--border); }
.bottomnav a { flex: 1; text-align: center; padding: 12px 4px 14px;
  font-size: 12px; font-weight: 600; color: var(--dim);
  text-decoration: none; }
.bottomnav a.active { color: var(--accent); }
.job-title { font-size: 16px; font-weight: 700; margin: 0 0 4px; }
.job-sub { font-size: 14px; color: var(--dim); margin: 0;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.job-chips { display: flex; gap: 6px; flex-wrap: wrap; margin: 10px 0 4px; }
.job-notes { font-size: 14px; color: var(--dim); margin: 8px 0 0; }
.job-bottom { display: flex; justify-content: space-between;
  align-items: baseline; margin-top: 10px; }
.job-date { font-size: 14px; color: var(--dim); }
.job-price { font-size: 18px; font-weight: 800; }
.job-card.overdue { border: 2px solid var(--red); }
.stat-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
  margin-bottom: 12px; }
.stat-card { background: var(--surface); border: 1px solid var(--border);
  border-radius: 16px; padding: 16px; }
.stat-label { font-size: 14px; color: var(--dim); margin: 0 0 4px; }
.stat-value { font-size: 24px; font-weight: 800; margin: 0; }
.stat-value.green { color: var(--green); }
.stat-value.red { color: var(--red); }
"""

TABS = [("Jobs", "/jobs"), ("Customers", "/customers"),
        ("Money", "/money"), ("Friday", "/friday")]

STATUS_PILL_CLASS = {
    "To quote": "pill-to-quote",
    "Quoted": "pill-quoted",
    "Booked": "pill-booked",
    "Done": "pill-done",
    "Paid": "pill-paid",
}


def esc(value):
    return html_lib.escape(str(value or ""))


def page(title, user, body, active=""):
    nav = ""
    if user:
        links = ""
        for label, url in TABS:
            active_class = "active" if label == active else ""
            links += f'<a href="{url}" class="{active_class}">{label}</a>'
        nav = f'<nav class="bottomnav">{links}</nav>'
    if user:
        footer_links = ('<a href="/account">Account</a> · '
                        '<a href="/logout">Log out</a> · '
                        '<a href="/privacy">Privacy</a> · '
                        '<a href="/terms">Terms</a>')
    else:
        footer_links = ('<a href="/privacy">Privacy</a> · '
                        '<a href="/terms">Terms</a>')
    footer = (f"<footer>{footer_links}<br>Price It, £5 a month after your "
              "free 4-week trial.</footer>")
    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">"
            "<link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>"
            "<link href=\"https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700;800&display=swap\" rel=\"stylesheet\">"
            f"<title>{esc(title)} — Price It</title><style>{CSS}</style></head><body>"
            f"<main>{body}{footer}</main>"
            f"{nav}</body></html>")


def flash(message):
    return f"<div class=\"flash\">{esc(message)}</div>" if message else ""


def job_card(job, csrf):
    overdue = is_overdue(job)
    flag = ""
    if overdue:
        flag = ' <span class="badge-overdue">Overdue</span>'
    notes_html = ""
    if job['notes']:
        notes_html = '<p class="job-notes">' + esc(job['notes']) + '</p>'
    status = job['status']
    pill_class = STATUS_PILL_CLASS.get(status, "pill-to-quote")
    card_class = "card job-card overdue" if overdue else "card job-card"
    due = job['due_date'] or 'not set'
    return (f"<div class=\"{card_class}\">"
            f"<h3 class=\"job-title\">{esc(job['description'] or 'Job')}</h3>"
            f"<p class=\"job-sub\">{esc(job['customer_name'])} · {esc(job['address'])}</p>"
            f"<div class=\"job-chips\"><span class=\"pill {pill_class}\">{esc(status)}</span>{flag}</div>"
            f"{notes_html}"
            f"<div class=\"job-bottom\"><span class=\"job-date\">Due: {esc(due)} · Phone: {esc(job['phone'])}</span>"
            f"<span class=\"job-price\">{gbp(job['price'])}</span></div>"
            f"<form method=\"post\" action=\"/jobs/{job['id']}/move\">"
            f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
            f"<button type=\"submit\">Move to {esc(job['_next'])}</button></form>"
            f"<form method=\"post\" action=\"/jobs/{job['id']}/delete\" "
            f"onsubmit=\"return confirm('Delete this job?')\">"
            f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
            f"<button type=\"submit\" class=\"btn-secondary\">Delete</button></form>"
            f"</div>")
