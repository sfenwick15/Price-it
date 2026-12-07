# Price It — how to get it hosted (so you can tap a link and use it)

**What this is:** the steps to put Price It on the internet so you (and later Alan, Andy, Matty and Dave) can open it in a browser on a phone or laptop, log in, and use it. Nothing here costs money until Step 2, and you do not need to touch any code.

**The short version:** the code goes into GitHub first (a safe place to keep code), then Render takes that code and runs it live for you (Render is the hosting — the thing that stays on 24/7). GitHub on its own does **not** run the app.

**What you need to decide first:**
- **Repo name:** `price-it` (suggested — just the name of the folder in GitHub).
- **Render or Railway?** This guide uses **Render**, because it is the simplest for this app. Railway works too (same Dockerfile, same settings — see the note at the bottom), but follow the Render steps unless you have a reason to switch.

---

## Step 1 — Put the code in GitHub (about 10 minutes)

GitHub is a free place to keep code safely, with a history of every change. You need an account in your name.

1. On your phone or laptop, go to **github.com** and tap **Sign up**. Use your normal email and pick a password. GitHub will ask you to prove you are not a robot — follow its steps.
2. Once you are in, tap the **+** (top right) then **New repository**.
3. For **Repository name**, type `price-it`.
4. Leave it set to **Public** or **Private** — either works. (Private means only you can see the code. That is fine.)
5. Tap **Create repository**. GitHub shows you a page with some commands on it. Leave that page open.

Now get the code into that repository. There are two ways — the website way is easier on a phone, the computer way is better if you have a laptop handy.

### Option A — the website way (no computer needed)

1. On the new repository page, tap **uploading an existing file** (or **Add file > Upload files**).
2. Upload every file and folder from the `price-it` folder: `app.py`, `Dockerfile`, `render.yaml`, `DEPLOY.md`, `README.md`, `run.sh`, `seed_demo.py`, and the folders `price_it` and `tests`.
3. **Do NOT upload** `.env` (your secrets file) or `price-it.db` (your database). If you see them, leave them out. They hold secrets and your data, and must never go into GitHub.
4. Tap **Commit changes**. The files are now in GitHub.

### Option B — the computer way (if you have a laptop with the code on it)

Open a terminal in the `price-it` folder and run these exact commands, one at a time. Replace `YOUR-GITHUB-NAME` with your GitHub username:

```sh
git init
git add .
git commit -m "Price It v1"
git branch -M main
git remote add origin https://github.com/YOUR-GITHUB-NAME/price-it.git
git push -u origin main
```

GitHub will ask for your username and a password — use a **Personal Access Token** (GitHub > Settings > Developer settings > Personal access tokens), not your normal GitHub password, because GitHub no longer accepts passwords for this.

---

## Step 2 — Put it on Render (about 15 minutes)

Render is the hosting — the computer that runs Price It day and night and gives you a web link for it.

1. Go to **render.com** and tap **Get Started**. Sign up with the same email you used for GitHub (any email works — it does not have to match).
2. Render will ask for a payment method when you pick a paid plan. That is normal — see "What it costs" below before you pay anything.
3. Tap **New +** then **Web Service**.
4. Tap **Build and deploy from a Git repository**, then **Connect** your GitHub account and pick the **`price-it`** repository.
5. Render asks how to build it. Pick **Docker** as the runtime. Render should find the `Dockerfile` and `render.yaml` in the repo by itself — if it asks for a build command, leave it blank, because the Dockerfile does that job.
6. **Set the plan to Starter** (the smallest paid one). This matters — see the warning below.
7. **Set these settings** (Render calls them "Environment Variables"):
   - `HOST` = `0.0.0.0`
   - `PRICE_IT_DB` = `/var/data/price-it.db`
   - `SECRET_KEY` = a long random string you make up yourself (at least 30 characters of random letters and numbers — you can type random keys on your keyboard, or use a password generator. Keep it secret, and keep a copy somewhere safe. Never put it in GitHub.)
   - Leave `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_PRICE_ID`, `STRIPE_WEBHOOK_SECRET` and `AI_API_KEY` **blank for now**. Stripe and AI get turned on later, in test mode first.
   - Do **not** set `PORT` — Render sets that itself.
8. **Attach the persistent disk.** In the service settings, add a disk:
   - Name: `price-it-data`
   - Mount path: `/var/data`
   - Size: `1 GB`
   - This is where the database lives. Without it, every redeploy wipes all the jobs and customers.
9. Tap **Create Web Service** (or **Deploy**). Render builds it — this takes a few minutes the first time. Wait until it says **Live**.

> ⚠️ **Do NOT use Render's Free plan for real users.** Free web services fall asleep after 15 minutes with no visitors (the next person waits about a minute for it to wake up), and — more importantly — free services **cannot have a persistent disk**. That means the database would be wiped when the service restarts or redeploys, and all the jobs and customers would be gone. The free plan is fine for a quick look, but never put real builder data on it.

---

## Step 3 — Open it, log in, add it to your home screen

1. Render gives you a web address, something like `https://price-it-xxxx.onrender.com`. Tap it. You should see the Price It log-in page.
2. Tap **Sign up** and create your own account with your email and a password (8+ characters). This is your real account — do not use the demo login from the README, that is only for testing on a computer.
3. Check the 4 tabs work: **Jobs** (add a job, move it along), **Customers**, **Money**, **Paperwork**. Try the quote builder — the worked example should come to **£2,785.37 ex VAT / £3,342.45 inc VAT**.
4. **On your iPhone, add it to your home screen** so it feels like an app:
   - Open the Render link in **Safari** (not inside another app).
   - Tap the **Share** button (the square with an arrow pointing up).
   - Scroll down and tap **Add to Home Screen**, then **Add**.
   - Price It now sits on your home screen with its own icon. Tap it and it opens straight into Jobs, full screen.
5. **On your laptop**, just bookmark the same link. Same login, same jobs — phone and laptop show the same data.

---

## What it costs

Check Render's own pricing page (**render.com/pricing**) before you pay anything — prices change, and the numbers below are approximate, from pricing summaries checked in December 2026, not a quote from Render.

- **What you need:** the **Starter** web service, about **$7 a month** (roughly £5–£6), plus a **1 GB persistent disk** at about **$0.25 a month**. So roughly **$7.25 a month in total** (roughly £6).
- **What you do NOT need to pay for yet:** a domain name (Render gives you a free `onrender.com` address — a proper domain like `priceit.co.uk` can come later), Stripe (free until you take a real payment), or the AI key (pay-per-use later, and the app works without it).
- **Free tier:** $0, but as above — it sleeps, and it cannot keep the database. Do not use it for real users.

## Railway (the alternative)

If you would rather use Railway than Render, the same code works with no changes: create a Railway account, **New Project > Deploy from GitHub**, pick the `price-it` repo, add a **Volume** mounted at `/var/data`, and set the same environment variables as Step 2 above (`HOST=0.0.0.0`, `PRICE_IT_DB=/var/data/price-it.db`, `SECRET_KEY`, Stripe/AI keys left blank). Railway's prices change often and are charged by use — check **railway.com** pricing before you commit to it.

---

## What is NOT done yet (do not skip these)

- **Stripe is not set up.** No one can pay the £5 a month yet, and no money has been taken. That comes next, in test mode first — see the README.
- **The AI key is not set.** Voice notes and pad photos use the labelled fallback until an AI key is added. The app still works without it.
- **The demo account is not on the live server.** The demo login (`steven@priceit.example`) only exists on a computer where someone runs `seed_demo.py`. Never run that on the live server.
- **No password reset yet.** If a beta tester forgets their password, they will need help from you for now.
- **No backup yet.** The disk keeps the data safe across redeploys, but it is not a backup. Export your data from the Account page regularly until a proper backup is set up.

## If something goes wrong

- **"Application failed to respond" / page won't load:** Render is probably still building, or the service fell asleep (free plan). Wait a minute and refresh. In the Render dashboard, check **Logs** — if it says the app started on a port, it is running.
- **Jobs disappear after a redeploy:** the persistent disk is not attached, or `PRICE_IT_DB` is not set to `/var/data/price-it.db`. Check both in the Render dashboard.
- **"Payments are not set up yet":** that is correct for now — Stripe keys are blank on purpose.
- **AI drafts say "rule-based fallback":** that is correct for now — no AI key is set yet.
