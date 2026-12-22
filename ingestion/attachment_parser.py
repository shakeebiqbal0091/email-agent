"""
Attachment Parser — Extract text from PDF and DOCX attachments.

Failures here are non-blocking per business rule #6:
"Attachment parsing failures are non-blocking."
"""

import io
from loguru import logger


def parse_attachment(filename: str, content: bytes) -> str:
    """
    Parse text content from an attachment.

    Args:
        filename: Original filename (used to detect type).
        content: Raw bytes of the attachment.

    Returns:
        Extracted text string, or empty string on failure.
    """
    filename_lower = filename.lower()

    if filename_lower.endswith(".pdf"):
        return _parse_pdf(filename, content)
    elif filename_lower.endswith(".docx"):
        return _parse_docx(filename, content)
    else:
        logger.debug(f"Skipping unsupported attachment type: {filename}")
        return ""


def _parse_pdf(filename: str, content: bytes) -> str:
    """Extract text from PDF using pdfplumber."""
    try:
        import pdfplumber

        text_parts = []
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)

        extracted = "\n".join(text_parts).strip()
        logger.debug(f"Parsed PDF '{filename}': {len(extracted)} chars extracted")
        return extracted

    except Exception as e:
        logger.warning(f"PDF parsing failed for '{filename}': {e}")
        return ""


def _parse_docx(filename: str, content: bytes) -> str:
    """Extract text from DOCX using python-docx."""
    try:
        from docx import Document

        doc = Document(io.BytesIO(content))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        extracted = "\n".join(paragraphs).strip()
        logger.debug(f"Parsed DOCX '{filename}': {len(extracted)} chars extracted")
        return extracted

    except Exception as e:
        logger.warning(f"DOCX parsing failed for '{filename}': {e}")
        return ""


def enrich_email_with_attachments(email: dict) -> dict:
    """
    Parse all attachments in an email and append extracted text to the body.

    This gives the AI Brain the full context including attachment content.
    """
    attachment_texts = []

    for att in email.get("attachments", []):
        text = parse_attachment(att["filename"], att["content"])
        if text:
            attachment_texts.append(
                f"\n--- Attachment: {att['filename']} ---\n{text}"
            )

    if attachment_texts:
        email["body"] = email.get("body", "") + "\n".join(attachment_texts)

    return email
