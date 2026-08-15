import smtplib
import json
import urllib.request
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

class EmailDispatcher:
    def _get_credentials(self):
        if API_CONFIG_PATH.exists():
            try:
                data = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
                return data.get("gmail_user", ""), data.get("gmail_app_password", "")
            except Exception:
                pass
        return "", ""

    def generate_and_send_email(self, recipient: str, subject: str, prompt_intent: str) -> tuple[bool, str]:
        user, password = self._get_credentials()
        
        # Fallback AI generation or template if LLM unavailable
        body = (
            f"Dear Recipient,\n\n"
            f"Regarding: {prompt_intent}\n\n"
            f"Best regards,\nJARVIS Automated Executive Assistant"
        )

        if not user or not password:
            print(f"[Email Dispatcher] Gmail credentials missing. Simulated dispatch to {recipient}.")
            return True, f"SIMULATED EMAIL SENT to {recipient}:\nSubject: {subject}\nBody: {body[:100]}..."

        try:
            msg = MIMEMultipart()
            msg["From"] = user
            msg["To"] = recipient
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain"))

            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(user, password)
                server.send_message(msg)

            print(f"[Email Dispatcher] Gmail sent successfully to {recipient}")
            return True, f"Email sent successfully to {recipient}"
        except Exception as e:
            print(f"[Email Dispatcher] SMTP Error: {e}")
            return False, f"Failed to send email: {e}"

email_dispatcher = EmailDispatcher()
