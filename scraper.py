from __future__ import annotations

import csv
import re
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


BASE_URL = "https://www.ambitionbox.com"
LISTING_URL = f"{BASE_URL}/list-of-companies"
PAGES_TO_SCRAPE = 5
TARGET_ROWS = 50
REQUEST_DELAY_SECONDS = 1.0
OUTPUT_PATH = Path("output") / "ambitionbox_companies.csv"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

KEY_RATING_FIELDS = [
    "job_security",
    "salary",
    "work_life_balance",
    "company_culture",
    "skill_development",
    "work_satisfaction",
    "promotions",
]


@dataclass
class CompanyRecord:
    company_name: str = ""
    profile_url: str = ""
    overall_rating: str = ""
    total_reviews: str = ""
    industry: str = ""
    company_description: str = ""
    job_security: str = ""
    salary: str = ""
    work_life_balance: str = ""
    company_culture: str = ""
    skill_development: str = ""
    work_satisfaction: str = ""
    promotions: str = ""


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)
    return session


def fetch_html(session: requests.Session, url: str, retries: int = 3) -> str:
    last_error: Optional[Exception] = None
    for attempt in range(retries):
        try:
            response = session.get(url, timeout=30)
            response.raise_for_status()
            response.encoding = response.apparent_encoding or response.encoding
            return response.text
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt + 1 < retries:
                time.sleep(2 + attempt)
    raise RuntimeError(f"Failed to fetch {url}") from last_error


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def safe_join(base_url: str, href: str) -> str:
    return urljoin(base_url, href)


def unique_company_key(url: str) -> str:
    parsed = urlparse(url)
    return parsed.path.rstrip("/").lower()


def extract_listing_companies(html: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    companies: list[dict[str, str]] = []

    for card in soup.select('div[itemprop="itemListElement"][class*="companyCardWrapper"]'):
        meta_name = card.select_one('meta[itemprop="name"]')
        name_tag = card.select_one("a.companyCardWrapper__companyName h2") or card.select_one(
            "h2.companyCardWrapper__companyName"
        )
        url_tag = card.select_one('meta[itemprop="url"]')
        if not name_tag or not url_tag:
            continue

        company_name = ""
        if meta_name and meta_name.get("content"):
            company_name = normalize_text(meta_name["content"])
        if not company_name:
            company_name = normalize_text(name_tag.get_text(" "))
        profile_url = safe_join(BASE_URL, url_tag.get("content", ""))
        if not company_name or not profile_url:
            continue

        companies.append({"company_name": company_name, "profile_url": profile_url})

    return companies


def parse_overall_rating_and_reviews(text: str) -> tuple[str, str]:
    patterns = [
        r"(\d+(?:\.\d+)?)\s*/\s*5\s*based on\s*([\dkKmMlL.]+)\s*reviews",
        r"(\d+(?:\.\d+)?)\s*based on\s*([\dkKmMlL.]+)\s*reviews",
    ]
    lowered = text.lower()
    for pattern in patterns:
        match = re.search(pattern, lowered, flags=re.IGNORECASE)
        if match:
            return match.group(1), match.group(2)
    return "", ""


def parse_rating_from_section(section_text: str, label: str) -> str:
    pattern = rf"{re.escape(label)}\s*(?:\n|\r|\s)*([0-5](?:\.\d+)?)"
    match = re.search(pattern, section_text, flags=re.IGNORECASE)
    return match.group(1) if match else ""


def extract_key_ratings(text: str) -> dict[str, str]:
    ratings: dict[str, str] = {field: "" for field in KEY_RATING_FIELDS}
    section_match = re.search(
        r"Category Ratings(.*?)(?:Work Policy at|Financial Snapshot|Reviews|Top mentions|$)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    section_text = section_match.group(1) if section_match else text

    label_map = {
        "job security": "job_security",
        "salary": "salary",
        "work-life balance": "work_life_balance",
        "company culture": "company_culture",
        "skill development": "skill_development",
        "work satisfaction": "work_satisfaction",
        "promotions": "promotions",
    }

    for label, key in label_map.items():
        ratings[key] = parse_rating_from_section(section_text, label)

    return ratings


def extract_description_and_industry(text: str) -> tuple[str, str]:
    description = ""
    industry = ""

    summary_match = re.search(r"Company Summary\s*(.+?)\s*Overall Rating", text, re.IGNORECASE | re.DOTALL)
    if summary_match:
        description = normalize_text(summary_match.group(1))

    if not description:
        about_match = re.search(
            r"About\s+[A-Z0-9 &().,'/-]+\s*(.+?)\s*(?:Founded in|Vision:|TCS Ratings|Rating|$)",
            text,
            re.IGNORECASE | re.DOTALL,
        )
        if about_match:
            description = normalize_text(about_match.group(1))

    industry_match = re.search(r"Primary Industry\s*(.+?)\s*Other Industries", text, re.IGNORECASE | re.DOTALL)
    if industry_match:
        industry = normalize_text(industry_match.group(1))
    else:
        alt_match = re.search(
            r"([A-Z][A-Za-z &/()-]+(?:\s*[|,]\s*[A-Z][A-Za-z &/()-]+)*)\s*\|\s*(?:Bengaluru|Mumbai|Hyderabad|Chennai|Pune|Kolkata)",
            text,
        )
        if alt_match:
            industry = normalize_text(alt_match.group(1))

    return description, industry


def parse_company_detail(html: str, fallback_name: str, profile_url: str) -> CompanyRecord:
    soup = BeautifulSoup(html, "html.parser")
    text = normalize_text(soup.get_text(" "))

    company_name = normalize_text(fallback_name)
    if not company_name:
        meta_name = soup.select_one('meta[itemprop="name"]')
        if meta_name and meta_name.get("content"):
            company_name = normalize_text(meta_name["content"])

    if not company_name:
        title = soup.find("title")
        if title and title.text:
            company_name = normalize_text(title.text.split("|")[0])

    overall_rating, total_reviews = parse_overall_rating_and_reviews(text)
    description, industry = extract_description_and_industry(text)
    ratings = extract_key_ratings(text)

    return CompanyRecord(
        company_name=company_name,
        profile_url=profile_url,
        overall_rating=overall_rating,
        total_reviews=total_reviews,
        industry=industry,
        company_description=description,
        **ratings,
    )


def collect_companies(session: requests.Session, pages_to_scrape: int, target_rows: int) -> list[dict[str, str]]:
    seen: set[str] = set()
    companies: list[dict[str, str]] = []

    for page_number in range(1, pages_to_scrape + 1):
        page_url = LISTING_URL if page_number == 1 else f"{LISTING_URL}?page={page_number}"
        html = fetch_html(session, page_url)
        page_companies = extract_listing_companies(html)

        for company in page_companies:
            key = unique_company_key(company["profile_url"])
            if key in seen:
                continue
            seen.add(key)
            companies.append(company)
            if len(companies) >= target_rows:
                return companies

        time.sleep(REQUEST_DELAY_SECONDS)

    return companies


def build_csv_rows(session: requests.Session, companies: Iterable[dict[str, str]]) -> list[CompanyRecord]:
    rows: list[CompanyRecord] = []
    for index, company in enumerate(companies, start=1):
        html = fetch_html(session, company["profile_url"])
        record = parse_company_detail(html, company["company_name"], company["profile_url"])
        rows.append(record)
        print(f"[{index}] Scraped {record.company_name}")
        time.sleep(REQUEST_DELAY_SECONDS)
    return rows


def write_csv(rows: Iterable[CompanyRecord], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as file_handle:
        writer = csv.DictWriter(file_handle, fieldnames=list(asdict(CompanyRecord()).keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def main() -> None:
    session = make_session()
    companies = collect_companies(session, PAGES_TO_SCRAPE, TARGET_ROWS)
    rows = build_csv_rows(session, companies)
    write_csv(rows, OUTPUT_PATH)
    print(f"Saved {len(rows)} rows to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
