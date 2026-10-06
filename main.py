# main.py
import sys
from config import Config
from database.database_manager import init_db, save_or_update_salon, mark_request_sent
from scrapers.tiktok_ingestion import fetch_raw_tiktok_data, parse_with_llm
from scrapers.bio_link_scraper import extract_phone_from_bio_link
from communications.whatsapp_manager import send_whatsapp_booking_request
from scheduling.time_parser import parse_requested_slot
from calendar_sync import calendar_manager

def run_pipeline(search_hashtag: str, booking_time_description: str):
    print("\n Starting AI Maintenance Agent Pipeline...")
    
    # 1. Environment Key Validation Check
    if not Config.validate_keys():
        sys.exit(" Pipeline stopped due to uninitialized credentials.")
        
    # 2. Spin up localized database schemas
    init_db()
    
    # 3. Pull raw posts down from TikTok
    try:
        posts = fetch_raw_tiktok_data(search_hashtag)
    except Exception as e:
        print(f" Ingestion stopped: Scraper error: {e}")
        print(" TIP: Double check that your APIFY_TOKEN in the .env file is copy-pasted correctly.")
        return

    # 4. Iterative processing loop
    candidate_found = False
    for post in posts:
        handle = post.get('authorMeta', {}).get('name', 'unknown_stylist')
        combined_text = f"Handle: {handle}\nBio: {post.get('authorMeta', {}).get('signature')}\nCaption: {post.get('text')}"
        
        try:
            # Structuring raw social text
            profile = parse_with_llm(combined_text)
            
            # Playwright browser fallback routine
            if not profile.whatsapp_number or profile.whatsapp_number == "None":
                if profile.link_in_bio and profile.link_in_bio != "None":
                    recovered_phone = extract_phone_from_bio_link(profile.link_in_bio)
                    if recovered_phone:
                        profile.whatsapp_number = recovered_phone
            
            # Commit clean profile data if a contact method exists
            if profile.whatsapp_number and profile.whatsapp_number != "None":
                save_or_update_salon(profile.model_dump(), handle)

                # 5. Outbound Scheduling Phase
                print(f" Found booking candidate: {profile.business_name} ({profile.whatsapp_number})")

                # Resolve the free-text request ("next Thursday at 2pm") into a real ISO slot
                # up front, so the webhook has something concrete to check/write later.
                try:
                    slot = parse_requested_slot(booking_time_description)
                except Exception as e:
                    print(f" Could not resolve requested time to a calendar slot: {e}")
                    slot = None

                # Direct dispatch step
                send_whatsapp_booking_request(
                    to_number=profile.whatsapp_number,
                    salon_name=profile.business_name,
                    requested_slot=booking_time_description
                )

                # Persist what was requested so the /whatsapp-webhook handler can later
                # match an incoming reply back to this salon and this exact time slot.
                mark_request_sent(
                    whatsapp_number=profile.whatsapp_number,
                    requested_slot_text=booking_time_description,
                    requested_start_iso=slot.start_iso if slot else None,
                    requested_end_iso=slot.end_iso if slot else None,
                )

                print(" Action dispatched to candidate successfully. Pausing outbound pipeline loop.")
                candidate_found = True
                break
                
        except Exception as e:
            print(f" Skip log: Failed to map business process details for @{handle}: {e}")

    if not candidate_found:
        print("\n Loop finished. No new providers with valid phone numbers were found in this query batch.")

if __name__ == "__main__":
    print(" Welcome to your AI Maintenance Day Booking Assistant")
    print("----------------------------------------------------------")
    
    # Dynamically prompt the user via the terminal console
    user_hashtag = input("What beauty specialty hashtag should I look up on TikTok? (e.g., joburgnailtech, sandtonhairstylist): ")
    user_time = input(" When would you like to request this appointment for? (e.g., next Thursday afternoon at 2 PM): ")
    
    # Input clean up validations
    if not user_hashtag.strip() or not user_time.strip():
        print(" Inputs cannot be empty. Exiting pipeline.")
        sys.exit()
        
    # Run the automated system with your custom parameters
    run_pipeline(search_hashtag=user_hashtag, booking_time_description=user_time)
