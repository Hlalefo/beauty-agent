# communications/whatsapp_manager.py
from twilio.rest import Client
from openai import OpenAI
from config import Config

twilio_client = Client(Config.TWILIO_ACCOUNT_SID, Config.TWILIO_AUTH_TOKEN)
openai_client = OpenAI(api_key=Config.OPENAI_API_KEY)

def generate_localized_message(salon_name: str, requested_slot: str) -> str:
    prompt = (
        f"Draft a short, warm, polite WhatsApp message to a beauty stylist named '{salon_name}'. "
        f"Ask if they have availability on '{requested_slot}'. Use natural, warm phrasing "
        f"typical for small independent businesses in Johannesburg, avoiding robotic corporate templates."
    )
    completion = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}]
    )
    return completion.choices[0].message.content

def send_whatsapp_booking_request(to_number: str, salon_name: str, requested_slot: str):
    body_text = generate_localized_message(salon_name, requested_slot)
    formatted_to = f"whatsapp:{to_number}" if not to_number.startswith("whatsapp:") else to_number
    try:
        message = twilio_client.messages.create(
            from_=Config.TWILIO_WHATSAPP_NUMBER,
            body=body_text,
            to=formatted_to
        )
        print(f"📡 Twilio request dispatched to {salon_name}. SID: {message.sid}")
        return message.sid
    except Exception as e:
        print(f" Twilio delivery exception: {e}")
        return None


def send_user_notification(to_my_personal_number: str, salon_name: str, appointment_details: str):
    """
    Sends an immediate, structured notification to YOUR personal phone number
    confirming that the AI has successfully completed a booking loop.
    """
    # Force standard international format
    formatted_to = f"whatsapp:{to_my_personal_number}" if not to_my_personal_number.startswith("whatsapp:") else to_my_personal_number
    
    # Create a clean, unmissable confirmation template
    notification_body = (
        f"🔔 **AI AUTOMATION NOTIFICATION** 🔔\n\n"
        f"Hey! Your AI Agent just locked in an appointment for your Maintenance Day. ✨\n\n"
        f"📍 **Provider:** {salon_name}\n"
        f"📅 **Confirmed Slot:** {appointment_details}\n"
        f"📋 **Status:** Successfully written to your Google Calendar.\n\n"
        f"No need to wonder—your schedule is completely synced! 🌸"
    )
    
    try:
        message = twilio_client.messages.create(
            from_=Config.TWILIO_WHATSAPP_NUMBER,
            body=notification_body,
            to=formatted_to
        )
        print(f"📲 Direct User Notification dispatched to your personal line. SID: {message.sid}")
        return message.sid
    except Exception as e:
        print(f" Failed to dispatch direct notification to user: {e}")
        return None
