import json
import os

import google.generativeai as genai
from dotenv import load_dotenv

from app.models.job import JobListing
from app.services.llm.base import BaseLLM
from app.services.llm.groq_provider import SUMMARIZE_PROMPT, _FALLBACK

load_dotenv(override=True)


class GeminiProvider(BaseLLM):
    def __init__(self, model: str | None = None):
        genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
        self.model = genai.GenerativeModel(
            model or os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
        )

    async def summarize(self, job: JobListing) -> dict:
        prompt = SUMMARIZE_PROMPT.format(
            title=job.title,
            company=job.company,
            source_site=job.source_site,
            description=job.raw_description[:4000],
        )

        response = self.model.generate_content(prompt)
        content = (response.text or "{}").strip()

        if content.startswith("```"):
            content = content.split("\n", 1)[-1]
            content = content.rsplit("```", 1)[0].strip()

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return {**_FALLBACK, "summary": content[:500]}
