import io

import pandas as pd
from fastapi.responses import StreamingResponse

from app.models.job import JobSummary


def jobs_to_csv_response(jobs: list[JobSummary], filename: str = "jobs.csv") -> StreamingResponse:
    """Convert a list of JobSummary to a downloadable CSV response."""
    rows = []
    for job in jobs:
        rows.append({
            "Title": job.title,
            "Company": job.company,
            "URL": job.url,
            "Apply URL": job.apply_url,
            "Posted Date": job.posted_date,
            "Source": job.source_site,
            "Domains": "; ".join(job.domains),
            "Summary": job.summary,
            "Job Type": job.job_type,
            "Location": job.location,
            "Remote/Hybrid": job.remote_hybrid,
            "Project Ideas": "; ".join(job.project_ideas),
        })

    df = pd.DataFrame(rows)
    buffer = io.StringIO()
    df.to_csv(buffer, index=False)
    buffer.seek(0)

    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
