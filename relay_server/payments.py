"""
relay_server/payments.py
─────────────────────────────────────────────────────────────────────
Reusable payment module — Binance Pay (USDT) + PayPal (card/balance).

Designed to work for any product. All product-specific values come
from environment variables so the same code runs for every service
you deploy, just with different Railway env var sets.

Environment vars used:
  PRODUCT_NAME         — shown in payment description (default: TechGuyTool)
  PAYMENT_HOURS        — hours granted per payment    (default: 5)
  PAYMENT_AMOUNT_USDT  — USDT price per payment       (default: 1)
  PAYMENT_AMOUNT_USD   — USD price per payment        (default: 1)

  BINANCE_API_KEY      — Binance Pay API key
  BINANCE_SECRET_KEY   — Binance Pay secret key
  BINANCE_MERCHANT_ID  — Binance Pay merchant ID

  PAYPAL_CLIENT_ID     — PayPal Live client ID
  PAYPAL_SECRET        — PayPal Live secret
  PAYPAL_WEBHOOK_ID    — PayPal webhook ID (for signature verification)
"""

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

# ── Product config from env vars (change per deployment, not per code) ────────

PRODUCT_NAME        = os.environ.get("PRODUCT_NAME",        "TechGuyTool").strip()
PAYMENT_HOURS       = int(os.environ.get("PAYMENT_HOURS",   "5"))
PAYMENT_AMOUNT_USDT = os.environ.get("PAYMENT_AMOUNT_USDT", "1")
PAYMENT_AMOUNT_USD  = os.environ.get("PAYMENT_AMOUNT_USD",  "1")

BINANCE_API_KEY     = os.environ.get("BINANCE_API_KEY",     "")
BINANCE_SECRET_KEY  = os.environ.get("BINANCE_SECRET_KEY",  "")
BINANCE_MERCHANT_ID = os.environ.get("BINANCE_MERCHANT_ID", "")

PAYPAL_CLIENT_ID    = os.environ.get("PAYPAL_CLIENT_ID",    "")
PAYPAL_SECRET       = os.environ.get("PAYPAL_SECRET",       "")
PAYPAL_WEBHOOK_ID   = os.environ.get("PAYPAL_WEBHOOK_ID",   "")

BINANCE_PAY_URL = "https://bpay.binanceapi.com/binancepay/openapi/v2/order"
PAYPAL_BASE     = "https://api-m.paypal.com"   # live; use api-m.sandbox.paypal.com for sandbox


# ══════════════════════════════════════════════ BINANCE PAY

def _binance_sign(payload: str) -> str:
    return hmac.new(
        BINANCE_SECRET_KEY.encode(),
        payload.encode(),
        hashlib.sha512,
    ).hexdigest().upper()


def binance_create_order(user_id: str) -> dict:
    """
    Create a Binance Pay order for user_id.
    Returns:
        method, order_id, checkout_url, qr_code_url, trade_no
    Raises on API error.
    """
    if not BINANCE_API_KEY or not BINANCE_SECRET_KEY:
        raise RuntimeError("Binance credentials not configured")

    nonce    = str(int(time.time() * 1000))
    trade_no = f"{PRODUCT_NAME[:4].upper()}-{user_id}-{nonce}"

    body = {
        "env":             {"terminalType": "WEB"},   # WEB = checkout link + QR
        "merchantId":      BINANCE_MERCHANT_ID,        # required by Binance Pay API
        "merchantTradeNo": trade_no,
        "orderAmount":     PAYMENT_AMOUNT_USDT,
        "currency":        "USDT",
        "description":     f"{PRODUCT_NAME} — {PAYMENT_HOURS}h access",
        "returnUrl":       "https://t.me/",            # sends user back to Telegram after pay
        "cancelUrl":       "https://t.me/",
        "goods": {
            "goodsType":        "02",
            "goodsCategory":    "Z000",
            "referenceGoodsId": f"{PRODUCT_NAME.lower().replace(' ', '_')}_access",
            "goodsName":        f"{PRODUCT_NAME} Access",
        },
    }
    body_str    = json.dumps(body)
    payload_str = f"{nonce}\n{nonce}\n{body_str}\n"
    signature   = _binance_sign(payload_str)

    headers = {
        "Content-Type":              "application/json",
        "BinancePay-Timestamp":      nonce,
        "BinancePay-Nonce":          nonce,
        "BinancePay-Certificate-SN": BINANCE_API_KEY,
        "BinancePay-Signature":      signature,
    }
    req = urllib.request.Request(
        BINANCE_PAY_URL, data=body_str.encode(), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        result = json.loads(resp.read().decode())

    if result.get("status") != "SUCCESS":
        raise RuntimeError(f"Binance: {result.get('errorMessage', 'unknown error')}")

    data = result["data"]
    return {
        "method":       "binance",
        "order_id":     data["prepayId"],
        "checkout_url": data["checkoutUrl"],
        "qr_code_url":  data.get("qrcodeLink", ""),
        "trade_no":     trade_no,
    }


def binance_verify_webhook(raw_body: str, signature: str) -> bool:
    """Verify Binance Pay webhook signature."""
    try:
        expected = _binance_sign(raw_body)
        return hmac.compare_digest(expected, signature.upper())
    except Exception:
        return False


def binance_parse_webhook(data: dict) -> dict | None:
    """
    Extract user_id from a Binance PAY_SUCCESS webhook.
    Returns {"user_id": ..., "method": "binance", "ref": ...} or None.
    """
    if data.get("bizType") != "PAY" or data.get("bizStatus") != "PAY_SUCCESS":
        return None
    try:
        biz      = json.loads(data.get("bizData", "{}"))
        trade_no = biz.get("merchantTradeNo", "")
        # trade_no format: PREFIX-user_id-nonce
        parts = trade_no.split("-")
        if len(parts) >= 3:
            return {"user_id": parts[1], "method": "binance", "ref": trade_no}
    except Exception:
        pass
    return None


# ══════════════════════════════════════════════ PAYPAL

def _paypal_token() -> str:
    if not PAYPAL_CLIENT_ID or not PAYPAL_SECRET:
        raise RuntimeError("PayPal credentials not configured")
    creds = base64.b64encode(f"{PAYPAL_CLIENT_ID}:{PAYPAL_SECRET}".encode()).decode()
    data  = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
    req   = urllib.request.Request(
        f"{PAYPAL_BASE}/v1/oauth2/token",
        data=data,
        headers={
            "Authorization":  f"Basic {creds}",
            "Content-Type":   "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())["access_token"]


def paypal_create_order(user_id: str) -> dict:
    """
    Create a PayPal order for user_id.
    Returns: method, order_id, checkout_url
    """
    token = _paypal_token()
    body  = {
        "intent": "CAPTURE",
        "purchase_units": [{
            "amount":      {"currency_code": "USD", "value": PAYMENT_AMOUNT_USD},
            "description": f"{PRODUCT_NAME} — {PAYMENT_HOURS}h access",
            "custom_id":   f"{PRODUCT_NAME[:4].upper()}-{user_id}",
        }],
        "application_context": {
            "brand_name":   PRODUCT_NAME,
            "return_url":   "https://t.me/",        # sends user back to Telegram
            "cancel_url":   "https://t.me/",
            "user_action":  "PAY_NOW",
        },
    }
    req = urllib.request.Request(
        f"{PAYPAL_BASE}/v2/checkout/orders",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type":  "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        result = json.loads(resp.read().decode())

    approve_url = next(
        (link["href"] for link in result.get("links", []) if link["rel"] == "approve"),
        "",
    )
    return {
        "method":       "paypal",
        "order_id":     result["id"],
        "checkout_url": approve_url,
    }


def paypal_verify_webhook(headers: dict, raw_body: str) -> bool:
    """Verify PayPal webhook signature via PayPal API."""
    if not PAYPAL_WEBHOOK_ID:
        return False
    try:
        token   = _paypal_token()
        payload = {
            "auth_algo":        headers.get("PAYPAL-AUTH-ALGO", ""),
            "cert_url":         headers.get("PAYPAL-CERT-URL", ""),
            "transmission_id":  headers.get("PAYPAL-TRANSMISSION-ID", ""),
            "transmission_sig": headers.get("PAYPAL-TRANSMISSION-SIG", ""),
            "transmission_time":headers.get("PAYPAL-TRANSMISSION-TIME", ""),
            "webhook_id":       PAYPAL_WEBHOOK_ID,
            "webhook_event":    json.loads(raw_body),
        }
        req = urllib.request.Request(
            f"{PAYPAL_BASE}/v1/notifications/verify-webhook-signature",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type":  "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode())
        return result.get("verification_status") == "SUCCESS"
    except Exception:
        return False


def paypal_parse_webhook(data: dict) -> dict | None:
    """
    Extract user_id from a PayPal PAYMENT.CAPTURE.COMPLETED webhook.
    Returns {"user_id": ..., "method": "paypal", "ref": ...} or None.
    """
    if data.get("event_type") != "PAYMENT.CAPTURE.COMPLETED":
        return None
    try:
        units     = data.get("resource", {}).get("purchase_units", [{}])
        custom_id = units[0].get("custom_id", "") if units else ""
        # custom_id format: PREFIX-user_id
        parts = custom_id.split("-")
        if len(parts) >= 2:
            return {"user_id": parts[1], "method": "paypal", "ref": custom_id}
    except Exception:
        pass
    return None
