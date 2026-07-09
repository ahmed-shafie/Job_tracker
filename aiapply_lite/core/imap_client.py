"""Read-only mailbox access over IMAP (e.g. Gmail with an App Password).

Uses only the Python standard library (``imaplib`` + ``email``), so no extra
dependencies and no OAuth/Google Cloud setup are required. For Gmail the user
enables 2-Step Verification and generates a 16-character App Password; plain
account passwords are rejected by Google.
"""

from __future__ import annotations

import email
import imaplib
from datetime import datetime, timedelta, timezone
from email.header import decode_header, make_header
from email.message import Message

from aiapply_lite.config import settings
from aiapply_lite.core.email_status import EmailMessage


class IMAPError(RuntimeError):
    """Raised for IMAP configuration or authentication problems."""


def _decode(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except (ValueError, LookupError):
        return value


def _extract_body(msg: Message) -> str:
    """Best-effort plain-text body; falls back to any text/* part."""
    if msg.is_multipart():
        plain: list[str] = []
        other: list[str] = []
        for part in msg.walk():
            if part.is_multipart():
                continue
            ctype = part.get_content_type()
            if ctype == "text/plain":
                plain.append(_payload_text(part))
            elif ctype.startswith("text/"):
                other.append(_payload_text(part))
        joined = "\n".join(t for t in plain if t) or "\n".join(t for t in other if t)
        return joined
    return _payload_text(msg)


def _payload_text(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if not isinstance(payload, bytes):
        return ""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except (LookupError, ValueError):
        return payload.decode("utf-8", errors="replace")


def fetch_recent_messages(days: int | None = None, max_results: int | None = None) -> list[EmailMessage]:
    """Fetch recent messages from the configured IMAP mailbox (read-only)."""
    if not settings.imap_enabled:
        raise IMAPError(
            "IMAP is not configured. Set IMAP_USER (your email) and IMAP_PASSWORD "
            "(a Gmail App Password) in your environment / .env."
        )

    window = days if days is not None else settings.imap_days
    limit = max_results if max_results is not None else settings.gmail_max_results
    since = (datetime.now(timezone.utc) - timedelta(days=window)).strftime("%d-%b-%Y")

    try:
        client = imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port)
    except OSError as exc:
        raise IMAPError(f"Could not connect to {settings.imap_host}:{settings.imap_port}: {exc}") from exc

    try:
        try:
            client.login(settings.imap_user, settings.imap_password)
        except imaplib.IMAP4.error as exc:
            raise IMAPError(
                "IMAP login failed. For Gmail, enable 2-Step Verification and use a 16-character "
                "App Password (not your normal password), and make sure IMAP is enabled in Gmail "
                f"settings. Details: {exc}"
            ) from exc

        client.select(settings.imap_mailbox, readonly=True)
        typ, data = client.search(None, f"(SINCE {since})")
        if typ != "OK" or not data or not data[0]:
            return []
        ids = data[0].split()[-limit:]

        messages: list[EmailMessage] = []
        for mid in reversed(ids):
            typ, msg_data = client.fetch(mid, "(RFC822)")
            if typ != "OK" or not msg_data:
                continue
            raw = _first_rfc822(msg_data)
            if raw is None:
                continue
            msg = email.message_from_bytes(raw)
            messages.append(
                EmailMessage(
                    sender=_decode(msg.get("From")),
                    subject=_decode(msg.get("Subject")),
                    body=_extract_body(msg),
                    date=_decode(msg.get("Date")),
                )
            )
        return messages
    finally:
        try:
            client.logout()
        except (imaplib.IMAP4.error, OSError):
            pass


def _first_rfc822(msg_data: list) -> bytes | None:  # type: ignore[type-arg]
    for part in msg_data:
        if isinstance(part, tuple) and len(part) == 2 and isinstance(part[1], bytes):
            return part[1]
    return None
