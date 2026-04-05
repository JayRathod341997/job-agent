import warnings
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import httpx
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

from app.core.interfaces import JobScraper
from app.models.job import JobListing

RSS_URL = "https://nodesk.co/remote-jobs/index.xml"

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)


class NodeskScraper(JobScraper):
    """Scraper for nodesk.co using its RSS feed."""

    async def fetch_jobs(self) -> list[JobListing]:
        cutoff = datetime.now(tz=timezone.utc) - timedelta(days=3)
        listings: list[JobListing] = []

        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            resp = await client.get(RSS_URL, headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()

        root = ET.fromstring(resp.text)
        channel = root.find("channel")
        if channel is None:
            return listings

        for item in channel.findall("item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("guid") or item.findtext("link") or "").strip()
            description = (item.findtext("description") or "").strip()
            pubdate_str = (item.findtext("pubDate") or "").strip()

            if not title or not link:
                continue

            # Filter by date
            if pubdate_str:
                try:
                    pub_dt = parsedate_to_datetime(pubdate_str)
                    if pub_dt < cutoff:
                        continue
                except Exception:
                    pass

            # Extract company from title pattern "Role at Company"
            company = ""
            if " at " in title:
                company = title.rsplit(" at ", 1)[-1]

            listings.append(
                JobListing(
                    title=title,
                    company=company,
                    url=link,
                    posted_date=pubdate_str,
                    source_site="nodesk",
                    raw_description=description,
                )
            )

        return listings

    async def extract_details(self, url: str) -> str:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        # Grab apply link
        apply_link = soup.find("a", string=lambda s: s and "apply" in s.lower())
        apply_url = apply_link["href"] if apply_link and apply_link.get("href") else ""

        content = soup.find("article") or soup.find(class_="job-description") or soup.find("main")
        description = (
            content.get_text(separator="\n", strip=True)
            if content
            else soup.get_text(separator="\n", strip=True)[:3000]
        )

        if apply_url:
            description += f"\n\nApply URL: {apply_url}"

        return description
