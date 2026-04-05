import asyncio
import logging
from abc import ABC, abstractmethod

from app.models.job import JobListing, JobSummary

logger = logging.getLogger(__name__)

# Delay between LLM calls to avoid Groq rate limits (tokens per minute)
LLM_CALL_DELAY = 2.0


class JobScraper(ABC):
    """Abstract base class for all job site scrapers."""

    def __init__(self, llm=None, deduplicator=None):
        self.llm = llm
        self.deduplicator = deduplicator

    @abstractmethod
    async def fetch_jobs(self) -> list[JobListing]:
        """Fetch job listings from the site."""
        ...

    @abstractmethod
    async def extract_details(self, url: str) -> str:
        """Extract the full job description from a job page."""
        ...

    async def process(self) -> list[JobSummary]:
        """Orchestrate: fetch -> deduplicate -> extract details -> summarize."""
        listings = await self.fetch_jobs()

        summaries: list[JobSummary] = []
        for i, job in enumerate(listings):
            try:
                if self.deduplicator and self.deduplicator.is_duplicate(job):
                    logger.debug("Skipping duplicate: %s", job.title)
                    continue

                if not job.raw_description:
                    try:
                        job.raw_description = await self.extract_details(job.url)
                    except Exception as exc:
                        logger.warning("extract_details failed for %s: %s", job.url, exc)

                if self.llm:
                    # Delay between calls (skip delay on first job)
                    if i > 0:
                        await asyncio.sleep(LLM_CALL_DELAY)
                    try:
                        llm_result = await self.llm.summarize(job)
                    except Exception as exc:
                        logger.warning("LLM summarize failed for %s: %s", job.title, exc)
                        llm_result = {}

                    summary = JobSummary(
                        title=job.title,
                        company=job.company,
                        url=job.url,
                        posted_date=job.posted_date,
                        source_site=job.source_site,
                        apply_url=llm_result.get("apply_url", job.url),
                        domains=llm_result.get("domains", []),
                        summary=llm_result.get("summary", ""),
                        job_type=llm_result.get("job_type", ""),
                        location=llm_result.get("location", ""),
                        remote_hybrid=llm_result.get("remote_hybrid", ""),
                        project_ideas=llm_result.get("project_ideas", []),
                    )
                else:
                    summary = JobSummary(
                        title=job.title,
                        company=job.company,
                        url=job.url,
                        posted_date=job.posted_date,
                        source_site=job.source_site,
                        apply_url=job.url,
                    )

                if self.deduplicator:
                    self.deduplicator.mark_seen(job)

                summaries.append(summary)
            except Exception as exc:
                logger.warning("Skipping job %s due to unexpected error: %s", getattr(job, "title", "?"), exc)

        return summaries
