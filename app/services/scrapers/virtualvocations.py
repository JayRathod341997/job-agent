import html as html_module
import re
import xml.etree.ElementTree as ET

import httpx

from app.core.interfaces import JobScraper
from app.models.job import JobListing

API_URL = "https://www.virtualvocations.com/api/jobs"
DEFAULT_QUERY = "ai engineer"


class VirtualVocationsScraper(JobScraper):
    """Scraper for virtualvocations.com using its XML API."""

    def __init__(self, query: str = DEFAULT_QUERY, **kwargs):
        super().__init__(**kwargs)
        self.query = query

    async def fetch_jobs(self) -> list[JobListing]:
        listings: list[JobListing] = []
        params = {"s": self.query, "p": "1"}

        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            resp = await client.get(
                API_URL,
                params=params,
                headers={"User-Agent": "Mozilla/5.0"},
            )
            resp.raise_for_status()

        root = ET.fromstring(resp.text)
        channel = root.find("channel")
        if channel is None:
            return listings

        for item in channel.findall("item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            description = (item.findtext("description") or "").strip()
            pubdate_str = (item.findtext("pubDate") or "").strip()

            if not title or not link:
                continue

            # Decode HTML entities in description
            description = html_module.unescape(re.sub(r"<[^>]+>", " ", description)).strip()

            # VirtualVocations titles often don't include company — extract from description if possible
            company = ""
            company_match = re.search(r"^(.*?) is looking for", description)
            if company_match:
                company = company_match.group(1).strip()

            listings.append(
                JobListing(
                    title=title,
                    company=company,
                    url=link,
                    posted_date=pubdate_str,
                    source_site="virtualvocations",
                    raw_description=description,
                )
            )

        return listings

    async def extract_details(self, url: str) -> str:
        # raw_description is already set from the RSS feed in fetch_jobs
        # Only fetch the page if we need richer details
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()

        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "html.parser")

        content = (
            soup.find(id="job-description")
            or soup.find(class_=lambda c: c and "description" in str(c).lower())
            or soup.find("article")
            or soup.find("main")
        )
        description = (
            content.get_text(separator="\n", strip=True)
            if content
            else soup.get_text(separator="\n", strip=True)[:3000]
        )
        return description
