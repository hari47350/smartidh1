import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587

SMTP_EMAIL = os.getenv("SMTP_EMAIL")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")


def _send_email(to_email: str, subject: str, body: str):
    if not SMTP_EMAIL or not SMTP_PASSWORD:
        raise RuntimeError("SMTP credentials not set")

    msg = MIMEMultipart()
    msg["From"] = SMTP_EMAIL
    msg["To"] = to_email
    msg["Subject"] = subject

    msg.attach(MIMEText(body, "plain"))

    server = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
    server.ehlo()
    server.starttls()
    server.login(SMTP_EMAIL, SMTP_PASSWORD)
    server.send_message(msg)
    server.quit()


def send_verification_email(email: str, token: str):
    link = f"http://127.0.0.1:8000/auth/verify-email?token={token}"
    body = f"""
Hi,

Please verify your email by clicking the link below:

{link}

Thanks,
SmartIDH3 Team
"""
    _send_email(email, "Verify your email", body)


def send_reset_email(email: str, token: str):
    link = f"http://127.0.0.1:8000/auth/reset-password?token={token}"
    body = f"""
Hi,

Click the link below to reset your password:

{link}

If you did not request this, ignore this email.
"""
    _send_email(email, "Reset your password", body)
