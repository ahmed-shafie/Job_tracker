"""Tie Gmail fetch + status classification + tracker persistence together."""

from __future__ import annotations

from datetime import datetime, timezone

from aiapply_lite.core import gmail_client, storage
from aiapply_lite.core.email_status import ScanResult, StatusSignal, scan_emails


def scan_inbox() -> ScanResult:
    """Fetch recent Gmail messages and detect status changes for tracked jobs.

    Read-only: this does not modify the tracker. Callers review the returned
    signals and confirm before applying them via ``apply_signals``.
    """
    records = storage.load_applications()
    if not records:
        return ScanResult(scanned=0)
    messages = gmail_client.fetch_recent_messages()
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
