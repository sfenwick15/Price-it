"""Price It — Stripe subscriptions (test mode).

£5/month founding price. Beta is free for 4 weeks (the trial window
in the users table), then £5/month locked in for founding users.

No real keys are in this codebase. Everything comes from env vars:
    STRIPE_SECRET_KEY        sk_test_... (test mode only, to start)
    STRIPE_PUBLISHABLE_KEY  pk_test_...
    STRIPE_PRICE_ID          price_... for the £5/month price created
                             in the Stripe dashboard (test mode)
    STRIPE_WEBHOOK_SECRET    whsec_... (optional, for live webhooks)

If no key is set, checkout is disabled and the billing page says so
plainly — the app still works, and no payment is ever taken.
The Stripe API is called directly over HTTPS with urllib; there is no
Stripe SDK dependency.
"""

import json
import os
import urllib.parse
import urllib.request

PRICE_GBP_MONTHLY = 5


def stripe_configured():
    return bool(os.environ.get("STRIPE_SECRET_KEY")
                and os.environ.get("STRIPE_PRICE_ID"))


def create_checkout_session(*, user_email, success_url, cancel_url):
    """Create a Stripe Checkout session for the £5/month subscription.

    Returns (url, error). url is None when Stripe is not configured
    or the call fails — the caller must show the error, not a fake link.
    """
    secret = os.environ.get("STRIPE_SECRET_KEY")
    price_id = os.environ.get("STRIPE_PRICE_ID")
    if not secret or not price_id:
        return None, ("Stripe is not set up yet. Add STRIPE_SECRET_KEY and "
                      "STRIPE_PRICE_ID (test mode) — see README.")
    data = urllib.parse.urlencode({
        "mode": "subscription",
        "customer_email": user_email,
        "line_items[0][price]": price_id,
        "line_items[0][quantity]": "1",
        "success_url": success_url,
        "cancel_url": cancel_url,
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.stripe.com/v1/checkout/sessions", data=data,
        headers={"Authorization": f"Bearer {secret}"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload.get("url"), None
    except Exception as exc:
        return None, f"Stripe checkout failed: {exc}"
