"""Generate a sample KPI/KRA PDF for testing the KPI document upload flow.

Usage:
    python generate_kpi_test_pdf.py

Produces `sample_kpi_q3_2026.pdf` in the same folder. Upload it from the
Data Sources page (KRA/KPI card → Upload KPI/KRA) to test parsing into
kpi_quarters / kpi_definitions.
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    ListFlowable,
    ListItem,
)

OUTPUT = "sample_kpi_q3_2026.pdf"


def build():
    styles = getSampleStyleSheet()
    h1 = styles["Heading1"]
    h2 = styles["Heading2"]
    body = styles["BodyText"]
    body.spaceAfter = 6

    small = ParagraphStyle("small", parent=body, fontSize=9, textColor="#555555")

    doc = SimpleDocTemplate(
        OUTPUT,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title="KPI / KRA — Q3 2026",
    )

    story = []

    story.append(Paragraph("Quarterly KPI / KRA Objectives", h1))
    story.append(Paragraph("Quarter: Q3 2026 (July 1, 2026 – September 30, 2026)", body))
    story.append(
        Paragraph(
            "Employee: Vaibhav Rokde &nbsp;|&nbsp; Team: AI POCs &nbsp;|&nbsp; "
            "Manager: Vishal",
            small,
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "The objectives below define the key performance indicators and key "
            "result areas for the quarter. Mandatory objectives must be completed; "
            "optional objectives are encouraged where time permits.",
            body,
        )
    )
    story.append(Spacer(1, 10))

    # --- Mandatory ---
    story.append(Paragraph("Mandatory Objectives", h2))
    mandatory = [
        (
            "Ship the Timesheet AI POC",
            "Deliver a working end-to-end demo of the HRMS Timesheet AI assistant "
            "including Jira, Outlook and Calendar integration.",
        ),
        (
            "Achieve 80% unit test coverage",
            "Raise automated test coverage on the backend services to at least 80%.",
        ),
        (
            "Complete AWS Solutions Architect Associate certification",
            "Pass the certification exam by the end of the quarter.",
        ),
        (
            "Migrate integrations to real Microsoft Graph",
            "Replace mock Entra/Graph with real delegated OAuth for Outlook and Calendar.",
        ),
    ]
    story.append(
        ListFlowable(
            [
                ListItem(
                    Paragraph(f"<b>{title}</b> — {desc}", body),
                    leftIndent=6,
                )
                for title, desc in mandatory
            ],
            bulletType="1",
        )
    )
    story.append(Spacer(1, 10))

    # --- Optional ---
    story.append(Paragraph("Optional Objectives", h2))
    optional = [
        (
            "Write internal documentation",
            "Document the agent architecture and data-sync flow for the team wiki.",
        ),
        (
            "Improve chat response quality",
            "Refine the assistant prompt so responses are concise and natural.",
        ),
        (
            "Mentor a junior engineer",
            "Support onboarding of one new team member during the quarter.",
        ),
    ]
    story.append(
        ListFlowable(
            [
                ListItem(
                    Paragraph(f"<b>{title}</b> — {desc}", body),
                    leftIndent=6,
                )
                for title, desc in optional
            ],
            bulletType="bullet",
        )
    )

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "Summary: 4 mandatory objectives and 3 optional objectives for Q3 2026.",
            small,
        )
    )

    doc.build(story)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    build()
