import email

from aiapply_lite.core.imap_client import _decode, _extract_body


def test_decode_encoded_header() -> None:
    # RFC 2047 encoded-word (UTF-8, base64 for "Interview")
    assert _decode("=?utf-8?b?SW50ZXJ2aWV3?=") == "Interview"
    assert _decode(None) == ""
    assert _decode("Plain subject") == "Plain subject"


def test_extract_body_prefers_plain_text() -> None:
    raw = (
        b"From: jobs@rhein.io\r\n"
        b"Subject: Update\r\n"
        b'Content-Type: multipart/alternative; boundary="B"\r\n'
        b"\r\n"
        b"--B\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
        b"We would like to invite you to an interview.\r\n"
        b"--B\r\n"
        b"Content-Type: text/html; charset=utf-8\r\n\r\n"
        b"<p>ignore me</p>\r\n"
        b"--B--\r\n"
    )
    msg = email.message_from_bytes(raw)
    body = _extract_body(msg)
    assert "invite you to an interview" in body
    assert "ignore me" not in body


def test_extract_body_single_part() -> None:
    raw = b"Subject: Hi\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nThanks for applying.\r\n"
    msg = email.message_from_bytes(raw)
    assert "Thanks for applying." in _extract_body(msg)
