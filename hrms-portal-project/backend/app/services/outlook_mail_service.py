"""Outlook mail retrieval via Microsoft Graph (delegated Mail.Read).

Fetches the signed-in user's Outlook messages, applies lightweight project /
keyword filtering, and retrieves attachments for matching emails.

The output is a clean, normalized structure (``NormalizedEmail`` /
``NormalizedAttachment``) designed to be handed to an EXTERNAL RAG ingestion
pipeline later. This module intentionally does NOT build any vector store,
embedding, or chunking logic — that belongs to the separate RAG implementation.

Connect-later contract:
    emails = await OutlookMailService(...).fetch_emails(user_id, ...)
    # each email: .to_rag_document() -> dict ready for chunk/embed/store
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Optional
from uuid import UUID

from app.config import Settings
from app.services.microsoft_auth_service import MicrosoftAuthService
from app.services.microsoft_graph_service import MicrosoftGraphService

logger = logging.getLogger("app.services.outlook_mail")

# File extensions treated as ingestible text/document content for the POC.
INGESTIBLE_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # docx
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",  # xlsx
    "text/csv",
    "text/plain",
    "application/json",
}
INGESTIBLE_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".csv", ".txt", ".json"}


@dataclass
class NormalizedAttachment:
    """A single email attachment, normalized for downstream ingestion."""

    id: Optional[str]
    filename: Optional[str]
    content_type: Optional[str]
    size: Optional[int]
    content_bytes: Optional[bytes]  # None if not downloadable (e.g. item/reference)
    email_id: Optional[str] = None

    @property
    def is_ingestible(self) -> bool:
        ct = (self.content_type or "").lower()
        name = (self.filename or "").lower()
        if ct in INGESTIBLE_CONTENT_TYPES:
            return True
        return any(name.endswith(ext) for ext in INGESTIBLE_EXTENSIONS)

    def to_dict(self, include_bytes: bool = False) -> dict:
        d = {
            "id": self.id,
            "filename": self.filename,
            "content_type": self.content_type,
            "size": self.size,
            "email_id": self.email_id,
            "has_content": self.content_bytes is not None,
            "is_ingestible": self.is_ingestible,
        }
        if include_bytes and self.content_bytes is not None:
            d["content_bytes"] = self.content_bytes
        return d


@dataclass
class NormalizedEmail:
    """A single Outlook message, normalized for downstream RAG ingestion."""

    id: str
    subject: str
    sender: Optional[str]
    recipients: list[str]
    received_at: Optional[str]
    body_preview: Optional[str]
    body_content: Optional[str]
    body_content_type: Optional[str]
    web_link: Optional[str]
    has_attachments: bool
    project: Optional[str] = None
    matched_keywords: list[str] = field(default_factory=list)
    attachments: list[NormalizedAttachment] = field(default_factory=list)

    def to_dict(self, include_attachment_bytes: bool = False) -> dict:
        return {
            "id": self.id,
            "subject": self.subject,
            "sender": self.sender,
            "recipients": self.recipients,
            "received_at": self.received_at,
            "body_preview": self.body_preview,
            "body_content": self.body_content,
            "body_content_type": self.body_content_type,
            "web_link": self.web_link,
            "has_attachments": self.has_attachments,
            "project": self.project,
            "matched_keywords": self.matched_keywords,
            "attachments": [
                a.to_dict(include_bytes=include_attachment_bytes)
                for a in self.attachments
            ],
        }

    def to_rag_document(self) -> dict:
        """Return a clean document envelope for an external RAG pipeline.

        The RAG side is expected to chunk + embed + store these. Attachment
        bytes are included so the RAG extractor can parse PDF/DOCX/etc.
        """
        return {
            "source": "outlook_email",
            "external_id": self.id,
            "project": self.project,
            "title": self.subject,
            "text": self.body_content or self.body_preview or "",
            "metadata": {
                "sender": self.sender,
                "recipients": self.recipients,
                "received_at": self.received_at,
                "web_link": self.web_link,
                "matched_keywords": self.matched_keywords,
            },
            "attachments": [
                {
                    "filename": a.filename,
                    "content_type": a.content_type,
                    "content_bytes": a.content_bytes,
                    "is_ingestible": a.is_ingestible,
                }
                for a in self.attachments
            ],
        }


class OutlookMailService:
    """Fetches and normalizes Outlook mail for the signed-in Microsoft user."""

    def __init__(
        self,
        settings: Settings,
        auth: MicrosoftAuthService,
        graph: Optional[MicrosoftGraphService] = None,
    ) -> None:
        self.settings = settings
        self.auth = auth
        self.graph = graph or auth.graph

    async def fetch_emails(
        self,
        user_id: UUID,
        start: Optional[date] = None,
        end: Optional[date] = None,
        keywords: Optional[list[str]] = None,
        project: Optional[str] = None,
        include_attachments: bool = True,
        top: int = 50,
    ) -> list[NormalizedEmail]:
        """Fetch emails for the signed-in user within a date range with filters.

        Args:
            user_id: HRMS user id (Microsoft token is looked up from this).
            start: start date (defaults to today).
            end: end date (defaults to start).
            keywords: match if any keyword appears in subject/body/preview.
            project: convenience keyword; also stamped on the result for RAG scoping.
            include_attachments: download attachments for matching emails.
            top: max messages to request from Graph (server-side, capped 100).
        """
        target = start or date.today()
        end = end or target

        token = await self.auth.load_token(user_id)
        raw_messages = await self.graph.get_messages(token, target, end, top=top)

        # Build effective keyword set (project name counts as a keyword too).
        effective_keywords = [k for k in (keywords or []) if k]
        if project:
            effective_keywords.append(project)
        lowered = [k.lower() for k in effective_keywords]

        results: list[NormalizedEmail] = []
        for msg in raw_messages:
            email = self._normalize_message(msg, project=project)

            # Apply keyword/project filtering (no filter => keep all).
            if lowered:
                haystack = " ".join(
                    filter(
                        None,
                        [
                            email.subject or "",
                            email.body_preview or "",
                            email.body_content or "",
                        ],
                    )
                ).lower()
                matched = [
                    kw for kw, low in zip(effective_keywords, lowered) if low in haystack
                ]
                if not matched:
                    continue
                email.matched_keywords = matched

            results.append(email)

        # Retrieve attachments only for matched emails that have them.
        if include_attachments:
            for email in results:
                if email.has_attachments:
                    try:
                        raw_atts = await self.graph.get_message_attachments(
                            token, email.id
                        )
                        email.attachments = [
                            NormalizedAttachment(
                                id=a.get("id"),
                                filename=a.get("name"),
                                content_type=a.get("content_type"),
                                size=a.get("size"),
                                content_bytes=a.get("content_bytes"),
                                email_id=email.id,
                            )
                            for a in raw_atts
                        ]
                    except Exception as e:  # noqa: BLE001 - keep email even if att fails
                        logger.warning(
                            "Failed to fetch attachments for message=%s: %s",
                            email.id,
                            e,
                        )

        return results

    def _normalize_message(self, msg: dict, project: Optional[str]) -> NormalizedEmail:
        sender = None
        from_field = msg.get("from") or {}
        if isinstance(from_field, dict):
            sender = (from_field.get("emailAddress") or {}).get("address")

        recipients = []
        for r in msg.get("toRecipients", []) or []:
            addr = (r.get("emailAddress") or {}).get("address")
            if addr:
                recipients.append(addr)

        body = msg.get("body") or {}

        return NormalizedEmail(
            id=msg.get("id", ""),
            subject=msg.get("subject", "") or "(no subject)",
            sender=sender,
            recipients=recipients,
            received_at=msg.get("receivedDateTime"),
            body_preview=msg.get("bodyPreview"),
            body_content=body.get("content"),
            body_content_type=body.get("contentType"),
            web_link=msg.get("webLink"),
            has_attachments=bool(msg.get("hasAttachments")),
            project=project,
        )
