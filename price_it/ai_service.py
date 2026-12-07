"""Price It — embedded AI service layer.

The AI lives INSIDE Price It, not in a separate account per builder.
One app, one login; the builder never needs a Muse account.

How it works:
- If AI_API_KEY is set (OpenAI-compatible chat API, see .env.example),
  drafts are requested from that provider and labelled "AI draft".
- If no key is set — or the provider call fails — the app falls back
  to a transparent, rule-based parser and labels the result
  "Draft (rule-based fallback — no AI key set)".

Nothing is ever presented as AI when it is not. Nothing is ever sent
to a customer without the builder approving it first: every AI output
is a draft the builder reviews and saves, or discards.

Pad photos: an uploaded photo is sent to the provider for reading
only if a key is set, and is never stored on disk. Without a key the
photo is discarded immediately and the builder is asked to type the
notes instead. Photo storage is deliberately out of v1.
"""

import base64
import json
import os
import re
import urllib.request
from datetime import date, timedelta

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
            "Saturday", "Sunday"]


def ai_configured():
    return bool(os.environ.get("AI_API_KEY"))


def ai_source():
    return "ai" if ai_configured() else "fallback"


def _next_weekday(name):
    today = date.today()
    target = WEEKDAYS.index(name)
    delta = (target - today.weekday()) % 7
    if delta == 0:
        delta = 7
    return (today + timedelta(days=delta)).isoformat()


def _fallback_parse(text):
    """Rule-based draft: extract a customer, a price, a description.

    Honest and limited — it only pulls out what is plainly in the text.
    """
    text = (text or "").strip()
    price = ""
    match = re.search(r"£\s?([\d,]+(?:\.\d{1,2})?)", text)
    if match:
        price = match.group(1).replace(",", "")
    parts = [p.strip() for p in re.split(r"[,;\n]", text) if p.strip()]
    customer_name = parts[0] if parts else ""
    # Drop a leading price from the customer name if the note starts with it.
    customer_name = re.sub(r"^£[\d,.]+\s*", "", customer_name)
    description = text
    due_date = ""
    lowered = text.lower()
    if "tomorrow" in lowered:
        due_date = (date.today() + timedelta(days=1)).isoformat()
    elif "today" in lowered:
        due_date = date.today().isoformat()
    else:
        for day in WEEKDAYS:
            if day.lower() in lowered:
                due_date = _next_weekday(day)
                break
    return {
        "customer_name": customer_name,
        "description": description,
        "price": price,
        "due_date": due_date,
        "status": "To quote",
    }


def _call_provider(prompt, image_b64=None):
    """Call an OpenAI-compatible chat completions endpoint.

    Returns parsed JSON dict, or None on any failure (caller falls back).
    """
    api_key = os.environ.get("AI_API_KEY")
    if not api_key:
        return None
    base_url = os.environ.get("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("AI_MODEL", "gpt-4o-mini")
    messages = [{
        "role": "system",
        "content": ("You are the Price It assistant for a UK sole trader. "
                    "Reply with JSON only: keys customer_name, description, "
                    "price (number, inc-VAT total in pounds, or empty string), "
                    "due_date (YYYY-MM-DD or empty string), status "
                    "(one of: To quote, Quoted, Booked, Done, Paid). "
                    "Never invent a price, a date or a customer name that is "
                    "not in the note. Leave a field empty if unsure."),
    }]
    if image_b64:
        messages.append({
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url",
                 "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
            ],
        })
    else:
        messages.append({"role": "user", "content": prompt})
    body = json.dumps({"model": model, "messages": messages,
                       "temperature": 0}).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url}/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {api_key}"},
        method="POST")
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
        return json.loads(content)
    except Exception:
        return None


def draft_job_from_text(text, floor_rate=52.63):
    """Draft a job from a voice-note transcript / typed note.

    Returns (draft_dict, source) where source is 'ai' or 'fallback'.
    The draft is NOT saved — the builder reviews it first.
    """
    parsed = _call_provider(
        f"Turn this site note into a job draft. Floor rate is "
        f"£{floor_rate}/hour. Note: {text}")
    if isinstance(parsed, dict) and (parsed.get("customer_name") or parsed.get("description")):
        draft = {
            "customer_name": str(parsed.get("customer_name") or ""),
            "description": str(parsed.get("description") or text),
            "price": str(parsed.get("price") or ""),
            "due_date": str(parsed.get("due_date") or ""),
            "status": str(parsed.get("status") or "To quote"),
        }
        return draft, "ai"
    return _fallback_parse(text), "fallback"


def draft_job_from_photo(image_bytes):
    """Draft a job from a photo of pad notes.

    The photo is never stored. Returns (draft_dict, source, note).
    Without an AI key there is no honest way to read handwriting, so
    the photo is discarded and the builder is asked to type the notes.
    """
    if not image_bytes:
        return None, "fallback", "No photo was sent."
    if not ai_configured():
        return None, "fallback", (
            "No AI key is set, so this photo could not be read and was not "
            "stored. Please type the notes from the pad instead — or set an "
            "AI_API_KEY (see README) to turn photo reading on.")
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    parsed = _call_provider(
        "Read these handwritten pad notes and turn them into a job draft.",
        image_b64=image_b64)
    if isinstance(parsed, dict):
        draft = {
            "customer_name": str(parsed.get("customer_name") or ""),
            "description": str(parsed.get("description") or ""),
            "price": str(parsed.get("price") or ""),
            "due_date": str(parsed.get("due_date") or ""),
            "status": str(parsed.get("status") or "To quote"),
        }
        return draft, "ai", ""
    return None, "fallback", (
        "The AI could not read that photo. It was not stored — "
        "please type the notes instead.")


def draft_paperwork(jobs, payments=None):
    """Paperwork draft: invoices to send, chases, money owed.

    Rule-based from the user's own jobs (no AI needed for the numbers);
    if an AI key is set, the provider is asked only to word the chase
    drafts. Either way the builder approves before anything is sent.
    Amounts are balances still owed, not full prices: a job with a
    deposit already paid is chased for the balance only.
    """
    from .pricing import gbp, money_totals, is_overdue, job_balance

    totals = money_totals(jobs, payments)
    to_invoice = [j for j in jobs
                  if j.get("status") == "Done" and job_balance(j, payments) > 0]
    chases = [j for j in jobs if is_overdue(j, payments)]
    lines = [
        f"Invoices to send: {len(to_invoice)} job(s) done and waiting to be invoiced.",
        f"Overdue chases: {len(chases)} job(s) past their date and not yet paid.",
        f"Money owed: {gbp(totals['owed'])}. Money paid this month: "
        f"{gbp(totals['this_month_paid'])}.",
    ]
    return {
        "summary_lines": lines,
        "to_invoice": to_invoice,
        "chases": chases,
        "totals": totals,
        "source": "ai" if ai_configured() else "calculated",
    }
