"""Tie Gmail fetch + status classification + tracker persistence together."""

from __future__ import annotations

from datetime import datetime, timezone

from aiapply_lite.config import settings
from aiapply_lite.core import gmail_client, imap_client, storage
from aiapply_lite.core.email_status import EmailMessage, ScanResult, StatusSignal, scan_emails


class EmailSyncError(RuntimeError):
    """Raised when no mailbox backend is configured for syncing."""


def _fetch_messages() -> list[EmailMessage]:
    backend = settings.email_sync_backend
    if backend == "imap":
        return imap_client.fetch_recent_messages()
    if backend == "gmail":
        return gmail_client.fetch_recent_messages()
    raise EmailSyncError(
        "No email backend configured. Set IMAP_USER + IMAP_PASSWORD (Gmail App Password), "
        "or add a Gmail OAuth client file for the API backend."
    )


def scan_inbox() -> ScanResult:
    """Fetch recent messages and detect status changes for tracked jobs.

    Read-only: this does not modify the tracker. Callers review the returned
    signals and confirm before applying them via ``apply_signals``.
    """
    records = storage.load_applications()
    if not records:
        return ScanResult(scanned=0)
    messages = _fetch_messages()
    return scan_emails(messages, records)


def apply_signals(signals: list[StatusSignal]) -> int:
    """Apply confirmed status changes to the tracker. Returns count updated."""
    if not signals:
        return 0
    records = storage.load_applications()
    by_key = {rec.key: rec for rec in records}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    updated = 0
    for signal in signals:
        rec = by_key.get(signal.key)
        if rec is None or rec.status == signal.new_status:
            continue
        rec.status = signal.new_status
        rec.updated_at = now
        note = f"[email] {signal.new_status}: {signal.subject}".strip()
        rec.notes = f"{rec.notes}\n{note}".strip() if rec.notes else note
        updated += 1
    if updated:
        storage.save_applications(records)
    return updated
