import re

import httpx
from bs4 import BeautifulSoup

from app.core.interfaces import JobScraper
from app.models.job import JobListing

BASE_URL = "https://justremote.co/remote-jobs"
JOB_LINK_PATTERN = re.compile(r"^remote-\w+-jobs/.+")


class JustRemoteScraper(JobScraper):
    """Scraper for justremote.co job listings."""

    async def fetch_jobs(self) -> list[JobListing]:
        listings: list[JobListing] = []

        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            resp = await client.get(BASE_URL, headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        seen_urls: set[str] = set()
        for a in soup.find_all("a", href=JOB_LINK_PATTERN):
            href = a["href"]
            full_url = f"https://justremote.co/{href}"

            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            # Title is in h3[class*=JobTitle], company in div[class*=JobItemCompany]
            title_el = a.find(lambda t: t.name == "h3" and t.get("class") and any("JobTitle" in c for c in t.get("class", [])))
            company_el = a.find(lambda t: t.name == "div" and t.get("class") and any("JobItemCompany" in c for c in t.get("class", [])))

            title = title_el.get_text(strip=True) if title_el else a.get_text(strip=True)
            company = company_el.get_text(strip=True) if company_el else ""

            # Date is in sibling div[class*=JobItemDate]
            card = a.find_parent("div", class_=lambda c: c and any("JobItemInnerWrap" in x for x in (c or [])))
            date_el = card.find("div", class_=lambda c: c and any("JobItemDate" in x for x in (c or []))) if card else None
            posted_date = date_el.get_text(strip=True) if date_el else ""

            if not title:
                continue

            listings.append(
                JobListing(
                    title=title,
                    company=company,
                    url=full_url,
                    posted_date=posted_date,
                    source_site="justremote",
                )
            )

        return listings

    async def extract_details(self, url: str) -> str:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        content = (
            soup.find("div", class_=lambda c: c and any("description" in x.lower() for x in (c or [])))
            or soup.find("article")
            or soup.find("main")
        )
        description = (
            content.get_text(separator="\n", strip=True)
            if content
            else soup.get_text(separator="\n", strip=True)[:3000]
        )
        return description
