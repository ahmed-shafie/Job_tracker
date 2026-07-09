from aiapply_lite.core.email_status import (
    EmailMessage,
    detect_status,
    is_upgrade,
    match_record,
    scan_emails,
)
from aiapply_lite.models import ApplicationRecord, Job


def _record(company: str, title: str, status: str, external_id: str = "1") -> ApplicationRecord:
    job = Job(
        source="mock",
        external_id=external_id,
        title=title,
        company=company,
        location="",
        url="",
        description="",
    )
    return ApplicationRecord(job=job, status=status)


def test_detect_status_priority_rejection_over_interview() -> None:
    msg = EmailMessage(
        subject="Update on your application",
        body="After your interview we regret to inform you that we are not moving forward.",
    )
    detected = detect_status(msg)
    assert detected is not None
    assert detected[0] == "Rejected"


def test_detect_status_interview_and_applied_and_offer() -> None:
    interview = detect_status(EmailMessage(subject="Interview invite", body="Share your availability."))
    applied = detect_status(EmailMessage(subject="We have received your application", body=""))
    offer = detect_status(EmailMessage(subject="Job offer", body="We are pleased to offer you the role."))
    assert interview is not None and interview[0] == "Interviewing"
    assert applied is not None and applied[0] == "Applied"
    assert offer is not None and offer[0] == "Offer"
    assert detect_status(EmailMessage(subject="Newsletter", body="Weekly deals")) is None


def test_match_record_by_company_token() -> None:
    records = [
        _record("Rhein Data", "Senior Big Data Engineer", "Applied", "4"),
        _record("Delta Analytics", "Data Platform Engineer", "Applied", "5"),
    ]
    msg = EmailMessage(
        sender="careers@rhein.io",
        subject="Your application to Rhein",
        body="Thanks for applying to Rhein Data.",
    )
    matched = match_record(msg, records)
    assert matched is not None
    assert matched.job.company == "Rhein Data"


def test_match_record_ignores_generic_tokens() -> None:
    # "Data" alone must not match a different company just because both say "data".
    records = [_record("Acme Robotics", "ML Engineer", "Applied", "9")]
    msg = EmailMessage(subject="Big data weekly", body="data data data")
    assert match_record(msg, records) is None


def test_is_upgrade_never_downgrades() -> None:
    assert is_upgrade("Applied", "Interviewing") is True
    assert is_upgrade("Saved", "Applied") is True
    assert is_upgrade("Interviewing", "Applied") is False
    assert is_upgrade("Applied", "Applied") is False
    assert is_upgrade("Interviewing", "Rejected") is True


def test_scan_emails_returns_strongest_upgrade_per_application() -> None:
    records = [_record("Rhein Data", "Senior Big Data Engineer", "Applied", "4")]
    messages = [
        EmailMessage(
            sender="jobs@rhein.io",
            subject="Interview with Rhein Data",
            body="We'd like to invite you to a video call. Share your availability.",
            date="2026-07-10",
        ),
        EmailMessage(
            sender="jobs@rhein.io",
            subject="Rhein Data - outcome",
            body="Unfortunately we are not moving forward.",
            date="2026-07-12",
        ),
        EmailMessage(subject="Unrelated promo", body="buy now"),
    ]
    result = scan_emails(messages, records)
    assert result.scanned == 3
    assert len(result.signals) == 1
    signal = result.signals[0]
    # Rejected outranks Interviewing, so the terminal verdict wins.
    assert signal.new_status == "Rejected"
    assert signal.old_status == "Applied"
    assert signal.company == "Rhein Data"
