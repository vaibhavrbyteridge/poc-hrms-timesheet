"""KpiDocumentService — parse an uploaded KPI/KRA document into KPI tables.

Lightweight POC flow:
1. Extract raw text from the uploaded file (PDF via pypdf, or plain text).
2. Ask Groq (via litellm) to return STRICT JSON describing the quarter + KPIs.
3. Persist: deactivate old quarters, create the new quarter + its KPIs, commit.

Security: user_id is only ever the argument passed by the router (derived from
the JWT). We never trust an id coming from the document or the LLM. File bytes
and tokens are never logged.
"""

import io
import json
import logging
import re
from datetime import date
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.kpi import KPIQuarter
from app.schemas.kpi import KPIDefinitionCreate, KPIQuarterCreate
from app.services.kpi_service import KPIService

logger = logging.getLogger("app.services.kpi_document")


_EXTRACTION_PROMPT = """You are a KPI/KRA document parser. Read the document text \
below and extract the quarter it describes and the list of KPIs/KRAs it contains.

Return ONLY strict JSON (no markdown, no commentary) with this exact shape:
{
  "quarter": {
    "name": "Q3 2026",
    "year": 2026,
    "quarter": 3,
    "start_date": "2026-07-01",
    "end_date": "2026-09-30",
    "mandatory_count": 0
  },
  "kpis": [
    {"title": "...", "description": "...", "is_mandatory": true}
  ]
}

Rules:
- Infer the quarter (year + quarter number 1-4) from the document.
- If the document does NOT state explicit start/end dates, compute the standard
  calendar-quarter dates for the given year and quarter (Q1=Jan1-Mar31,
  Q2=Apr1-Jun30, Q3=Jul1-Sep30, Q4=Oct1-Dec31).
- mandatory_count MUST equal the number of kpis whose is_mandatory is true.
- Keep titles concise. description is optional (use "" if none).
- DO NOT invent KPIs that are not present in the document.
- Return ONLY the JSON object.

DOCUMENT TEXT:
---
{document_text}
---
"""

# Standard calendar-quarter month/day boundaries.
_QUARTER_BOUNDS = {
    1: ((1, 1), (3, 31)),
    2: ((4, 1), (6, 30)),
    3: ((7, 1), (9, 30)),
    4: ((10, 1), (12, 31)),
}


class KpiDocumentService:
    """Parse a KPI/KRA document and sync it into the KPI tables."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def parse_and_sync(
        self, user_id: UUID, filename: str, content: bytes
    ) -> dict:
        """Extract, LLM-parse, and persist a KPI document. Returns a summary dict."""
        text = self._extract_text(filename, content)
        parsed = self._extract_structured(text)
        return await self._persist(user_id, parsed)

    # ------------------------------------------------------------------ #
    # a) Text extraction
    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_text(filename: str, content: bytes) -> str:
        name = (filename or "").lower()
        if name.endswith(".pdf"):
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif name.endswith(".txt") or name.endswith(".md"):
            text = content.decode("utf-8", errors="ignore")
        else:
            raise ValueError("Unsupported file type. Upload a PDF or text file.")

        if not text or not text.strip():
            raise ValueError("Could not extract any text from the document.")
        return text

    # ------------------------------------------------------------------ #
    # b) LLM structured extraction
    # ------------------------------------------------------------------ #
    def _extract_structured(self, text: str) -> dict:
        settings = get_settings()
        prompt = _EXTRACTION_PROMPT.replace("{document_text}", text[:12000])

        try:
            import litellm

            resp = litellm.completion(
                model=f"groq/{settings.groq_model}",
                api_key=settings.groq_api_key,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
            )
            raw = resp["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            logger.error("KPI document LLM extraction failed: %s", e, exc_info=True)
            raise ValueError(
                "Could not understand the KPI document. Please check its contents."
            )

        return self._parse_json(raw)

    @staticmethod
    def _parse_json(raw: str) -> dict:
        """Strip markdown fences and json.loads the model output."""
        text = (raw or "").strip()
        if text.startswith("```"):
            # Remove leading ```json / ``` fence and trailing ```
            text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
            text = re.sub(r"\s*```$", "", text.strip())
        try:
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError("not an object")
            return data
        except (json.JSONDecodeError, ValueError):
            logger.warning("KPI document JSON parse failed. Raw: %s", text[:200])
            raise ValueError(
                "Could not understand the KPI document. Please check its contents."
            )

    # ------------------------------------------------------------------ #
    # c) Persist
    # ------------------------------------------------------------------ #
    async def _persist(self, user_id: UUID, parsed: dict) -> dict:
        quarter_raw = parsed.get("quarter") or {}
        kpis_raw = parsed.get("kpis") or []

        year = int(quarter_raw.get("year") or date.today().year)
        quarter_num = self._clamp_quarter(quarter_raw.get("quarter"))
        name = quarter_raw.get("name") or f"Q{quarter_num} {year}"

        start_date, end_date = self._resolve_dates(quarter_raw, year, quarter_num)

        mandatory_count = self._coerce_int(
            quarter_raw.get("mandatory_count"),
            default=sum(1 for k in kpis_raw if k.get("is_mandatory")),
        )

        # Deactivate all currently-active quarters for a clean POC state.
        await self.db.execute(
            update(KPIQuarter)
            .where(KPIQuarter.is_active == True)  # noqa: E712
            .values(is_active=False)
        )

        kpi_service = KPIService(self.db)
        quarter = await kpi_service.create_quarter(
            user_id,
            KPIQuarterCreate(
                name=name,
                year=year,
                quarter=quarter_num,
                start_date=start_date,
                end_date=end_date,
                mandatory_count=mandatory_count,
            ),
        )

        created = 0
        for index, kpi in enumerate(kpis_raw):
            title = (kpi.get("title") or "").strip()
            if not title:
                continue
            await kpi_service.create_kpi(
                quarter.id,
                KPIDefinitionCreate(
                    title=title[:200],
                    description=(kpi.get("description") or None),
                    is_mandatory=bool(kpi.get("is_mandatory")),
                    order_index=index,
                ),
            )
            created += 1

        await self.db.commit()

        return {
            "status": "synced",
            "quarter_name": quarter.name,
            "quarter_id": str(quarter.id),
            "kpis_created": created,
            "mandatory": mandatory_count,
        }

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _clamp_quarter(value) -> int:
        try:
            q = int(value)
        except (TypeError, ValueError):
            q = 1
        return max(1, min(4, q))

    @staticmethod
    def _coerce_int(value, default: int = 0) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _resolve_dates(self, quarter_raw: dict, year: int, quarter_num: int):
        """Parse ISO dates from the document, else compute calendar-quarter dates."""
        start = self._parse_date(quarter_raw.get("start_date"))
        end = self._parse_date(quarter_raw.get("end_date"))

        (sm, sd), (em, ed) = _QUARTER_BOUNDS[quarter_num]
        if start is None:
            start = date(year, sm, sd)
        if end is None:
            end = date(year, em, ed)
        if end < start:
            end = date(year, em, ed)
        return start, end

    @staticmethod
    def _parse_date(value):
        if not value:
            return None
        try:
            return date.fromisoformat(str(value))
        except (ValueError, TypeError):
            return None
