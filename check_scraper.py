import sys
import requests
from bs4 import BeautifulSoup
from scraper import (
    make_session, 
    fetch_html, 
    extract_listing_companies, 
    parse_company_detail, 
    LISTING_URL
)

def run_check():
    session = make_session()
    print(f"Fetching listing page: {LISTING_URL}")
    try:
        html = fetch_html(session, LISTING_URL)
    except Exception as e:
        print(f"Error fetching listing page: {e}")
        sys.exit(1)

    listings = extract_listing_companies(html)
    print(f"Found {len(listings)} companies on listing page.")
    
    sample_size = min(5, len(listings))
    samples = listings[:sample_size]
    
    mismatches = []
    
    for i, item in enumerate(samples, 1):
        name_listing = item['company_name']
        url = item['profile_url']
        print(f"\n[{i}] Company: {name_listing}")
        print(f"    URL: {url}")
        
        try:
            detail_html = fetch_html(session, url)
            # In scraper.py, parse_company_detail returns a CompanyRecord object
            record = parse_company_detail(detail_html, name_listing, url)
            name_parsed = record.company_name
            
            print(f"    Listing Name: {name_listing}")
            print(f"    Parsed Name:  {name_parsed}")
            
            if name_listing.lower() != name_parsed.lower():
                mismatches.append((name_listing, name_parsed, url))
        except Exception as e:
            print(f"    Error processing profile: {e}")

    print("\n" + "="*30)
    if mismatches:
        print(f"Mismatches found ({len(mismatches)}):")
        for orig, parsed, url in mismatches:
            print(f" - Expected '{orig}' but got '{parsed}' (URL: {url})")
    else:
        print("Success: All sample parsed names match listing names.")
    print("="*30)

if __name__ == '__main__':
    run_check()
