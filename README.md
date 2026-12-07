# Price It — job tracker + CRM for UK sole traders

**Price It** is the real product version of the Price It Right job
tracker. The ebook stays *Price It Right*; the tracker is *Price It*.

- **£5 a month** founding price. **Free for 4 weeks** (trial), then
  £5 a month locked in for founding users.
- **Only 4 tabs, no feature creep:** Jobs, Customers, Money, Paperwork,
  plus the quote builder inside Jobs. AI lives inside those tabs —
  there is no fifth tab for AI.
- **AI built into the app**, not a separate Muse per builder. One app,
  one login. Voice notes and pad photos draft jobs, Money answers
  "what's owed?", Paperwork drafts the paperwork. **Nothing is sent to a
  customer without the builder approving it first.**

## What it does

| Tab | What is in it |
| --- | --- |
| **Jobs** | To quote / Quoted / Booked / Done / Paid. One tap moves a job on. Add a job in under 30 seconds: customer, address, phone, description, price, date. Talk-it-in AI draft + pad-photo draft (review before saving). **Part payments:** tap "Record a payment" on a job to log a deposit or any payment (amount + date + note). The card shows "Paid £1,002.73 of £3,342.45 — £2,339.72 left", and paying the balance marks the job Paid automatically. |
| **Customers** | Name, address, phone, notes, last contact, and every job for that customer. |
| **Money** | Total quoted, paid, owed, overdue (flagged in red), paid this month. "What's owed?" answered from the builder's own jobs. Paid and owed count part payments: a £1,002.73 deposit on a £3,342.45 job shows £1,002.73 paid and £2,339.72 owed. |
| **Paperwork** | Invoices to send, overdue chases (with a draft message to check and send yourself), money owed and paid this week. |
| **Quote builder** | Materials + markup, consumables, travel, hours at the builder's floor rate, contingency, profit, VAT, deposit. Default floor rate **£52.63/hour** (£368.42/day, from £52,000 + £18,000 = £70,000 / 190 days). The floor rate already includes overheads — it is never added again. |

The book's worked example is pre-filled in the quote builder so it
can be checked: materials £850 at 15% markup, consumables £35,
travel £45, 20 hours, contingency 10%, profit 20%, VAT 20% =
**£2,785.37 ex VAT / £3,342.45 inc VAT, 30% deposit £1,002.73.**
(Totals are calculated from the unrounded £52.6316/hour rate, as in
the book, so adding the rounded lines can be 1p–3p out — rounding,
not an error.)

## Deliberately NOT in v1

Invoicing, bank connections, diary/calendar, materials ordering,
team accounts, tax returns, photo storage. If someone asks for one
of these, write it down for later — do not add it to v1.

## Stack — why this one

**Python 3.11+ standard library only. No external dependencies.**
SQLite for storage (one file, `price-it.db`), PBKDF2 passwords,
signed session cookies. I chose this because:

- it runs anywhere Python is installed, with nothing to install and
  nothing to go stale — no framework upgrades, no native modules;
- it is small enough for one person to read and maintain;
- it is honest about what it is: a working v1, not a framework demo.
  If the product grows, the data model (users / customers / jobs)
  ports cleanly to Postgres and a framework later.

## Run it locally

```sh
cd price-it
cp .env.example .env        # then edit .env (see below)
sh run.sh                   # seeds the demo account, starts the server
# open http://127.0.0.1:5000
```

Or, step by step:

```sh
python3 seed_demo.py        # demo account, see below
python3 app.py
```

**Demo account (test only — change the password before real use):**

- Email: `steven@priceit.example`
- Password: `Demo1234!`
- It has one job, clearly labelled "Example job (book worked
  example)": £2,785.37 ex VAT / £3,342.45 inc VAT. Delete it when
  you have had a look.

## Test it

```sh
python3 tests/test_end_to_end.py
```

This starts the real server on a throwaway port and database and
checks, over HTTP: two users signing up, **neither can see the
other's jobs, customers or money**; adding a job and moving it
Quoted → Booked; the quote builder with the worked example
(£2,785.37 / £3,342.45 / £1,002.73); part payments — a £1,002.73
deposit then the £2,339.72 balance, job marked Paid, Money and
Paperwork showing the balance at each step; Money totals; Paperwork; the AI
draft flow with no key set (labelled rule-based fallback, draft
**not** auto-saved); Stripe checkout disabled without keys; data
export; and logged-out users being sent to log in.

Manual checks worth doing too:

1. Sign up with a second email, add a job, check the first account
   cannot see it.
2. In the quote builder, change the floor rate to your own rate and
   check the total moves with it.
3. Move a job to Done with a past due date — it should show as
   Overdue in Money and appear in Paperwork's chases.
4. In Jobs, use "Talk it in" (voice, in Chrome) or type a note —
   check the draft before saving it.

## What Steven still needs to provide

Nothing in this codebase is a real key, a real card, or real money.
Before taking a single real payment or turning on real AI, Steven
needs to provide:

### 1. Stripe (to take the £5/month)

1. Create a Stripe account, stay in **test mode** first.
2. In the Stripe dashboard (test mode), create a **£5.00/month
   recurring price** and copy its ID (`price_...`).
3. In `.env`, set:
   - `STRIPE_SECRET_KEY` — test secret key (`sk_test_...`)
   - `STRIPE_PUBLISHABLE_KEY` — test publishable key (`pk_test_...`)
   - `STRIPE_PRICE_ID` — the price ID from step 2
   - `STRIPE_WEBHOOK_SECRET` — from a webhook endpoint pointing
     at `/stripe/webhook` (only needed for live subscription updates)
4. Test with Stripe's test cards (e.g. `4242 4242 4242 4242`).
   **Do not switch to live keys (`sk_live_...`) until the test
   checkout has been tried end-to-end.** The webhook in this v1
   only trusts signed Stripe events; there is a test-only helper
   (`PRICE_IT_TEST_MODE=1`) for simulating one — never enable
   that in production.

### 2. AI key (to turn on real AI drafts)

- Set `AI_API_KEY` in `.env` to an OpenAI-compatible API key
  (default `AI_BASE_URL` is `https://api.openai.com/v1`,
  default model `gpt-4o-mini` — both changeable in `.env`).
- **Without a key, the app still works.** Voice-note drafts use a
  labelled rule-based parser, and pad photos cannot be read —
  the photo is discarded, never stored, and the builder is asked
  to type the notes instead. Nothing is ever presented as AI
  when it is not.
- AI costs are per use, paid to the provider out of the £5/month.
  Watch usage in the provider's dashboard before launch.

### 3. Hosting + domain (to let Alan, Andy, Matty and Dave use it)

- This code runs on any small server or platform that runs Python
  (a £5/month VPS, Render, Fly.io, Railway, or similar). It needs:
  Python 3.11+, the `price-it.db` file kept somewhere persistent
  (not wiped on redeploy), and HTTPS in front of it (the platform
  usually provides this).
- Set a real, long `SECRET_KEY` in `.env` on the server — the
  default in `.env.example` is a placeholder and must be changed.
- Buy / point a domain (e.g. `priceit.example`) at the host.
  No domain has been bought and nothing has been published.

## Privacy, export and delete

- Every row carries a `user_id`; every query filters on it.
- Privacy and Terms pages are in the app (`/privacy`, `/terms`),
  written in plain English.
- Account page: download all your data as JSON, or delete your
  whole account and everything in it (permanent).
- Payments are handled by Stripe — Price It never sees card details.
- Pad photos are read once (if AI is on) and never stored.

## Files

```
price-it/
  app.py                  HTTP server + all pages (stdlib only)
  price_it/
    pricing.py            quote maths + Money totals + £ formatting
    db.py                 SQLite schema, statuses, trial window
    auth.py               PBKDF2 passwords + signed session cookies
    ai_service.py         embedded AI layer + honest fallback
    stripe_service.py     Stripe Checkout (test mode) via HTTPS
    templates.py          HTML pages, phone-first CSS
  seed_demo.py            demo account + example job
  tests/test_end_to_end.py  full HTTP test, two users, isolation
  .env.example            every secret the app needs, as placeholders
  run.sh                  seed + start
  README.md               this file
```

## Known limits of this v1 (honest list)

- Password reset by email is not built yet — a user who forgets
  their password needs help from Steven (or a reset feature in v1.1).
- No "change password" page yet.
- The Stripe webhook updates a subscription only on a verified
  signed event; subscription cancellation / failed payments are not
  yet handled in the app — check them in the Stripe dashboard.
- The in-app voice button uses the browser's speech recognition
  (Chrome); other browsers fall back to typing the note.
- One server, one SQLite file: fine for a beta of a handful of
  builders, not for thousands. Move to Postgres before scaling.
