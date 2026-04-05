import hashlib
import json
from pathlib import Path

from app.models.job import JobListing

DEFAULT_STORE_PATH = Path("data/seen_jobs.json")


class Deduplicator:
    """Hash-based job deduplication using a local JSON file."""

    def __init__(self, store_path: Path = DEFAULT_STORE_PATH):
        self.store_path = store_path
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self._seen: set[str] = self._load()

    def _load(self) -> set[str]:
        if self.store_path.exists():
            data = json.loads(self.store_path.read_text())
            return set(data)
        return set()

    def _save(self) -> None:
        self.store_path.write_text(json.dumps(sorted(self._seen)))

    @staticmethod
    def _hash(job: JobListing) -> str:
        key = f"{job.title}|{job.company}|{job.url}".lower()
        return hashlib.sha256(key.encode()).hexdigest()

    def is_duplicate(self, job: JobListing) -> bool:
        return self._hash(job) in self._seen

    def mark_seen(self, job: JobListing) -> None:
        self._seen.add(self._hash(job))
        self._save()

    def clear(self) -> None:
        self._seen.clear()
        self._save()
