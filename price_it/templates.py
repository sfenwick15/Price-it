"""Price It — HTML pages. Phone-first, plain trade language, £ formatting.

Visual design v2 ("polished"): same direction as the prototype — warm-grey
page, white rounded cards, burnt-orange primary buttons, Archivo headings,
fixed bottom tab bar, no top header — refined with softer shadows, a
proper type scale, status colour edges on job cards, icon tab bar and
iPhone safe-area support, and the Price It logo (embedded at the bottom of
this file). Styling only — no maths, flow, routes, form
fields, statuses or wording changes.

Keep this file Python 3.11-compatible: NEVER put a backslash inside an
f-string expression {…}.
"""

import html as html_lib

from .pricing import gbp, is_overdue

CSS = """
:root {
  --bg: #f3f3f1;
  --surface: #ffffff;
  --surface-2: #f1f0ed;
  --surface-3: #e7e6e2;
  --text: #16181d;
  --dim: #5c6470;
  --faint: #8a919c;
  --border: #e3e2de;
  --border-strong: #d2d1cc;
  --accent: #e8590c;
  --accent-hover: #d9500a;
  --accent-ink: #c2410c;
  --accent-soft: #fff4ec;
  --accent-line: #f7d4bd;
  --green: #15803d;
  --green-soft: #e8f6ec;
  --amber: #b45309;
  --amber-soft: #fdf3dc;
  --blue: #1d5fa8;
  --blue-soft: #e7f0fa;
  --red: #dc2626;
  --red-soft: #fdecec;
  --ink-btn: #16181d;
  --shadow-sm: 0 1px 2px rgba(22, 24, 29, 0.05);
  --shadow: 0 1px 2px rgba(22, 24, 29, 0.04), 0 4px 14px -6px rgba(22, 24, 29, 0.10);
  --shadow-accent: 0 1px 2px rgba(232, 89, 12, 0.30), 0 6px 16px -8px rgba(232, 89, 12, 0.70);
  --ring: 0 0 0 4px rgba(232, 89, 12, 0.18);
  --nav-bg: rgba(255, 255, 255, 0.88);
  --radius: 18px;
  --radius-sm: 12px;
  --head: 'Archivo', system-ui, -apple-system, 'Segoe UI', sans-serif;
  --body: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
  color-scheme: light dark;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #111316;
    --surface: #1b1e23;
    --surface-2: #23272d;
    --surface-3: #2c3138;
    --text: #f2f2ef;
    --dim: #a3abb8;
    --faint: #7d8592;
    --border: #2c3036;
    --border-strong: #3a3f47;
    --accent: #f26a1b;
    --accent-hover: #ff7a2e;
    --accent-ink: #fb923c;
    --accent-soft: #2a1d14;
    --accent-line: #5a3418;
    --green: #4ade80;
    --green-soft: #13291b;
    --amber: #fbbf24;
    --amber-soft: #2e2410;
    --blue: #7cb7f5;
    --blue-soft: #14243a;
    --red: #f87171;
    --red-soft: #351717;
    --ink-btn: #f2f2ef;
    --shadow-sm: none;
    --shadow: 0 1px 0 rgba(255, 255, 255, 0.03) inset;
    --shadow-accent: 0 6px 16px -8px rgba(242, 106, 27, 0.6);
    --ring: 0 0 0 4px rgba(242, 106, 27, 0.28);
    --nav-bg: rgba(27, 30, 35, 0.88);
  }
}

/* ---------- base ---------- */
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
body { font-family: var(--body); margin: 0; background: var(--bg);
  color: var(--text); font-size: 16px; line-height: 1.5;
  -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;
  -webkit-tap-highlight-color: transparent; }
h1, h2, h3, .big, .job-title, .job-price, .stat-value, button, .btn,
td strong {
  font-family: var(--head); }
h2 { font-size: 24px; font-weight: 800; letter-spacing: -0.02em;
  line-height: 1.2; margin: 0 0 10px; }
h3 { font-size: 18px; font-weight: 700; letter-spacing: -0.01em;
  line-height: 1.3; margin: 0 0 8px; }
p { margin: 0 0 12px; }
a { color: var(--accent-ink); text-decoration-thickness: 1px;
  text-underline-offset: 3px; }
strong { font-weight: 700; }
main { padding: 20px 16px calc(116px + env(safe-area-inset-bottom));
  max-width: 672px; margin: 0 auto; }
main > h2 { font-size: 30px; letter-spacing: -0.03em; margin: 6px 4px 16px; }

/* ---------- cards ---------- */
.card { background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 20px; margin-bottom: 14px;
  box-shadow: var(--shadow); }
.card h2, .card h3 { margin: 0 0 10px; }
.card > :last-child, .card form > :last-child { margin-bottom: 0; }
.card p:last-child { margin-bottom: 0; }
.card form + p { margin-top: 16px; }
.muted { color: var(--dim); font-size: 14px; line-height: 1.5; }
.big { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; }
.red { color: var(--red); font-weight: 700; }
.green { color: var(--green); font-weight: 700; }

/* Lists inside cards read as clean rows, not bullet points */
.card ul { list-style: none; padding: 0; margin: 4px 0 0; }
.card li { padding: 12px 0; border-top: 1px solid var(--border);
  font-size: 15px; line-height: 1.5; }
.card li:first-child { border-top: 0; padding-top: 4px; }
.card li:last-child { padding-bottom: 0; }
.card li br { display: none; }
.card li .muted { display: block; margin-top: 8px; padding: 10px 12px;
  background: var(--surface-2); border-radius: 10px; font-size: 14px; }

/* ---------- pills & badges ---------- */
.pill, .badge-overdue { display: inline-flex; align-items: center; gap: 6px;
  padding: 4px 10px 4px 9px; border-radius: 999px; font-size: 12.5px;
  font-weight: 700; line-height: 1.4; letter-spacing: 0.01em; }
.pill::before, .badge-overdue::before { content: ""; width: 6px; height: 6px;
  border-radius: 50%; background: currentColor; flex: none; }
.pill-to-quote { background: var(--surface-3); color: var(--dim); }
.pill-quoted { background: var(--amber-soft); color: var(--amber); }
.pill-booked { background: var(--blue-soft); color: var(--blue); }
.pill-done { background: var(--accent-soft); color: var(--accent-ink); }
.pill-paid { background: var(--green-soft); color: var(--green); }
.badge-overdue { background: var(--red); color: #fff; }

/* ---------- status filter ---------- */
.filter-row { display: flex; gap: 8px; overflow-x: auto;
  margin: 4px -20px 6px; padding: 2px 20px 10px;
  scrollbar-width: none; -webkit-overflow-scrolling: touch;
  -webkit-mask-image: linear-gradient(90deg, transparent 0, #000 16px, #000 calc(100% - 28px), transparent);
  mask-image: linear-gradient(90deg, transparent 0, #000 16px, #000 calc(100% - 28px), transparent); }
.filter-row::-webkit-scrollbar { display: none; }
.filter-pill { display: inline-flex; align-items: center; min-height: 38px;
  padding: 0 15px; border-radius: 999px; font-size: 14px; font-weight: 600;
  background: var(--surface); color: var(--text);
  border: 1px solid var(--border-strong); text-decoration: none;
  white-space: nowrap; transition: background 0.15s, border-color 0.15s; }
.filter-pill:hover { border-color: var(--dim); }
.filter-pill.selected { background: var(--ink-btn); color: var(--bg);
  border-color: var(--ink-btn); }
.filter-pill.selected-overdue { background: var(--red); color: #fff;
  border-color: var(--red); }

/* ---------- forms ---------- */
label { display: block; margin: 16px 0 6px; font-weight: 600;
  font-size: 14px; color: var(--text); }
input, select, textarea { width: 100%; min-height: 50px; padding: 12px 14px;
  font: inherit; font-size: 16px; color: var(--text);
  background: var(--surface); border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm); -webkit-appearance: none; appearance: none;
  transition: border-color 0.15s, box-shadow 0.15s; }
textarea { min-height: 96px; resize: vertical; line-height: 1.45; }
input::placeholder, textarea::placeholder { color: var(--faint); }
input:hover, select:hover, textarea:hover { border-color: var(--faint); }
input:focus, select:focus, textarea:focus { outline: none;
  border-color: var(--accent); box-shadow: var(--ring); }
select { padding-right: 40px; background-repeat: no-repeat;
  background-position: right 16px center; background-size: 12px 8px;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'%3E%3Cpath d='M1 1.5l5 5 5-5' fill='none' stroke='%238a919c' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E"); }
input[type="date"] { display: block; }
input[type="file"] { padding: 8px; min-height: 54px; font-size: 14px;
  color: var(--dim); background: var(--surface-2);
  border-style: dashed; }
input[type="file"]::file-selector-button { font: inherit; font-weight: 700;
  font-family: var(--head); margin-right: 12px; padding: 9px 14px;
  border: 1px solid var(--border-strong); border-radius: 10px;
  background: var(--surface); color: var(--text); cursor: pointer; }

/* ---------- buttons ---------- */
button, .btn { display: flex; align-items: center; justify-content: center;
  width: 100%; min-height: 52px; margin-top: 12px; padding: 14px 18px;
  font-size: 16px; font-weight: 700; letter-spacing: 0.005em; line-height: 1.2;
  text-align: center; text-decoration: none; cursor: pointer;
  color: #fff; background: var(--accent); border: 1px solid transparent;
  border-radius: 14px; box-shadow: var(--shadow-accent);
  transition: background 0.15s, transform 0.08s, box-shadow 0.15s; }
button:hover, .btn:hover { background: var(--accent-hover); }
button:active, .btn:active { transform: translateY(1px) scale(0.99); }
button:focus-visible, .btn:focus-visible, a:focus-visible {
  outline: none; box-shadow: var(--ring); }
.btn-secondary { color: var(--text); background: var(--surface);
  border-color: var(--border-strong); box-shadow: var(--shadow-sm); }
.btn-secondary:hover { background: var(--surface-2); }

/* Destructive actions look destructive (same forms, same actions) */
form[action$="/delete"] button { color: var(--red); background: transparent;
  border-color: var(--border-strong); box-shadow: none; }
form[action$="/delete"] button:hover { background: var(--red-soft);
  border-color: var(--red); }

/* Jobs card: "+ Add a job" and "Quote builder" side by side */
.card > a.btn { display: inline-flex; width: calc(50% - 5px); }
.card > a.btn + a.btn { margin-left: 10px; }

/* ---------- tables (quote breakdown) ---------- */
table { width: 100%; border-collapse: collapse; margin: 4px 0 16px;
  font-variant-numeric: tabular-nums; }
td, th { padding: 11px 2px; text-align: left; font-size: 15px;
  border-bottom: 1px solid var(--border); vertical-align: baseline; }
td:last-child { text-align: right; white-space: nowrap; font-weight: 600; }
tr:last-child td { border-bottom: 0; }
tr:has(strong) td { font-size: 17px; padding-top: 13px; padding-bottom: 13px;
  border-bottom-color: var(--border-strong); }
tr:has(strong) td:last-child strong { font-weight: 800; }
td strong { font-weight: 800; letter-spacing: -0.01em; }

/* ---------- messages & AI card ---------- */
.flash { display: flex; align-items: flex-start; gap: 10px;
  background: var(--surface); border: 1px solid var(--border);
  border-left: 4px solid var(--accent); padding: 13px 16px;
  border-radius: 14px; margin-bottom: 14px; font-size: 15px;
  font-weight: 600; box-shadow: var(--shadow);
  animation: flash-in 0.3s ease-out; }
@keyframes flash-in { from { opacity: 0; transform: translateY(-6px); }
  to { opacity: 1; transform: none; } }
.draft { background: linear-gradient(180deg, var(--accent-soft), var(--surface) 140px);
  border-color: var(--accent-line); }
.draft h2, .draft h3 { display: flex; align-items: center; gap: 10px; }
.draft h2::before, .draft h3::before { content: ""; width: 28px; height: 28px;
  flex: none; border-radius: 9px; background-color: var(--accent);
  background-repeat: no-repeat; background-position: center; background-size: 16px;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23fff'%3E%3Cpath d='M12 2l1.9 5.6L19.5 9.5l-5.6 1.9L12 17l-1.9-5.6L4.5 9.5l5.6-1.9z'/%3E%3Cpath d='M19 14l.9 2.6 2.6.9-2.6.9L19 21l-.9-2.6-2.6-.9 2.6-.9z' opacity='.8'/%3E%3C/svg%3E"); }
.draft form[action="/ai/draft"] { display: flex; flex-wrap: wrap; gap: 10px;
  margin-top: 14px; }
.draft form[action="/ai/draft"] textarea { flex: 1 1 100%; }
.draft form[action="/ai/draft"] button { flex: 1 1 0; margin-top: 0; }
.draft form[action="/ai/photo"] { margin-top: 18px; padding-top: 4px;
  border-top: 1px solid var(--accent-line); }
.draft > .muted:last-child { margin-top: 14px; font-size: 13px; }

/* ---------- footer ---------- */
footer { padding: 28px 0 0; text-align: center; font-size: 13px;
  line-height: 1.8; color: var(--faint); }
footer a { color: var(--dim); text-decoration: none; font-weight: 600; }
footer a:hover { color: var(--text); }

/* ---------- logo ---------- */
.brand { display: flex; justify-content: center; margin: 28px 0 26px; }
.brand img { display: block; height: 52px; width: auto; }
.brand-app { justify-content: flex-start; margin: 2px 4px 16px; }
.brand-app img { height: 30px; }
a.brand { text-decoration: none; }

/* ---------- bottom tab bar ---------- */
.bottomnav { position: fixed; left: 0; right: 0; bottom: 0; z-index: 10;
  background: var(--nav-bg); border-top: 1px solid var(--border);
  -webkit-backdrop-filter: saturate(180%) blur(18px);
  backdrop-filter: saturate(180%) blur(18px);
  padding-bottom: env(safe-area-inset-bottom); }
.bottomnav-inner { display: flex; max-width: 672px; margin: 0 auto;
  padding: 6px 8px 4px; }
.bottomnav a { flex: 1; display: flex; flex-direction: column;
  align-items: center; gap: 3px; padding: 4px 4px 8px;
  font-size: 11.5px; font-weight: 600; letter-spacing: 0.01em;
  color: var(--faint); text-decoration: none; transition: color 0.15s; }
.bottomnav a:hover { color: var(--text); }
.bottomnav .tab-icon { display: grid; place-items: center; width: 56px;
  height: 30px; border-radius: 999px; transition: background 0.15s; }
.bottomnav svg { width: 22px; height: 22px; fill: none; stroke: currentColor;
  stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }
.bottomnav a.active { color: var(--accent-ink); font-weight: 700; }
.bottomnav a.active .tab-icon { background: var(--accent-soft); }
.bottomnav a.active svg { stroke-width: 2.2; }

/* ---------- job cards ---------- */
.job-card { position: relative; overflow: hidden; padding-left: 22px; }
.job-card::before { content: ""; position: absolute; left: 0; top: 0;
  bottom: 0; width: 5px; background: var(--surface-3); }
.job-card.status-quoted::before { background: #f59e0b; }
.job-card.status-booked::before { background: #3b82f6; }
.job-card.status-done::before { background: var(--accent); }
.job-card.status-paid::before { background: #22c55e; }
.job-card.overdue { border-color: var(--red);
  box-shadow: 0 0 0 1px var(--red), var(--shadow); }
.job-card.overdue::before { background: var(--red); }
.job-head { display: flex; align-items: flex-start;
  justify-content: space-between; gap: 12px; }
.job-title { font-size: 18px; font-weight: 700; letter-spacing: -0.01em;
  margin: 0 0 2px; min-width: 0; }
.job-price { font-size: 20px; font-weight: 800; letter-spacing: -0.02em;
  white-space: nowrap; font-variant-numeric: tabular-nums; line-height: 1.3; }
.job-sub { font-size: 14px; color: var(--dim); margin: 0;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.job-chips { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0 0; }
.job-notes { font-size: 14px; color: var(--dim); margin: 12px 0 0;
  padding: 10px 12px; background: var(--surface-2); border-radius: 10px; }
.job-bottom { margin-top: 12px; }
.job-date { font-size: 13.5px; color: var(--dim);
  font-variant-numeric: tabular-nums; }
.job-actions { display: flex; gap: 10px; margin-top: 16px; }
.job-actions form:first-child { flex: 1; }
.job-actions button { margin-top: 0; }
.job-actions form[action$="/delete"] button { width: auto; padding: 14px 18px; }

/* ---------- Money stats ---------- */
.stat-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
  margin-bottom: 14px; }
.stat-card { background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 16px 18px; box-shadow: var(--shadow); }
.stat-card:last-child:nth-child(odd) { grid-column: 1 / -1; }
.stat-label { font-size: 12px; font-weight: 700; letter-spacing: 0.06em;
  text-transform: uppercase; color: var(--dim); margin: 0 0 6px; }
.stat-value { font-size: 26px; font-weight: 800; letter-spacing: -0.02em;
  margin: 0; line-height: 1.15; font-variant-numeric: tabular-nums; }
.stat-value.green { color: var(--green); }
.stat-value.red { color: var(--red); }

/* ---------- larger screens ---------- */
@media (min-width: 700px) {
  main { padding-top: 36px; }
  .card { padding: 24px; }
  .filter-row { margin-left: -24px; margin-right: -24px;
    padding-left: 24px; padding-right: 24px; }
  .job-card { padding-left: 26px; }
  .stat-value { font-size: 28px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
"""

# (label shown on the tab, address, the active="…" name app.py uses).
# The Paperwork tab lives at /paperwork; /friday redirects there for old bookmarks.
TABS = [("Jobs", "/jobs", "Jobs"), ("Customers", "/customers", "Customers"),
        ("Money", "/money", "Money"), ("Paperwork", "/paperwork", "Paperwork")]

# Simple line icons for the bottom tab bar (decorative; labels unchanged).
NAV_ICONS = {
    "Jobs": ('<svg viewBox="0 0 24 24" aria-hidden="true">'
             '<rect x="5" y="4" width="14" height="17" rx="2.5"/>'
             '<path d="M9 2.8h6v3H9zM8.5 11h7M8.5 15h4.5"/></svg>'),
    "Customers": ('<svg viewBox="0 0 24 24" aria-hidden="true">'
                  '<circle cx="9" cy="8" r="3.5"/>'
                  '<path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5"/>'
                  '<path d="M16 4.7a3.5 3.5 0 0 1 0 6.6M18.4 14.9c1.6.9 2.6 2.6 3 5.1"/></svg>'),
    "Money": ('<svg viewBox="0 0 24 24" aria-hidden="true">'
              '<circle cx="12" cy="12" r="9"/>'
              '<path d="M14.6 8.6A2.6 2.6 0 0 0 10 10.2v5.6M8.6 12.6h4.6M8.6 15.8h6.8"/></svg>'),
    "Paperwork": ('<svg viewBox="0 0 24 24" aria-hidden="true">'
               '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/>'
               '<path d="M3.5 10h17M8 3v4M16 3v4M9 15.2l2 2 4-4"/></svg>'),
}

STATUS_PILL_CLASS = {
    "To quote": "pill-to-quote",
    "Quoted": "pill-quoted",
    "Booked": "pill-booked",
    "Done": "pill-done",
    "Paid": "pill-paid",
}

STATUS_CARD_CLASS = {
    "To quote": "status-to-quote",
    "Quoted": "status-quoted",
    "Booked": "status-booked",
    "Done": "status-done",
    "Paid": "status-paid",
}


def esc(value):
    return html_lib.escape(str(value or ""))


def page(title, user, body, active=""):
    nav = ""
    logo = (f'<picture><source srcset="{LOGO_DARK}" media="(prefers-color-scheme: dark)">'
            f'<img src="{LOGO_LIGHT}" alt="Price It" width="514" height="120"></picture>')
    if user:
        brand = f'<a href="/jobs" class="brand brand-app">{logo}</a>'
    else:
        brand = f'<div class="brand">{logo}</div>'
    if user:
        links = ""
        for label, url, key in TABS:
            active_class = "active" if key == active else ""
            current = ' aria-current="page"' if key == active else ""
            icon = NAV_ICONS.get(key, "")
            links += (f'<a href="{url}" class="{active_class}"{current}>'
                      f'<span class="tab-icon">{icon}</span>{label}</a>')
        nav = (f'<nav class="bottomnav" aria-label="Main">'
               f'<div class="bottomnav-inner">{links}</div></nav>')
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
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">"
            "<meta name=\"theme-color\" content=\"#f3f3f1\" media=\"(prefers-color-scheme: light)\">"
            "<meta name=\"theme-color\" content=\"#111316\" media=\"(prefers-color-scheme: dark)\">"
            f"<link rel=\"icon\" type=\"image/png\" href=\"{FAVICON}\">"
            f"<link rel=\"apple-touch-icon\" href=\"{APPLE_ICON}\">"
            "<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">"
            "<link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>"
            "<link href=\"https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700;800&display=swap\" rel=\"stylesheet\">"
            f"<title>{esc(title)} — Price It</title><style>{CSS}</style></head><body>"
            f"<main>{brand}{body}{footer}</main>"
            f"{nav}</body></html>")


def flash(message):
    return f"<div class=\"flash\" role=\"status\">{esc(message)}</div>" if message else ""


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
    card_class = "card job-card " + STATUS_CARD_CLASS.get(status, "status-to-quote")
    if overdue:
        card_class += " overdue"
    due = job['due_date'] or 'not set'
    paid_amount = float(job.get('paid_amount') or 0)
    price = float(job['price'] or 0)
    paid_html = ""
    if paid_amount > 0:
        left = max(price - paid_amount, 0)
        paid_html = ('<p class="job-notes">Paid ' + gbp(paid_amount) + ' of ' +
                     gbp(price) + ' — ' + gbp(left) + ' left</p>')
    pay_link = ""
    if paid_amount < price:
        pay_link = (f'<p><a href="/jobs/{job["id"]}/pay">Record a payment</a></p>')
    return (f"<div class=\"{card_class}\">"
            f"<div class=\"job-head\">"
            f"<h3 class=\"job-title\">{esc(job['description'] or 'Job')}</h3>"
            f"<span class=\"job-price\">{gbp(job['price'])}</span></div>"
            f"<p class=\"job-sub\">{esc(job['customer_name'])} · {esc(job['address'])}</p>"
            f"<div class=\"job-chips\"><span class=\"pill {pill_class}\">{esc(status)}</span>{flag}</div>"
            f"{notes_html}"
            f"{paid_html}"
            f"<div class=\"job-bottom\"><span class=\"job-date\">Due: {esc(due)} · Phone: {esc(job['phone'])}</span></div>"
            f"{pay_link}"
            f"<div class=\"job-actions\">"
            f"<form method=\"post\" action=\"/jobs/{job['id']}/move\">"
            f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
            f"<button type=\"submit\">Move to {esc(job['_next'])}</button></form>"
            f"<form method=\"post\" action=\"/jobs/{job['id']}/delete\" "
            f"onsubmit=\"return confirm('Delete this job?')\">"
            f"<input type=\"hidden\" name=\"csrf\" value=\"{csrf}\">"
            f"<button type=\"submit\" class=\"btn-secondary\">Delete</button></form>"
            f"</div></div>")


# ---------------------------------------------------------------- brand
# Your Price It logo, built into this file so no extra files or routes are
# needed. LOGO_LIGHT is for light mode; LOGO_DARK has light lettering for
# dark mode. FAVICON is the browser-tab icon; APPLE_ICON is the iPhone
# home-screen icon. Each is a plain string (no f-strings, no backslashes).
LOGO_LIGHT = (
    "data:image/webp;base64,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"
)
LOGO_DARK = (
    "data:image/webp;base64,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"
)
FAVICON = (
    "data:image/png;base64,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"
)
APPLE_ICON = (
    "data:image/png;base64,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"
    "AAAElFTkSuQmCC"
)
