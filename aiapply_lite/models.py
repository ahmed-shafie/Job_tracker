"""Shared data structures used across the app."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Job:
    """A normalized job listing from any source."""

    source: str
    external_id: str
    title: str
    company: str
    location: str
    url: str
    description: str
    tags: list[str] = field(default_factory=list)
    salary: str = ""
    posted_at: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "external_id": self.external_id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "url": self.url,
            "description": self.description,
            "tags": self.tags,
            "salary": self.salary,
            "posted_at": self.posted_at,
        }


@dataclass
class MatchResult:
    """A job scored against a CV."""

    job: Job
    score: int  # 0-100
    matched_keywords: list[str] = field(default_factory=list)
    missing_keywords: list[str] = field(default_factory=list)

    @property
    def explanation(self) -> str:
        parts: list[str] = []
        if self.matched_keywords:
            parts.append("Matches: " + ", ".join(self.matched_keywords[:10]))
        if self.missing_keywords:
            parts.append("Missing: " + ", ".join(self.missing_keywords[:10]))
        return " | ".join(parts) if parts else "No keyword overlap details."


@dataclass
class CVProfile:
    """Structured representation of a user's CV."""

    raw_text: str = ""
    name: str = ""
    title: str = ""
    summary: str = ""
    skills: list[str] = field(default_factory=list)
    years_experience: float = 0.0
    titles_held: list[str] = field(default_factory=list)
    education: list[str] = field(default_factory=list)
    email: str = ""
    phone: str = ""
    location: str = ""
    links: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "raw_text": self.raw_text,
            "name": self.name,
            "title": self.title,
            "summary": self.summary,
            "skills": self.skills,
            "years_experience": self.years_experience,
            "titles_held": self.titles_held,
            "education": self.education,
            "email": self.email,
            "phone": self.phone,
            "location": self.location,
            "links": self.links,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> CVProfile:
        return cls(
            raw_text=str(data.get("raw_text", "")),
            name=str(data.get("name", "")),
            title=str(data.get("title", "")),
            summary=str(data.get("summary", "")),
            skills=[str(s) for s in _as_list(data.get("skills"))],
            years_experience=_as_float(data.get("years_experience")),
            titles_held=[str(s) for s in _as_list(data.get("titles_held"))],
            education=[str(s) for s in _as_list(data.get("education"))],
            email=str(data.get("email", "")),
            phone=str(data.get("phone", "")),
            location=str(data.get("location", "")),
            links=[str(s) for s in _as_list(data.get("links"))],
        )


@dataclass
class CompanyReport:
    company: str
    what_they_do: str = ""
    history: str = ""
    products: str = ""
    recent_news: str = ""
    tech_stack: str = ""
    sources: list[str] = field(default_factory=list)


APPLICATION_STATUSES = ["Saved", "Applied", "Interviewing", "Offer", "Rejected"]


@dataclass
class ApplicationRecord:
    """A tracked job application with its status and generated documents."""

    job: Job
    status: str = "Saved"
    resume: str = ""
    cover_letter: str = ""
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""

    @property
    def key(self) -> str:
        return application_key(self.job.source, self.job.external_id)

    def to_dict(self) -> dict[str, object]:
        return {
            "job": self.job.to_dict(),
            "status": self.status,
            "resume": self.resume,
            "cover_letter": self.cover_letter,
            "notes": self.notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> ApplicationRecord:
        job_data = data.get("job")
        job = job_from_dict(job_data if isinstance(job_data, dict) else {})
        return cls(
            job=job,
            status=str(data.get("status", "Saved")) or "Saved",
            resume=str(data.get("resume", "")),
            cover_letter=str(data.get("cover_letter", "")),
            notes=str(data.get("notes", "")),
            created_at=str(data.get("created_at", "")),
            updated_at=str(data.get("updated_at", "")),
        )


def application_key(source: str, external_id: str) -> str:
    return f"{source}:{external_id}"


def job_from_dict(data: dict[str, object]) -> Job:
    return Job(
        source=str(data.get("source", "")),
        external_id=str(data.get("external_id", "")),
        title=str(data.get("title", "")),
        company=str(data.get("company", "")),
        location=str(data.get("location", "")),
        url=str(data.get("url", "")),
        description=str(data.get("description", "")),
        tags=[str(t) for t in _as_list(data.get("tags"))],
        salary=str(data.get("salary", "")),
        posted_at=str(data.get("posted_at", "")),
    )


def _as_list(value: object) -> list[object]:
    if isinstance(value, list):
        return value
    return []


def _as_float(value: object) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return 0.0
    return 0.0
