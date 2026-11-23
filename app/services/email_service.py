
import smtplib
from email.message import EmailMessage

from app.core.config import settings


class EmailService:

    def send_email(
        self,
        recipient: str,
        subject: str,
        body: str,
    ):

        if not all([
            settings.SMTP_HOST,
            settings.SMTP_USERNAME,
            settings.SMTP_PASSWORD,
            settings.SMTP_FROM_EMAIL,
        ]):
            raise ValueError("SMTP configuration is incomplete")

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = settings.SMTP_FROM_EMAIL
        message["To"] = recipient
        message.set_content(body)

        try:
            with smtplib.SMTP(
                settings.SMTP_HOST,
                settings.SMTP_PORT,
                timeout=20
            ) as server:

                if settings.SMTP_USE_TLS:
                    server.starttls()

                server.login(
                    settings.SMTP_USERNAME,
                    settings.SMTP_PASSWORD
                )

                server.send_message(message)

            return {
                "success": True,
                "message": "Email sent successfully"
            }

        except Exception as error:
            raise RuntimeError(
                f"Email delivery failed: {error}"
            ) from error
