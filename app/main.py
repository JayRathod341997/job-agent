import asyncio
from datetime import datetime
from enum import Enum

from fastapi import FastAPI, HTTPException, Query

from app.models.job import JobSummary, ScrapeResponse
from app.services.deduplicator import Deduplicator
from app.services.llm.fallback_provider import FallbackLLM
from app.services.scrapers.justremote import JustRemoteScraper
from app.services.scrapers.nodesk import NodeskScraper
from app.services.scrapers.virtualvocations import VirtualVocationsScraper
from app.utils.csv_exporter import jobs_to_csv_response

app = FastAPI(
    title="Remote Job Agent",
    description="Scrape and summarize remote job listings from multiple sites",
    version="0.1.0",
)


class SiteName(str, Enum):
    nodesk = "nodesk"
    virtualvocations = "virtualvocations"
    justremote = "justremote"


def _get_scraper(site: SiteName, llm, deduplicator):
    scrapers = {
        SiteName.nodesk: NodeskScraper,
        SiteName.virtualvocations: VirtualVocationsScraper,
        SiteName.justremote: JustRemoteScraper,
    }
    return scrapers[site](llm=llm, deduplicator=deduplicator)


@app.get("/scrape/{site}")
async def scrape_site(
    site: SiteName,
    format: str = Query("csv", enum=["csv", "json"]),
):
    """Scrape job listings from a specific site."""
    llm = FallbackLLM()
    deduplicator = Deduplicator()

    scraper = _get_scraper(site, llm, deduplicator)

    try:
        jobs = await scraper.process()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scraping failed: {e}")

    if format == "csv":
        return jobs_to_csv_response(jobs, filename=f"{site.value}_jobs.csv")

    return ScrapeResponse(
        jobs=jobs,
        count=len(jobs),
        timestamp=datetime.now(),
        source=site.value,
    )


@app.get("/scrape-all")
async def scrape_all(
    format: str = Query("csv", enum=["csv", "json"]),
):
    """Scrape job listings from all supported sites in parallel."""
    llm = FallbackLLM()
    deduplicator = Deduplicator()

    scrapers = [
        _get_scraper(site, llm, deduplicator)
        for site in SiteName
    ]

    results = await asyncio.gather(
        *[s.process() for s in scrapers],
        return_exceptions=True,
    )

    all_jobs: list[JobSummary] = []
    errors: list[str] = []
    for site, result in zip(SiteName, results):
        if isinstance(result, Exception):
            errors.append(f"{site.value}: {result}")
        else:
            all_jobs.extend(result)

    if format == "csv":
        return jobs_to_csv_response(all_jobs, filename="all_jobs.csv")

    return {
        "response": ScrapeResponse(
            jobs=all_jobs,
            count=len(all_jobs),
            timestamp=datetime.now(),
            source="all",
        ),
        "errors": errors if errors else None,
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
