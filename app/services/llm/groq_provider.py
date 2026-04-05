import asyncio
import json
import os

from dotenv import load_dotenv
from groq import AsyncGroq, RateLimitError

from app.models.job import JobListing
from app.services.llm.base import BaseLLM

load_dotenv(override=True)

SUMMARIZE_PROMPT = """\
You are a job listing analyst. Given the following job listing, extract and return a JSON object with these fields:

- "domains": list of relevant technical/business domains (e.g., ["Machine Learning", "Cloud Infrastructure"])
- "summary": a concise 2-3 sentence summary of the role
- "job_type": one of "Full-time", "Part-time", "Contract", "Freelance", "Internship", or "Unknown"
- "location": the location mentioned, or "Not specified"
- "remote_hybrid": one of "Remote", "Hybrid", "On-site", or "Not specified"
- "project_ideas": list of 2-3 portfolio project ideas that would be relevant for this role
- "apply_url": the application URL if found in the description, otherwise empty string

Return ONLY valid JSON, no markdown, no explanation.

Job Title: {title}
Company: {company}
Source: {source_site}
Description:
{description}
"""

_FALLBACK: dict = {
    "domains": [],
    "summary": "",
    "job_type": "Unknown",
    "location": "Not specified",
    "remote_hybrid": "Not specified",
    "project_ideas": [],
    "apply_url": "",
}


class GroqProvider(BaseLLM):
    def __init__(self, model: str | None = None):
        self.client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    async def summarize(self, job: JobListing) -> dict:
        prompt = SUMMARIZE_PROMPT.format(
            title=job.title,
            company=job.company,
            source_site=job.source_site,
            description=job.raw_description[:4000],
        )

        for attempt in range(3):
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=1024,
                )
                break
            except RateLimitError:
                if attempt < 2:
                    await asyncio.sleep(5 * (attempt + 1))
                else:
                    raise  # exhausted retries — let caller fall back to Gemini
        else:
            raise RateLimitError  # should never reach, but satisfies type checker

        content = (response.choices[0].message.content or "{}").strip()
        # Strip markdown code fences if present
        if content.startswith("```"):
            content = content.split("\n", 1)[-1]
            content = content.rsplit("```", 1)[0].strip()
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return {**_FALLBACK, "summary": content[:500]}
