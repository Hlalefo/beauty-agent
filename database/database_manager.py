import sqlite3
import json
from datetime import datetime
from config import Config

DB_NAME = str(Config.DATABASE_PATH)

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS salons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tiktok_handle TEXT UNIQUE NOT NULL,
            business_name TEXT,
            whatsapp_number TEXT,
            location TEXT,
            services_offered TEXT,
            link_in_bio TEXT,
            discovered_at TEXT,
            -- Booking state: tracks the conversation lifecycle per salon so the
            -- webhook knows which slot/salon an incoming reply belongs to.
            status TEXT DEFAULT 'new',                 -- new | contacted | confirmed | declined
            requested_slot_text TEXT,                  -- e.g. "next Thursday afternoon at 2 PM"
            requested_start_iso TEXT,
            requested_end_iso TEXT,
            last_contacted_at TEXT
        )
    ''')
    conn.commit()
    conn.close()

def save_or_update_salon(salon_data: dict, tiktok_handle: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    services_json = json.dumps(salon_data.get("services_offered", []))
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    try:
        cursor.execute('''
            INSERT OR REPLACE INTO salons (
                tiktok_handle, business_name, whatsapp_number, location, services_offered, link_in_bio, discovered_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            tiktok_handle,
            salon_data.get("business_name"),
            salon_data.get("whatsapp_number"),
            salon_data.get("location"),
            services_json,
            salon_data.get("link_in_bio"),
            current_time
        ))
        conn.commit()
        print(f"💾 Saved/Updated database profile for: @{tiktok_handle}")
    except sqlite3.Error as e:
        print(f" Database entry error: {e}")
        conn.rollback()
    finally:
        conn.close()


def _normalize_phone(phone: str) -> str:
    """Strips the 'whatsapp:' prefix so numbers compare consistently."""
    return phone.replace("whatsapp:", "").strip()


def mark_request_sent(whatsapp_number: str, requested_slot_text: str,
                       requested_start_iso: str | None, requested_end_iso: str | None):
    """Records that an outbound booking request was sent, and what slot/time it asked for.
    This is what lets the webhook later resolve an incoming reply back to the right
    salon and the right requested appointment window."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        cursor.execute('''
            UPDATE salons
            SET status = 'contacted',
                requested_slot_text = ?,
                requested_start_iso = ?,
                requested_end_iso = ?,
                last_contacted_at = ?
            WHERE whatsapp_number = ?
        ''', (requested_slot_text, requested_start_iso, requested_end_iso,
              current_time, _normalize_phone(whatsapp_number)))
        conn.commit()
    except sqlite3.Error as e:
        print(f" Database update error (mark_request_sent): {e}")
        conn.rollback()
    finally:
        conn.close()


def get_salon_by_phone(whatsapp_number: str) -> dict | None:
    """Looks up the salon (and its pending request, if any) by WhatsApp number.
    This is how the webhook figures out who just replied and what they're replying to."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        cursor.execute(
            'SELECT * FROM salons WHERE whatsapp_number = ? ORDER BY last_contacted_at DESC LIMIT 1',
            (_normalize_phone(whatsapp_number),)
        )
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_salon_status(whatsapp_number: str, status: str):
    """Updates the booking-conversation status for a salon, e.g. after a
    confirmation is written to the calendar or a slot is declined."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute(
            'UPDATE salons SET status = ? WHERE whatsapp_number = ?',
            (status, _normalize_phone(whatsapp_number))
        )
        conn.commit()
    except sqlite3.Error as e:
        print(f" Database update error (update_salon_status): {e}")
        conn.rollback()
    finally:
        conn.close()
