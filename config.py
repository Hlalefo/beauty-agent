# config.py
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH)

class Config:
    ROOT_DIR = BASE_DIR
    DATABASE_PATH = BASE_DIR / "joburg_salons.db"
    GOOGLE_CREDS_PATH = BASE_DIR / "credentials.json"
    
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    APIFY_TOKEN = os.getenv("APIFY_TOKEN")
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886")
    TARGET_CALENDAR_ID = os.getenv("TARGET_CALENDAR_ID")

    # Your own number, so the agent can notify you when it books something.
    # Was previously hardcoded inside server.py — set it in .env instead.
    MY_PERSONAL_NUMBER = os.getenv("MY_PERSONAL_NUMBER")

    # Set to "true" once your ngrok/production URL is stable, to verify that
    # incoming /whatsapp-webhook requests genuinely come from Twilio.
    VERIFY_TWILIO_SIGNATURE = os.getenv("VERIFY_TWILIO_SIGNATURE", "false").lower() == "true"

    @classmethod
    def validate_keys(cls):
        missing = []
        critical = [
            ("OPENAI_API_KEY", cls.OPENAI_API_KEY),
            ("APIFY_TOKEN", cls.APIFY_TOKEN),
            ("TWILIO_ACCOUNT_SID", cls.TWILIO_ACCOUNT_SID),
            ("TWILIO_AUTH_TOKEN", cls.TWILIO_AUTH_TOKEN),
            ("TARGET_CALENDAR_ID", cls.TARGET_CALENDAR_ID)
        ]
        for name, value in critical:
            if not value:
                missing.append(name)
        if missing:
            print(f" Configuration Alert: Missing values for: {', '.join(missing)}")
            return False

        # Non-fatal: only needed once you're actually writing to the calendar,
        # but worth a heads-up early rather than a crash mid-pipeline.
        if not cls.GOOGLE_CREDS_PATH.exists():
            print(f"  Heads up: no Google service-account file found at {cls.GOOGLE_CREDS_PATH}. "
                  f"Calendar reads/writes will fail until it's added.")
        if not cls.MY_PERSONAL_NUMBER:
            print("  Heads up: MY_PERSONAL_NUMBER is not set in .env — you won't get notified when a booking is confirmed.")

        return True
