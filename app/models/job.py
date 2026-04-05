from datetime import datetime
from pydantic import BaseModel, Field


class JobListing(BaseModel):
    title: str
    company: str = ""
    url: str
    posted_date: str = ""
    source_site: str
    raw_description: str = ""


class JobSummary(BaseModel):
    title: str
    company: str = ""
    url: str
    posted_date: str = ""
    source_site: str
    apply_url: str = ""
    domains: list[str] = Field(default_factory=list)
    summary: str = ""
    job_type: str = ""
    location: str = ""
    remote_hybrid: str = ""
    project_ideas: list[str] = Field(default_factory=list)


class ScrapeResponse(BaseModel):
    jobs: list[JobSummary]
    count: int
    timestamp: datetime = Field(default_factory=datetime.now)
    source: str
