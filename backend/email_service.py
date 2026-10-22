import smtplib
from email.mime.text import MIMEText

EMAIL = "prajwalsankpal7896@gmail.com"
PASSWORD = "dqqt nske kjog utsb"

def send_email_otp(receiver, otp):
    msg = MIMEText(f"Your AgroAI verification OTP is {otp}")
    msg["Subject"] = "AgroAI Email Verification"
    msg["From"] = EMAIL
    msg["To"] = receiver

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(EMAIL, PASSWORD)
        server.send_message(msg)