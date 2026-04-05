# Remote Job Agent

A FastAPI service that scrapes remote job listings from multiple job boards, summarizes them using Groq LLM, deduplicates results, and exports structured data as CSV or JSON.

## Supported Job Sites

| Site | URL | Details |
|------|-----|---------|
| **NodeSK** | nodesk.co | Filters jobs posted within the last 3 days; extracts "Apply" links from nested pages |
| **VirtualVocations** | virtualvocations.com | Searches for "AI engineer" roles by default; extracts posting dates and metadata |
| **JustRemote** | justremote.co | Processes both featured and regular listed jobs |

## Tech Stack

- **Python 3.13+** with `uv` package manager
- **FastAPI** + **Uvicorn** — async API server
- **httpx** + **BeautifulSoup4** — HTTP requests and HTML parsing
- **Groq SDK** — LLM-powered job summarization
- **Pandas** — CSV generation
- **Pydantic** — data validation and serialization
- **python-dotenv** — environment variable management

## Project Structure

```
job-agent/
├── app/
│   ├── main.py                          # FastAPI app, endpoints
│   ├── core/
│   │   └── interfaces.py                # JobScraper abstract base class
│   ├── models/
│   │   └── job.py                       # Pydantic models (JobListing, JobSummary, ScrapeResponse)
│   ├── services/
│   │   ├── deduplicator.py              # Hash-based job deduplication
│   │   ├── scrapers/
│   │   │   ├── nodesk.py                # NodeSK scraper
│   │   │   ├── virtualvocations.py      # VirtualVocations scraper
│   │   │   └── justremote.py            # JustRemote scraper
│   │   └── llm/
│   │       ├── base.py                  # BaseLLM abstract interface
│   │       └── groq_provider.py         # Groq LLM implementation
│   └── utils/
│       └── csv_exporter.py              # CSV StreamingResponse helper
├── data/
│   └── seen_jobs.json                   # Auto-generated deduplication store
├── main.py                              # Entry point (launches Uvicorn)
├── .env                                 # Your API keys (not committed)
├── .env.example                         # Template for required env vars
├── pyproject.toml                       # Project config and dependencies
└── uv.lock                              # Locked dependency versions
```

## Prerequisites

- **Python 3.13** or higher
- **uv** package manager — [install guide](https://docs.astral.sh/uv/getting-started/installation/)
- **Groq API key** — get one free at [console.groq.com](https://console.groq.com/)

## Setup

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd job-agent
```

### 2. Install dependencies

```bash
uv sync
```

This reads `pyproject.toml` and installs all dependencies into the `.venv` virtual environment.

### 3. Configure environment variables

Copy the example env file and add your API key:

```bash
cp .env.example .env
```

Then edit `.env`:

```env
GROQ_API_KEY=gsk_your_actual_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GROQ_API_KEY` | Yes | — | Your Groq API key for LLM summarization |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Groq model to use (alternatives: `mixtral-8x7b-32768`, `llama-3.1-8b-instant`) |

### 4. Run the server

```bash
python main.py
```

Or directly with Uvicorn:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`.

## API Endpoints

### `GET /scrape/{site}`

Scrape job listings from a specific site.

**Path parameters:**
- `site` — one of: `nodesk`, `virtualvocations`, `justremote`

**Query parameters:**
- `format` — `csv` (default) or `json`

**Examples:**

```bash
# Get NodeSK jobs as CSV (downloads file)
curl http://localhost:8000/scrape/nodesk

# Get JustRemote jobs as JSON
curl http://localhost:8000/scrape/justremote?format=json
```

### `GET /scrape-all`

Scrape all three sites in parallel.

**Query parameters:**
- `format` — `csv` (default) or `json`

**Examples:**

```bash
# Get all jobs as CSV
curl http://localhost:8000/scrape-all

# Get all jobs as JSON
curl http://localhost:8000/scrape-all?format=json
```

### `GET /health`

Health check endpoint.

```bash
curl http://localhost:8000/health
# {"status": "ok"}
```

### Interactive API Docs

FastAPI provides auto-generated documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## CSV Output Columns

The CSV export includes these columns:

| Column | Description |
|--------|-------------|
| Title | Job title |
| Company | Company name |
| URL | Original listing URL |
| Apply URL | Direct application link (if found) |
| Posted Date | When the job was posted |
| Source | Which site the job came from |
| Domains | Technical/business domains (e.g., "Machine Learning; Cloud Infrastructure") |
| Summary | 2-3 sentence LLM-generated summary |
| Job Type | Full-time, Part-time, Contract, Freelance, or Internship |
| Location | Job location |
| Remote/Hybrid | Remote, Hybrid, On-site, or Not specified |
| Project Ideas | Relevant portfolio project ideas for the role |

## JSON Response Format

When using `?format=json`, the response follows this structure:

```json
{
  "jobs": [
    {
      "title": "Senior AI Engineer",
      "company": "Acme Corp",
      "url": "https://example.com/job/123",
      "apply_url": "https://example.com/apply/123",
      "posted_date": "2026-04-02",
      "source_site": "nodesk",
      "domains": ["Machine Learning", "NLP"],
      "summary": "Senior role focused on building production ML pipelines...",
      "job_type": "Full-time",
      "location": "US Remote",
      "remote_hybrid": "Remote",
      "project_ideas": ["Build a RAG pipeline", "Fine-tune an LLM"]
    }
  ],
  "count": 1,
  "timestamp": "2026-04-04T12:00:00",
  "source": "nodesk"
}
```

## Deduplication

The service tracks previously seen jobs using a SHA-256 hash of `title + company + url`. Hashes are stored in `data/seen_jobs.json`, which is auto-created on first run.

- Jobs seen in previous scrapes are automatically skipped
- To reset the dedup store, delete `data/seen_jobs.json` or call `Deduplicator.clear()`

## How It Works

1. **Fetch** — Each scraper sends an HTTP request to its target site and parses the HTML with BeautifulSoup to extract job listing cards
2. **Deduplicate** — Each job is hashed and checked against previously seen entries
3. **Extract Details** — For new jobs, the scraper visits the individual job page to get the full description and apply link
4. **Summarize** — The raw description is sent to the Groq LLM, which returns structured fields (domains, summary, job type, location, remote/hybrid status, and project ideas)
5. **Export** — Results are returned as a downloadable CSV file or JSON response

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `GROQ_API_KEY not set` | Make sure `.env` exists in the project root with a valid key |
| `ModuleNotFoundError` | Run `uv sync` to install dependencies |
| Scraper returns empty results | The target site HTML structure may have changed; check scraper selectors |
| Timeout errors | Increase the timeout in the scraper's `httpx.AsyncClient(timeout=...)` |
| Rate limiting from job sites | Add delays between requests or reduce scrape frequency |
