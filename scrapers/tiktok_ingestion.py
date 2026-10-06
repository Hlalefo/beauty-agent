# scrapers/tiktok_ingestion.py
import os
from openai import OpenAI
from pydantic import BaseModel, Field
from apify_client import ApifyClient
from config import Config

# Initialize Clients cleanly using our centralized configuration layer
openai_client = OpenAI(api_key=Config.OPENAI_API_KEY)
apify_client = ApifyClient(token=Config.APIFY_TOKEN)

# Define the exact data structure we require the AI to output using Pydantic
class SalonProvider(BaseModel):
    business_name: str = Field(description="The name of the salon or stylist. If unknown, use their TikTok handle.")
    whatsapp_number: str = Field(description="The South African cell or WhatsApp number starting with +27. Set to 'None' if missing.")
    location: str = Field(description="The specific Johannesburg suburb mentioned (e.g., Sandton, Rosebank, Braamfontein, Soweto).")
    services_offered: list[str] = Field(description="List of services identified (e.g., Nails, Hair, Lashes, Wigs).")
    link_in_bio: str = Field(description="Any Linktree, Beacons, or external booking URL found in their profile.")

def fetch_raw_tiktok_data(search_keyword: str):
    """Uses Apify's TikTok scraper to securely search and fetch recent posts."""
    print(f" Scraping TikTok for: '{search_keyword}'...")
    
    run_input = {
        "hashtags": [search_keyword.replace("#", "")],
        "resultsPerPage": 5, # Low count for sandbox testing loops
        "shouldDownloadVideos": False,
        "shouldDownloadCovers": False
    }
    
    # Delegate execution to Apify's proxy scraper network
    run = apify_client.actor("clockworks/tiktok-scraper").call(run_input=run_input)

    # apify-client v2+ returns the run result as a typed object (attribute access),
    # not a dict — v1.x returned a plain dict. Handle both so this doesn't break
    # again on the next dependency upgrade.
    dataset_id = (
        getattr(run, "default_dataset_id", None)
        or (run.get("defaultDatasetId") if isinstance(run, dict) else None)
    )
    if not dataset_id:
        raise RuntimeError(f"Could not find defaultDatasetId on Apify run result: {run!r}")

    # Return dataset items array payload
    dataset = apify_client.dataset(dataset_id).list_items().items
    return dataset

def parse_with_llm(raw_text: str) -> SalonProvider:
    """Uses OpenAI's structured outputs to extract clean data out of messy captions."""
    print(" Extracting structured profile using GPT...")
    
    completion = openai_client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system", 
                "content": "You are an expert data extraction assistant. Extract Johannesburg beauty service provider details from TikTok caption and bio metadata. Ensure phone numbers are formatted into standard international format (+27...)"
            },
            {
                "role": "user", 
                "content": f"Analyze this TikTok post metadata and extract the provider details:\n\n{raw_text}"
            }
        ],
        response_format=SalonProvider,
    )
    
    return completion.choices[0].message.parsed
