"""Turn raw CV text into a structured :class:`CVProfile`.

Uses the local LLM when available for rich fields (name, summary, titles) and
always falls back to deterministic keyword extraction so the app degrades
gracefully without a model.
"""

from __future__ import annotations

import io
import re

import pdfplumber

from aiapply_lite.core import keywords
from aiapply_lite.core.llm import LLMError, OllamaClient, get_client
from aiapply_lite.models import CVProfile


class CVParseError(Exception):
    """Raised when a CV file cannot be read."""


_CV_SYSTEM = (
    "You are a resume parser. Extract structured fields from the CV text. "
    "Return JSON with keys: name, title, summary, skills (array of strings), "
    "years_experience (number), titles_held (array), education (array), "
    "email (string), phone (string), location (string)."
)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")
_URL_RE = re.compile(r"(?:https?://|www\.)[^\s,;]+", re.IGNORECASE)


def extract_text_from_file(data: bytes, filename: str) -> str:
    """Extract plain text from an uploaded CV file (PDF or plain text)."""
    name = filename.lower()
    if name.endswith(".pdf"):
        return _extract_pdf_text(data)
    return data.decode("utf-8", errors="ignore")


def _extract_pdf_text(data: bytes) -> str:
    try:
        pages: list[str] = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                pages.append(page.extract_text() or "")
        return "\n".join(pages).strip()
    except Exception as exc:  # noqa: BLE001 - surface any PDF read failure to the UI
        raise CVParseError(f"Could not read PDF: {exc}") from exc


def parse_cv(text: str, client: OllamaClient | None = None) -> CVProfile:
    text = text.strip()
    profile = CVProfile(raw_text=text)
    profile.skills = keywords.extract_skills(text)
    profile.years_experience = _guess_years(text)
    _extract_contacts(text, profile)

    client = client or get_client()
    try:
        if client.available():
            _enrich_with_llm(text, profile, client)
    except LLMError:
        pass
    return profile


def _extract_contacts(text: str, profile: CVProfile) -> None:
    """Deterministic contact extraction (email, phone, links) via regex."""
    email = _EMAIL_RE.search(text)
    if email:
        profile.email = email.group(0)
    phone = _PHONE_RE.search(text)
    if phone:
        profile.phone = phone.group(0).strip()
    seen: set[str] = set()
    links: list[str] = []
    for match in _URL_RE.finditer(text):
        url = match.group(0).rstrip(".,);")
        if url.lower() not in seen:
            seen.add(url.lower())
            links.append(url)
    profile.links = links


def _enrich_with_llm(text: str, profile: CVProfile, client: OllamaClient) -> None:
    prompt = f"CV TEXT:\n{text[:6000]}"
    data = client.complete_json(prompt, system=_CV_SYSTEM)
    if not data:
        return
    profile.name = str(data.get("name", profile.name) or profile.name)
    profile.title = str(data.get("title", profile.title) or profile.title)
    profile.summary = str(data.get("summary", profile.summary) or profile.summary)
    profile.location = str(data.get("location", profile.location) or profile.location)
    if not profile.email:
        profile.email = str(data.get("email", "") or "")
    if not profile.phone:
        profile.phone = str(data.get("phone", "") or "")

    llm_skills = data.get("skills")
    if isinstance(llm_skills, list):
        merged = set(profile.skills) | {str(s).lower() for s in llm_skills}
        profile.skills = sorted(merged)

    titles = data.get("titles_held")
    if isinstance(titles, list):
        profile.titles_held = [str(t) for t in titles]

    education = data.get("education")
    if isinstance(education, list):
        profile.education = [str(e) for e in education]

    years = data.get("years_experience")
    if isinstance(years, (int, float)) and years > 0:
        profile.years_experience = float(years)


def _guess_years(text: str) -> float:
    match = re.search(r"(\d+)\+?\s*years?\s+(?:of\s+)?experience", text, re.IGNORECASE)
    if match:
        return float(match.group(1))
    return 0.0
