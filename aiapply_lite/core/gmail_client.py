"""Read-only Gmail access via the Gmail API (OAuth).

Kept intentionally thin: authenticate with an installed-app OAuth flow and pull
recent messages into the provider-agnostic ``EmailMessage`` used by
``email_status``. The Google client libraries are optional imports so the rest
of the app still runs when Gmail sync is not configured.
"""

from __future__ import annotations

import base64
from pathlib import Path

from aiapply_lite.config import settings
from aiapply_lite.core.email_status import EmailMessage

# Read-only: this scope cannot send, modify, or delete mail.
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


class GmailError(RuntimeError):
    """Raised for configuration or authentication problems with Gmail sync."""


def gmail_available() -> bool:
    """True if the optional Google client libraries are installed."""
    try:
        import google.auth  # noqa: F401
        import google_auth_oauthlib  # noqa: F401
        import googleapiclient  # noqa: F401
    except ImportError:
        return False
    return True


def _load_credentials():  # type: ignore[no-untyped-def]
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    token_path = Path(settings.gmail_token_path)
    creds_path = Path(settings.gmail_credentials_path)

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not creds_path.exists():
            raise GmailError(
                f"Gmail OAuth client file not found at {creds_path}. Download it from Google "
                "Cloud Console (OAuth client, type 'Desktop app') and place it there, or set "
                "GMAIL_CREDENTIALS_PATH."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
        # Opens a browser for one-time consent; the resulting token is cached.
        creds = flow.run_local_server(port=0)

    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds


def _header(headers: list[dict[str, str]], name: str) -> str:
    for h in headers:
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


def _decode_part(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")
    except (ValueError, UnicodeDecodeError):
        return ""


def _extract_body(payload: dict[str, object]) -> str:
    """Best-effort plain-text body from a Gmail message payload."""
    parts = payload.get("parts")
    if isinstance(parts, list):
        texts: list[str] = []
        for part in parts:
            if isinstance(part, dict):
                texts.append(_extract_body(part))
        joined = "\n".join(t for t in texts if t)
        if joined.strip():
            return joined
    mime = str(payload.get("mimeType", ""))
    body = payload.get("body")
    if isinstance(body, dict) and mime.startswith("text/"):
        return _decode_part(str(body.get("data", "")))
    return ""


def fetch_recent_messages(query: str | None = None, max_results: int | None = None) -> list[EmailMessage]:
    """Fetch recent messages matching a Gmail search query as EmailMessages."""
    if not gmail_available():
        raise GmailError(
            "Gmail client libraries are not installed. Install with: "
            "pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib"
        )
    from googleapiclient.discovery import build

    creds = _load_credentials()
    service = build("gmail", "v1", credentials=creds, cache_discovery=False)

    q = query if query is not None else settings.gmail_query
    limit = max_results if max_results is not None else settings.gmail_max_results

    listing = service.users().messages().list(userId="me", q=q, maxResults=limit).execute()
    ids = [m["id"] for m in listing.get("messages", [])]

    messages: list[EmailMessage] = []
    for mid in ids:
        msg = service.users().messages().get(userId="me", id=mid, format="full").execute()
        payload = msg.get("payload", {})
        headers = payload.get("headers", [])
        messages.append(
            EmailMessage(
                sender=_header(headers, "From"),
                subject=_header(headers, "Subject"),
                body=_extract_body(payload) or str(msg.get("snippet", "")),
                date=_header(headers, "Date"),
            )
        )
    return messages
