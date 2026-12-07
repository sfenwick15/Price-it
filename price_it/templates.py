"""Price It — HTML pages. Phone-first, plain trade language, £ formatting."""

import html as html_lib

from .pricing import gbp, is_overdue

CSS = """
* { box-sizing: border-box; }
body { font-family: system-ui, -apple-system, sans-serif; margin: 0;
  background: #f4f1ea; color: #1c2b21; font-size: 17px; line-height: 1.45; }
header { background: #1c4d2e; color: #fff; padding: 14px 16px; }
header h1 { margin: 0; font-size: 22px; }
header h1 span { color: #9ed6a8; }
header p { margin: 2px 0 0; font-size: 14px; opacity: .85; }
nav { display: flex; gap: 6px; padding: 10px 12px; background: #fff;
  border-bottom: 1px solid #d8d2c4; overflow-x: auto; }
nav a { padding: 9px 13px; border-radius: 20px; text-decoration: none;
  color: #1c4d2e; border: 1px solid #1c4d2e; white-space: nowrap; }
nav a.active { background: #1c4d2e; color: #fff; }
main { padding: 14px 14px 40px; max-width: 720px; margin: 0 auto; }
.card { background: #fff; border: 1px solid #d8d2c4; border-radius: 12px;
  padding: 14px; margin-bottom: 12px; }
.card h2, .card h3 { margin: 0 0 8px; }
.muted { color: #5a6b5e; font-size: 14px; }
.big { font-size: 26px; font-weight: 700; }
.red { color: #b3261e; font-weight: 700; }
.green { color: #1c4d2e; font-weight: 700; }
.pill { display: inline-block; padding: 3px 10px; border-radius: 20px;
  background: #e6f0e8; font-size: 14px; }
label { display: block; margin: 10px 0 4px; font-weight: 600; }
input, select, textarea { width: 100%; padding: 11px; font-size: 17px;
  border: 1px solid #b9b2a0; border-radius: 9px; background: #fff; }
button, .btn { background: #1c4d2e; color: #fff; border: 0; padding: 12px 18px;
  font-size: 17px; border-radius: 9px; cursor: pointer; text-decoration: none;
  display: inline-block; margin-top: 10px; }
.btn-secondary { background: #fff; color: #1c4d2e; border: 1px solid #1c4d2e; }
table { width: 100%; border-collapse: collapse; }
td, th { padding: 8px 4px; text-align: left; border-bottom: 1px solid #eee; }
.flash { background: #fff3cd; border: 1px solid #d8b84a; padding: 10px;
  border-radius: 9px; margin-bottom: 12px; }
.draft { background: #eef4ff; border: 1px solid #7aa5e8; }
footer { padding: 20px 14px 40px; text-align: center; font-size: 14px; }
footer a { color: #1c4d2e; }
"""

TABS = [("Jobs", "/jobs"), ("Customers", "/customers"),
        ("Money", "/money"), ("Friday", "/friday")]


def esc(value):
    return html_lib.escape(str(value or ""))


def page(title, user, body, active=""):
    nav = ""
    if user:
        links = "".join(
            f'<a href="{url}" class="{"active" if label == active else ""}">{label}</a>'
            for label, url in TABS)
        nav = (f"<nav>{links}"
               f'<a href="/quote">Quote builder</a>'
               f'<a href="/account">Account</a>'
               f'<a href="/logout">Log out</a></nav>')
    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<title>{esc(title)} — Price It</title><style>{CSS}</style></head><body>"
            "<header><h1>Price <span>It</span></h1>"
            "<p>Jobs, customers and money — without the paperwork pile.</p></header>"
            f"{nav}<main>{body}</main>"
            "<footer><a href=\"/privacy\">Privacy</a> · "
            "<a href=\"/terms\">Terms</a> · Price It, £5 a month after your "
            "free 4-week trial.</footer></body></html>")


def flash(message):
    return f"<div class=\"flash\">{esc(message)}</div>" if message else ""


def job_card(job, csrf):
    overdue = is_overdue(job)
    flag = ' <span class="red">Overdue</span>' if overdue else ""
    notes_html = ""
    if job['notes']:
        notes_html = '<p class="muted">' + esc(job['notes']) + '</p>'
    return (f"<div class=\"card\"><h3>{esc(job['description'] or 'Job')}</h3>"
            f"<p><strong>{esc(job['customer_name'])}</strong> · "
            f"{esc(job['address'])}</p>"
            f"<p>{gbp(job['price'])} · <span class=\"pill\">{esc(job['status'])}</span>{flag}</p>"
            f"<p class=\"muted\">Due: {esc(job['due_date'] or 'not set')} · "
            f"Phone: {esc(job['phone'])}</p>"
            f"{notes_html}"
            f"<form method=\"post\" action=\"/jobs/{job['id']}/move\">"
            f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
            f"<button type=\"submit\">Move to {esc(job['_next'])}</button></form>"
            f"<form method=\"post\" action=\"/jobs/{job['id']}/delete\" "
            f"onsubmit=\"return confirm('Delete this job?')\">"
            f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
            f"<button type=\"submit\" class=\"btn-secondary\">Delete</button></form>"
            f"</div>")
