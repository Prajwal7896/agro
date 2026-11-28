
import os
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

EMAIL = os.getenv("EMAIL_ADDRESS")
PASSWORD = os.getenv("EMAIL_PASSWORD")


def send_email_otp(receiver, otp):
    if not EMAIL or not PASSWORD:
        raise RuntimeError("Email credentials are not configured")

    msg = MIMEText(f"Your AgroAI verification OTP is {otp}")
    msg["Subject"] = "AgroAI Email Verification"
    msg["From"] = EMAIL
    msg["To"] = receiver

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(EMAIL, PASSWORD)
        server.send_message(msg)
