# server.py
import uvicorn
from fastapi import FastAPI, Form, Response, Request, HTTPException
from openai import OpenAI
from pydantic import BaseModel, Field
from twilio.request_validator import RequestValidator
from config import Config
from calendar_sync.calendar_manager import check_slot_available, create_calendar_event
from communications.whatsapp_manager import send_whatsapp_booking_request, send_user_notification
from database.database_manager import get_salon_by_phone, update_salon_status
from scheduling.time_parser import parse_requested_slot

app = FastAPI(title="AI Beauty Agent Webhook Gateway")
openai_client = OpenAI(api_key=Config.OPENAI_API_KEY)
twilio_validator = RequestValidator(Config.TWILIO_AUTH_TOKEN)


class ReplyAnalysis(BaseModel):
    is_slot_available: bool = Field(description="True if the stylist explicitly confirmed the requested slot is open and available.")
    proposed_alternative: str = Field(description="If they said no but offered a different time/day, extract it here. Otherwise, set to 'None'.")
    requires_human_intervention: bool = Field(description="True if the text is complex, angry, or asks a question that an AI calendar cannot resolve automatically.")


def analyze_stylist_reply(reply_text: str) -> ReplyAnalysis:
    """Uses OpenAI Structured Outputs to classify the conversational intent of the stylist."""
    print(f"🧠 AI analyzing response content: '{reply_text}'")

    system_prompt = (
        "You are an administrative scheduling coordinator. Analyze this incoming WhatsApp message from a salon "
        "stylist responding to an appointment request. Classify their intent into the required structured format."
    )

    completion = openai_client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Stylist message: {reply_text}"}
        ],
        response_format=ReplyAnalysis,
    )
    return completion.choices[0].message.parsed


async def verify_twilio_request(request: Request, form_data: dict):
    """Rejects webhook calls that didn't actually come from Twilio. Off by default
    (VERIFY_TWILIO_SIGNATURE=false) so local ngrok testing isn't blocked, but you
    should turn this on once you have a stable public URL — otherwise anyone who
    finds your webhook URL can forge 'confirmed' bookings straight into your calendar."""
    if not Config.VERIFY_TWILIO_SIGNATURE:
        return
    signature = request.headers.get("X-Twilio-Signature", "")
    url = str(request.url)
    if not twilio_validator.validate(url, form_data, signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")


@app.post("/whatsapp-webhook")
async def receive_whatsapp_reply(request: Request, From: str = Form(...), Body: str = Form(...)):
    """
    Exposes an HTTP endpoint for Twilio to send incoming WhatsApp replies to.
    Twilio formats these payloads as standard application/x-www-form-urlencoded data.
    """
    form_data = dict(await request.form())
    await verify_twilio_request(request, form_data)

    clean_sender = From.replace("whatsapp:", "").strip()
    print(f"\n📥 Incoming Webhook triggered! Message from sender {clean_sender}: '{Body}'")

    # 0. Figure out WHICH salon and WHICH requested slot this reply belongs to.
    #    Without this lookup the rest of the flow has nothing real to act on.
    salon = get_salon_by_phone(clean_sender)
    if not salon:
        print(f"⚠️ Reply from an unrecognized number ({clean_sender}) — no matching outbound request found. Ignoring.")
        return Response(content="<Response></Response>", media_type="application/xml")

    salon_name = salon.get("business_name") or "the stylist"

    # 1. Run the incoming message through our AI translation brain
    analysis = analyze_stylist_reply(Body)

    # 2. Executive Automation Branching based on AI decision structures
    if analysis.requires_human_intervention:
        print(f"🚨 Human Intervention Flagged for {salon_name}! Relaying alert to manager.")
        if Config.MY_PERSONAL_NUMBER:
            send_user_notification(
                to_my_personal_number=Config.MY_PERSONAL_NUMBER,
                salon_name=salon_name,
                appointment_details=f"needs your attention — they replied: \"{Body}\""
            )
        return Response(content="<Response></Response>", media_type="application/xml")

    if analysis.is_slot_available:
        print(f"🎉 Confirmation verified by AI for {salon_name}! Attempting to finalize scheduling reservation...")

        start_iso = salon.get("requested_start_iso")
        end_iso = salon.get("requested_end_iso")
        friendly_time_string = salon.get("requested_slot_text") or "the requested time"

        # Fallback: if the original request never resolved to a concrete ISO slot
        # (e.g. time_parser failed at send time), try resolving it now instead of
        # writing garbage dates to the calendar.
        if not start_iso or not end_iso:
            try:
                resolved = parse_requested_slot(friendly_time_string)
                start_iso, end_iso, friendly_time_string = resolved.start_iso, resolved.end_iso, resolved.friendly_display
            except Exception as e:
                print(f" Could not resolve a concrete time slot, aborting booking: {e}")
                update_salon_status(clean_sender, "needs_review")
                return Response(content="<Response></Response>", media_type="application/xml")

        # Execute the absolute atomic check against current Google Calendar state
        if check_slot_available(start_iso, end_iso):
            # 1. Write it to Google Calendar
            create_calendar_event(
                summary=f"Maintenance Appointment 💅✨ ({salon_name})",
                location=salon.get("location") or "Johannesburg Salon",
                start_iso=start_iso,
                end_iso=end_iso
            )
            update_salon_status(clean_sender, "confirmed")

            # 2. Text the STYLIST to confirm and close the loop nicely
            send_whatsapp_booking_request(clean_sender, salon_name, "Thank you so much! I am all booked into my calendar. See you then! 🌸")

            # 3. Notify YOU so you're never surprised
            if Config.MY_PERSONAL_NUMBER:
                send_user_notification(
                    to_my_personal_number=Config.MY_PERSONAL_NUMBER,
                    salon_name=salon_name,
                    appointment_details=friendly_time_string
                )
            else:
                print("⚠️ MY_PERSONAL_NUMBER not set in .env — skipping personal notification.")

        else:
            print(" Double-booking race condition prevented. Calendar slot was taken.")
            update_salon_status(clean_sender, "needs_review")

    elif analysis.proposed_alternative != "None":
        print(f" {salon_name} counter-offered an alternative slot: {analysis.proposed_alternative}")
        # Next sprint: re-parse this into ISO via parse_requested_slot(), store it
        # via mark_request_sent(), and either auto-check availability or flag for review.
        update_salon_status(clean_sender, "needs_review")

    # Return an empty TwiML document to let Twilio know we successfully absorbed the data packet
    return Response(content="<Response></Response>", media_type="application/xml")


if __name__ == "__main__":
    # Start the server locally on port 8000
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
