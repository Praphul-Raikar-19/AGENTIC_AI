"""Real email receipt verifier using IMAP SSL to confirm test inbox delivery."""

from __future__ import annotations

import email
from email.header import decode_header
import imaplib
from typing import Optional

from src.config import get_settings
from src.models import EmailVerificationResult


def _decode_header_value(raw_val: Optional[str]) -> str:
    if not raw_val:
        return ""
    parts = decode_header(raw_val)
    decoded: list[str] = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            decoded.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(str(chunk))
    return "".join(decoded)


def _extract_text_body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if ctype == "text/plain" and "attachment" not in disp.lower():
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    return payload.decode(charset, errors="replace")
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    return payload.decode(charset, errors="replace")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            return payload.decode(charset, errors="replace")
    return ""


def verify_email_receipt(enquiry_id: str, mailbox: str = "INBOX") -> EmailVerificationResult:
    """Verify via IMAP SSL that the email for `enquiry_id` actually arrived in the inbox."""
    settings = get_settings()
    imap_user = (settings.test_inbox_imap_user or settings.gmail_user or "").strip()
    imap_pass = (settings.test_inbox_app_password or settings.gmail_app_password or "").strip()

    if not imap_user or not imap_pass or "your_" in imap_user or "your_" in imap_pass:
        return EmailVerificationResult(
            verified=False,
            mailbox=mailbox,
            enquiry_id=enquiry_id,
            error=(
                "IMAP credentials not configured. Set GMAIL_USER and "
                "GMAIL_APP_PASSWORD in .env to verify real inbox receipt."
            ),
        )

    mail = None
    try:
        mail = imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port)
        mail.login(imap_user, imap_pass)
        status, _ = mail.select(mailbox, readonly=True)
        if status != "OK":
            return EmailVerificationResult(
                verified=False,
                mailbox=mailbox,
                enquiry_id=enquiry_id,
                error=f"Unable to open IMAP mailbox '{mailbox}'.",
            )

        typ, data = mail.uid("search", None, "SUBJECT", enquiry_id)
        if typ != "OK" or not data or not data[0]:
            # Fallback: search body text in case subject was formatted differently
            typ, data = mail.uid("search", None, "TEXT", enquiry_id)

        if typ != "OK" or not data or not data[0]:
            return EmailVerificationResult(
                verified=False,
                mailbox=mailbox,
                enquiry_id=enquiry_id,
                error=f"No message matching enquiry ID '{enquiry_id}' found in {mailbox}.",
            )

        uids = data[0].split()
        latest_uid = uids[-1]
        fetch_typ, msg_data = mail.uid("fetch", latest_uid, "(RFC822)")
        if fetch_typ != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
            return EmailVerificationResult(
                verified=False,
                mailbox=mailbox,
                enquiry_id=enquiry_id,
                error="Failed to fetch matched email content from IMAP.",
            )

        raw_bytes = msg_data[0][1]
        msg = email.message_from_bytes(raw_bytes)
        subject = _decode_header_value(msg.get("Subject"))
        from_addr = _decode_header_value(msg.get("From"))
        to_addr = _decode_header_value(msg.get("To"))
        date_hdr = _decode_header_value(msg.get("Date"))
        message_id = _decode_header_value(msg.get("Message-ID"))
        body_text = _extract_text_body(msg).strip()

        return EmailVerificationResult(
            verified=True,
            mailbox=mailbox,
            enquiry_id=enquiry_id,
            subject=subject,
            message_id=message_id,
            from_addr=from_addr,
            to_addr=to_addr,
            date_header=date_hdr,
            uid=latest_uid.decode("utf-8", errors="replace"),
            body_preview=body_text[:1200],
        )
    except Exception as exc:
        return EmailVerificationResult(
            verified=False,
            mailbox=mailbox,
            enquiry_id=enquiry_id,
            error=f"IMAP verification failed: {exc}",
        )
    finally:
        if mail is not None:
            try:
                mail.logout()
            except Exception:
                pass
