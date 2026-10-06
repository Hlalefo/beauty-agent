# calendar_sync/calendar_manager.py
import os
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from config import Config

SCOPES = ['https://www.googleapis.com/auth/calendar']

def get_calendar_service():
    creds_path = str(Config.GOOGLE_CREDS_PATH)
    if not os.path.exists(creds_path):
        raise FileNotFoundError(f" Missing credentials file at: {creds_path}")
    credentials = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
    return build('calendar', 'v3', credentials=credentials)

def check_slot_available(start_iso: str, end_iso: str) -> bool:
    service = get_calendar_service()
    try:
        events_result = service.events().list(
            calendarId=Config.TARGET_CALENDAR_ID,
            timeMin=start_iso,
            timeMax=end_iso,
            singleEvents=True
        ).execute()
        return len(events_result.get('items', [])) == 0
    except Exception as e:
        print(f" Calendar viewing constraint failed: {e}")
        return False

def create_calendar_event(summary: str, location: str, start_iso: str, end_iso: str):
    service = get_calendar_service()
    event_payload = {
        'summary': summary,
        'location': location,
        'description': '🤖 Arranged autonomously by your AI Maintenance Agent.',
        'start': {'dateTime': start_iso, 'timeZone': 'Africa/Johannesburg'},
        'end': {'dateTime': end_iso, 'timeZone': 'Africa/Johannesburg'}
    }
    try:
        event = service.events().insert(calendarId=Config.TARGET_CALENDAR_ID, body=event_payload).execute()
        print(f"🎉 Appointment reserved successfully on Google Calendar.")
        return event.get('id')
    except Exception as e:
        print(f" Calendar push crash: {e}")
        return None
