from abc import ABC, abstractmethod

from app.models.job import JobListing


class BaseLLM(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def summarize(self, job: JobListing) -> dict:
        """Summarize a job listing and extract structured fields.

        Returns a dict with keys: domains, summary, job_type, location,
        remote_hybrid, project_ideas, apply_url.
        """
        ...
