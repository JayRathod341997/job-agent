import logging

from groq import RateLimitError

from app.models.job import JobListing
from app.services.llm.base import BaseLLM
from app.services.llm.groq_provider import _FALLBACK, GroqProvider
from app.services.llm.gemini_provider import GeminiProvider

logger = logging.getLogger(__name__)


class FallbackLLM(BaseLLM):
    """Tries Groq first; on rate-limit falls back to Gemini once; on any
    further failure logs and returns empty fallback so scraping continues."""

    def __init__(self):
        self._groq = GroqProvider()
        self._gemini: GeminiProvider | None = None  # lazy-init only if needed

    def _get_gemini(self) -> GeminiProvider:
        if self._gemini is None:
            self._gemini = GeminiProvider()
        return self._gemini

    async def summarize(self, job: JobListing) -> dict:
        try:
            return await self._groq.summarize(job)
        except RateLimitError as exc:
            logger.warning(
                "Groq rate limit hit for '%s', falling back to Gemini. Error: %s",
                job.title,
                exc,
            )

        try:
            return await self._get_gemini().summarize(job)
        except Exception as exc:
            logger.error(
                "Gemini fallback also failed for '%s', skipping LLM summary. Error: %s",
                job.title,
                exc,
            )
            return {**_FALLBACK, "summary": "LLM unavailable — skipped."}
