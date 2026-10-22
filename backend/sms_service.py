import os
from twilio.rest import Client

client = Client(
    os.getenv("TWILIO_ACCOUNT_SID"),
    os.getenv("TWILIO_AUTH_TOKEN")
)

def send_sms(phone, otp):
    client.messages.create(
        body=f"Your AgroAI OTP is {otp}",
        from_=os.getenv("TWILIO_PHONE_NUMBER"),
        to=phone
    )