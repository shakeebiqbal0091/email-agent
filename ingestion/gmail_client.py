"""
Gmail Client — OAuth2 connection, email fetching, and reply sending.

Uses google-api-python-client with refresh token auth (no interactive login required).
"""

import base64
import os
from email.mime.text import MIMEText
from typing import Optional

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from loguru import logger


def _get_gmail_service():
    """Build and return an authenticated Gmail API service."""
    creds = Credentials(
        token=None,
        refresh_token=os.getenv("GMAIL_REFRESH_TOKEN"),
        client_id=os.getenv("GMAIL_CLIENT_ID"),
        client_secret=os.getenv("GMAIL_CLIENT_SECRET"),
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/gmail.modify"],
    )
    # Auto-refresh the access token using the refresh token
    creds.refresh(Request())
    return build("gmail", "v1", credentials=creds)


def fetch_unread_emails(max_results: int = 20) -> list[dict]:
    """
    Fetch unread emails from Gmail inbox.

    Args:
        max_results: Max number of emails to fetch per poll.

    Returns:
        List of email dicts: {id, subject, sender, body, attachments[], raw_message}
    """
    service = _get_gmail_service()
    emails = []

    try:
        # Search for unread emails in inbox
        result = (
            service.users()
            .messages()
            .list(userId="me", q="is:unread in:inbox", maxResults=max_results)
            .execute()
        )
        messages = result.get("messages", [])
        logger.info(f"Found {len(messages)} unread emails")

        for msg_ref in messages:
            email_data = _parse_email(service, msg_ref["id"])
            if email_data:
                emails.append(email_data)
                # Mark as read so we don't reprocess it
                _mark_as_read(service, msg_ref["id"])

    except HttpError as e:
        logger.error(f"Gmail API error during fetch: {e}")

    return emails


def _parse_email(service, message_id: str) -> Optional[dict]:
    """
    Parse a Gmail message into a structured dict.

    Returns None if parsing fails (non-blocking — caller logs and continues).
    """
    try:
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=message_id, format="full")
            .execute()
        )

        headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
        subject = headers.get("Subject", "(No Subject)")
        sender = headers.get("From", "unknown@unknown.com")
        body = _extract_body(msg["payload"])
        attachments = _extract_attachments(service, message_id, msg["payload"])

        return {
            "id": message_id,
            "subject": subject,
            "sender": sender,
            "body": body,
            "attachments": attachments,
            "raw_message": msg,
        }

    except Exception as e:
        logger.error(f"Failed to parse email {message_id}: {e}")
        return None


def _extract_body(payload: dict) -> str:
    """Recursively extract plain text body from email payload parts."""
    body = ""

    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            body = base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

    elif "parts" in payload:
        for part in payload["parts"]:
            body += _extract_body(part)

    return body.strip()


def _extract_attachments(service, message_id: str, payload: dict) -> list[dict]:
    """
    Extract attachment metadata from email payload.
    Downloads attachment content for PDF/DOCX processing.
    """
    attachments = []

    def _recurse(parts):
        for part in parts:
            filename = part.get("filename", "")
            if filename and part["body"].get("attachmentId"):
                try:
                    att = (
                        service.users()
                        .messages()
                        .attachments()
                        .get(
                            userId="me",
                            messageId=message_id,
                            id=part["body"]["attachmentId"],
                        )
                        .execute()
                    )
                    content = base64.urlsafe_b64decode(att["data"])
                    attachments.append(
                        {
                            "filename": filename,
                            "mime_type": part.get("mimeType", ""),
                            "content": content,  # raw bytes
                        }
                    )
                    logger.debug(f"Extracted attachment: {filename}")
                except Exception as e:
                    logger.warning(f"Failed to extract attachment {filename}: {e}")
            if "parts" in part:
                _recurse(part["parts"])

    _recurse(payload.get("parts", []))
    return attachments


def send_reply(original_message_id: str, reply_subject: str, reply_body: str) -> bool:
    """
    Send an email reply via Gmail API.

    Args:
        original_message_id: Gmail message ID of the original email (for threading).
        reply_subject: Subject line for the reply.
        reply_body: Body text of the reply.

    Returns:
        True if sent successfully, False otherwise.
    """
    service = _get_gmail_service()
    try:
        # Fetch original to get thread ID and recipient
        original = (
            service.users()
            .messages()
            .get(userId="me", id=original_message_id, format="metadata")
            .execute()
        )
        headers = {
            h["name"]: h["value"]
            for h in original["payload"].get("headers", [])
        }
        to_address = headers.get("From", "")
        thread_id = original.get("threadId", "")

        # Build MIME message
        mime_msg = MIMEText(reply_body)
        mime_msg["to"] = to_address
        mime_msg["from"] = os.getenv("GMAIL_USER_EMAIL")
        mime_msg["subject"] = reply_subject
        mime_msg["In-Reply-To"] = original_message_id
        mime_msg["References"] = original_message_id

        raw = base64.urlsafe_b64encode(mime_msg.as_bytes()).decode()

        service.users().messages().send(
            userId="me",
            body={"raw": raw, "threadId": thread_id},
        ).execute()

        logger.info(f"Reply sent to {to_address} for message {original_message_id}")
        return True

    except HttpError as e:
        logger.error(f"Failed to send reply for {original_message_id}: {e}")
        return False


def _mark_as_read(service, message_id: str) -> None:
    """Remove UNREAD label so we don't reprocess this email."""
    try:
        service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]},
        ).execute()
    except HttpError as e:
        logger.warning(f"Could not mark email {message_id} as read: {e}")
