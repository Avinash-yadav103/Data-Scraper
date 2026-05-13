# Data Scraping Intern Assignment

This submission includes:

- `scraper.py` - Python scraper for AmbitionBox company listings and profile pages
- `output/ambitionbox_companies.csv` - generated CSV with 50 company rows
- `ui/index.html` and `ui/styles.css` - a lightweight front-end demo of the assignment workflow
- `submission_template.md` - short submission note you can paste into a portal or email

## Approach

The scraper uses `requests` and `BeautifulSoup` only.

1. It loads the first 5 AmbitionBox company listing pages.
2. It extracts company names and profile URLs from the listing cards.
3. It visits each company overview page.
4. It parses the company name, overall rating, total reviews, industry, description, and key ratings.
5. It writes clean, column-stable CSV output.

The scraper adds a delay between requests and falls back to empty strings when a field is missing or inconsistent.

## Files

- [scraper.py](scraper.py)
- [requirements.txt](requirements.txt)
- [submission_template.md](submission_template.md)
- [ui/index.html](ui/index.html)
- [ui/styles.css](ui/styles.css)
- [output/ambitionbox_companies.csv](output/ambitionbox_companies.csv)

## How to Run

```bash
pip install -r requirements.txt
python scraper.py
```

The CSV will be written to `output/ambitionbox_companies.csv`.

## Notes

- The script is designed to stop at 50 unique companies.
- Company detail extraction uses server-rendered text from AmbitionBox overview pages.
- If AmbitionBox changes its markup, the parser may need selector updates.
