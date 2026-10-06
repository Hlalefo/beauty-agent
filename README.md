# AI Maintenance Day Booking Agent

An agent that discovers Johannesburg beauty service providers advertising on
TikTok, extracts structured contact info from their posts/bios, requests
appointment availability over WhatsApp, and writes confirmed bookings
straight into a Google Calendar.

## How it works

```
TikTok (via Apify) → GPT structured extraction → SQLite → WhatsApp (Twilio)
                                                              ↓
                                        stylist reply → webhook → GPT intent
                                        classification → Google Calendar write
```

1. **`main.py`** — searches a TikTok hashtag via Apify, extracts a structured
   salon profile (name, WhatsApp number, location, services) with an LLM,
   falls back to scraping a link-in-bio page for a phone number if needed,
   saves it to SQLite, and sends an initial WhatsApp availability request.
2. **`server.py`** — a FastAPI webhook that receives the stylist's WhatsApp
   reply, classifies it (confirmed / counter-offer / needs a human), and —
   if confirmed — checks the calendar isn't double-booked and writes the
   event.

## Setup

1. `pip install -r requirements.txt && playwright install chromium`
2. Copy `.env.example` to `.env` and fill in your keys (OpenAI, Apify,
   Twilio, target Google Calendar ID). Never commit `.env` — it's in
   `.gitignore`.
3. Add a Google service-account `credentials.json` (Calendar API enabled,
   and shared with your target calendar) to the project root.
4. Run `python main.py` to search for a provider and send a request.
5. Run `python server.py` and expose it (e.g. `ngrok http 8000`) so Twilio
   can reach `/whatsapp-webhook` with the stylist's replies.

## Known limitations / next steps

- Only one candidate is processed per run of `main.py` (it stops at the
  first provider with a usable phone number) — fine for testing, but you'll
  want a loop/queue for real use.
- A "confirmed" booking is really the AI's read of a WhatsApp reply, not a
  guaranteed reservation — there's no system on the salon's side to check
  against, so treat it as provisional until you've built in a re-confirmation
  step closer to the appointment date.
- The webhook currently keeps one pending request per phone number (the
  most recent). If you start messaging several providers at once for the
  same appointment, you'll want a dedicated `bookings` table instead of
  overloading the `salons` table's status columns.
- TikTok scraping is delegated to Apify to avoid the fragility/blocking that
  comes with scraping TikTok directly — this is deliberate, not a shortcut.

## A note on consent

The WhatsApp messages this sends should make clear they're from an
automated assistant, not a person — that's both a POPIA consideration
(you're processing someone's contact info) and just good practice for
building trust with small business owners.
