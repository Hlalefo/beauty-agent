# scheduling/time_parser.py
"""
Resolves a natural-language appointment request (e.g. "next Thursday afternoon
at 2 PM") into a concrete ISO 8601 start/end datetime in the Africa/Johannesburg
timezone. Without this, the rest of the pipeline has nothing real to write to
Google Calendar or check availability against.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from openai import OpenAI
from pydantic import BaseModel, Field
from config import Config

openai_client = OpenAI(api_key=Config.OPENAI_API_KEY)
JOBURG_TZ = ZoneInfo("Africa/Johannesburg")

DEFAULT_APPOINTMENT_LENGTH = timedelta(hours=2)


class TimeSlot(BaseModel):
    start_iso: str = Field(description="ISO 8601 datetime with timezone offset, e.g. 2026-10-01T14:00:00+02:00")
    end_iso: str = Field(description="ISO 8601 datetime with timezone offset, roughly 2 hours after start unless a duration was explicitly given.")
    friendly_display: str = Field(description="Human-readable version, e.g. 'Thursday, 1 October from 2:00 PM to 4:00 PM'.")


def parse_requested_slot(description: str, reference_dt: datetime | None = None) -> TimeSlot:
    """Turns a free-text time request into a structured, real ISO datetime range.
    `reference_dt` anchors relative phrases like 'next Thursday' — defaults to now."""
    reference_dt = reference_dt or datetime.now(JOBURG_TZ)

    system_prompt = (
        "You convert a customer's natural-language appointment request into a precise "
        "ISO 8601 datetime range in the Africa/Johannesburg timezone (UTC+2, no DST). "
        f"The current date and time is {reference_dt.isoformat()} ({reference_dt.strftime('%A')}). "
        "Resolve relative phrases ('next Thursday', 'tomorrow afternoon') against that. "
        "If no explicit end time or duration is given, default the appointment length to 2 hours. "
        "Always return real calendar dates, never placeholders."
    )

    completion = openai_client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Requested time: {description}"}
        ],
        response_format=TimeSlot,
    )
    return completion.choices[0].message.parsed
