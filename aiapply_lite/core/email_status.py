"""Infer application-status changes from job-related emails.

Provider-agnostic: given an email's sender/subject/body and the set of tracked
applications, decide which application (if any) an email refers to and what
status it implies (Applied / Interviewing / Offer / Rejected). Pure functions so
they can be unit-tested without any mailbox access.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from aiapply_lite.models import ApplicationRecord

# Status detection is keyword/phrase based. Order matters: an email can mention
# an "interview" while still being a rejection ("after your interview,
# unfortunately..."), so higher-priority verdicts are checked first.
_OFFER_PHRASES = (
    "pleased to offer",
    "offer letter",
    "we are offering",
    "extend an offer",
    "job offer",
    "offer of employment",
)
_REJECTED_PHRASES = (
    "we regret to inform",
    "unfortunately",
    "not moving forward",
    "will not be moving forward",
    "decided not to proceed",
    "decided to move forward with other",
    "other candidates",
    "position has been filled",
    "no longer under consideration",
    "not to proceed with your application",
    "we won't be progressing",
    "not be progressing",
    "wish you the best in your",
)
_INTERVIEW_PHRASES = (
    "interview",
    "phone screen",
    "technical screen",
    "schedule a call",
    "schedule a time",
    "book a time",
    "your availability",
    "are you available",
    "next steps",
    "meet with the team",
    "hiring team would like to",
    "we'd like to speak",
    "invite you to",
    "video call",
)
_APPLIED_PHRASES = (
    "application received",
    "we have received your application",
    "received your application",
    "thank you for applying",
    "thanks for applying",
    "thank you for your application",
    "successfully submitted",
    "application has been submitted",
    "thanks for your interest",
    "we've received your application",
)

# Rank used to decide whether a detected status is "newer" than the current one.
_STATUS_RANK = {
    "Saved": 0,
    "Applied": 1,
    "Interviewing": 2,
    "Offer": 3,
    "Rejected": 3,
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_GENERIC_COMPANY_TOKENS = {
    "inc",
    "llc",
    "ltd",
    "gmbh",
    "corp",
    "co",
    "company",
    "group",
    "the",
    "and",
    "data",
    "tech",
    "labs",
    "solutions",
    "systems",
    "ai",
}


@dataclass
class EmailMessage:
    """A minimal, provider-agnostic representation of an email."""

    sender: str = ""
    subject: str = ""
    body: str = ""
    date: str = ""

    @property
    def haystack(self) -> str:
        return f"{self.subject}\n{self.body}".lower()


@dataclass
class StatusSignal:
    """A detected status change for one tracked application."""

    key: str
    company: str
    title: str
    old_status: str
    new_status: str
    subject: str
    date: str
    matched_phrase: str


def detect_status(message: EmailMessage) -> tuple[str, str] | None:
    """Return (status, matched_phrase) implied by an email, or None.

    Checked in priority order: Offer > Rejected > Interviewing > Applied.
    """
    text = message.haystack
    for status, phrases in (
        ("Offer", _OFFER_PHRASES),
        ("Rejected", _REJECTED_PHRASES),
        ("Interviewing", _INTERVIEW_PHRASES),
        ("Applied", _APPLIED_PHRASES),
    ):
        for phrase in phrases:
            if phrase in text:
                return status, phrase
    return None


def _company_tokens(company: str) -> set[str]:
    tokens = {t for t in _TOKEN_RE.findall(company.lower()) if len(t) > 2}
    return tokens - _GENERIC_COMPANY_TOKENS


def match_record(message: EmailMessage, records: list[ApplicationRecord]) -> ApplicationRecord | None:
    """Best tracked application an email refers to, matched by company name.

    A record matches when a distinctive token of its company name appears in the
    email's sender, subject, or body. The record with the most token hits wins;
    ties are broken by longest matched token (more specific).
    """
    sender = message.sender.lower()
    text = message.haystack + "\n" + sender
    best: ApplicationRecord | None = None
    best_score = (0, 0)
    for rec in records:
        tokens = _company_tokens(rec.job.company)
        if not tokens:
            continue
        hits = [t for t in tokens if t in text]
        if not hits:
            continue
        score = (len(hits), max(len(t) for t in hits))
        if score > best_score:
            best_score = score
            best = rec
    return best


def is_upgrade(old_status: str, new_status: str) -> bool:
    """True if new_status is a meaningful forward move from old_status.

    Never downgrades (e.g. Interviewing -> Applied is ignored). Moving to a
    terminal state (Offer/Rejected) is always allowed from a non-terminal state.
    """
    if new_status == old_status:
        return False
    return _STATUS_RANK.get(new_status, 0) > _STATUS_RANK.get(old_status, 0)


@dataclass
class ScanResult:
    signals: list[StatusSignal] = field(default_factory=list)
    scanned: int = 0
    matched: int = 0


def scan_emails(messages: list[EmailMessage], records: list[ApplicationRecord]) -> ScanResult:
    """Scan emails against tracked applications and return proposed upgrades.

    Only the strongest forward status change per application is returned. Emails
    that match no tracked application, or imply no status change, are ignored.
    """
    result = ScanResult(scanned=len(messages))
    best_per_key: dict[str, StatusSignal] = {}
    for msg in messages:
        rec = match_record(msg, records)
        if rec is None:
            continue
        result.matched += 1
        detected = detect_status(msg)
        if detected is None:
            continue
        status, phrase = detected
        if not is_upgrade(rec.status, status):
            continue
        signal = StatusSignal(
            key=rec.key,
            company=rec.job.company,
            title=rec.job.title,
            old_status=rec.status,
            new_status=status,
            subject=msg.subject,
            date=msg.date,
            matched_phrase=phrase,
        )
        prior = best_per_key.get(rec.key)
        if prior is None or _STATUS_RANK.get(status, 0) > _STATUS_RANK.get(prior.new_status, 0):
            best_per_key[rec.key] = signal
    result.signals = list(best_per_key.values())
    return result
