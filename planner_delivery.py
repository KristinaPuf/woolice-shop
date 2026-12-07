import os
import smtplib
import ssl
from email.message import EmailMessage

import requests
from flask import Blueprint, abort, request

bp = Blueprint("planner_delivery", __name__)

PAYPAL_IPN_URL = "https://ipnpb.paypal.com/cgi-bin/webscr"
_seen_txn = set() # sprecava dupli mejl ako PayPal posalje isto obavestenje dvaput


def _telegram(text):
    token, chat = os.getenv("BOT_TOKEN"), os.getenv("CHAT_ID")
    if not token or not chat:
        return
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      data={"chat_id": chat, "text": text}, timeout=10)
    except requests.RequestException:
        pass


def send_planner_email(to_addr, first_name=""):
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASSWORD")
    link = os.getenv("PLANNER_LINK")
    if not (user and password and link and to_addr):
        return False

    msg = EmailMessage()
    msg["Subject"] = "Your Woolice Felts 2027 Planner"
    msg["From"] = f"Woolice Felts <{user}>"
    msg["To"] = to_addr
    msg.set_content(
        f"Hi {first_name or 'there'},\n\n"
        "Thank you so much for your order! Here is your 2027 planner:\n\n"
        f"{link}\n\n"
        "Open the link to view, download or print your planner. "
        "If anything doesn't work, just reply to this email and I'll help.\n\n"
        "Warm wishes,\nKristina\nWoolice Felts\nhttps://woolice.art\n"
    )
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=20) as s:
            s.login(user, password)
            s.send_message(msg)
        return True
    except Exception as e: # ne ispisuj lozinku ni detalje
        print("Mail error:", type(e).__name__)
        return False


@bp.route("/ipn", methods=["POST"])
def ipn():
    raw = request.get_data()
    try:
        # PayPal mora da potvrdi da je obavestenje stvarno njegovo
        r = requests.post(PAYPAL_IPN_URL, data=b"cmd=_notify-validate&" + raw,
                          headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=15)
    except requests.RequestException:
        return "", 500 # PayPal ce probati ponovo
    if r.text != "VERIFIED":
        return "", 200

    f = request.form
    if f.get("payment_status") != "Completed":
        return "", 200
    expected = os.getenv("PAYPAL_EMAIL")
    if expected and f.get("receiver_email", "").lower() != expected.lower():
        return "", 200
    txn = f.get("txn_id", "")
    if txn in _seen_txn:
        return "", 200
    _seen_txn.add(txn)

    item, buyer, amount = f.get("item_name", ""), f.get("payer_email", ""), f.get("mc_gross", "")
    if "planner" in item.lower():
        sent = send_planner_email(buyer, f.get("first_name", ""))
        if sent:
            _telegram(f"🗓 Planner sold ({amount} USD). Link sent to {buyer}.")
        else:
            _telegram(f"⚠️ Planner sold ({amount} USD) but the email FAILED. Send the link manually to {buyer}.")
    else:
        _telegram(f"💰 New payment: {item} ({amount} USD) from {buyer}.")
    return "", 200


@bp.route("/admin/test-planner-mail")
def test_planner_mail():
    """Proba mejla bez kupovine: /admin/test-planner-mail?key=TVOJ_ADMIN_KEY&to=tvoj@mejl.com"""
    key = os.getenv("ADMIN_KEY")
    if not key or request.args.get("key") != key:
        abort(404)
    to = request.args.get("to") or os.getenv("SMTP_USER")
    return ("Email sent." if send_planner_email(to, "Test") else "Email FAILED."), 200