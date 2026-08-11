"""Response Formatter service for Teams-HRMS integration.

Converts ChatService responses into Bot Framework Activity response format,
including plain text, Adaptive Cards with approve/reject buttons, and follow-up prompts.
"""

from app.schemas.teams_integration import BotFrameworkActivityResponse


class ResponseFormatter:
    """Formats HRMS agent responses into Bot Framework Activity responses.

    Supports plain text, timesheet suggestion cards (Adaptive Cards with
    approve/reject actions), and follow-up message formatting.
    """

    ADAPTIVE_CARD_CONTENT_TYPE = "application/vnd.microsoft.card.adaptive"
    ADAPTIVE_CARD_SCHEMA = "http://adaptivecards.io/schemas/adaptive-card.json"
    ADAPTIVE_CARD_VERSION = "1.5"

    def format_text_response(self, text: str) -> BotFrameworkActivityResponse:
        """Format a plain text response.

        Args:
            text: The text content to include in the response.

        Returns:
            BotFrameworkActivityResponse with type "message" and the text field set.
        """
        return BotFrameworkActivityResponse(
            type="message",
            text=text,
        )

    def format_suggestions_response(
        self, suggestions: list[dict]
    ) -> BotFrameworkActivityResponse:
        """Render suggestions as Adaptive Cards with approve/reject buttons.

        Each suggestion is converted into an Adaptive Card attachment containing
        a FactSet with project details and Action.Submit buttons for approval/rejection.

        Args:
            suggestions: List of suggestion dicts, each containing entry_id,
                project_name, description, hours, and jira_ref.

        Returns:
            BotFrameworkActivityResponse with Adaptive Card attachments.
        """
        attachments = []
        for suggestion in suggestions:
            card = self.build_timesheet_card(suggestion)
            attachments.append(
                {
                    "contentType": self.ADAPTIVE_CARD_CONTENT_TYPE,
                    "content": card,
                }
            )

        return BotFrameworkActivityResponse(
            type="message",
            text="Here are your timesheet suggestions:",
            attachments=attachments,
        )

    def format_follow_up_response(
        self, text: str, follow_up: str
    ) -> BotFrameworkActivityResponse:
        """Format a response with a follow-up prompt.

        Includes both the main response text and a follow-up question or prompt
        as a distinct message element.

        Args:
            text: The primary response text.
            follow_up: The follow-up question or prompt text.

        Returns:
            BotFrameworkActivityResponse with text and follow_up fields set.
        """
        return BotFrameworkActivityResponse(
            type="message",
            text=text,
            follow_up=follow_up,
        )

    def build_timesheet_card(self, suggestion: dict) -> dict:
        """Build Adaptive Card JSON for a single timesheet suggestion.

        Creates an Adaptive Card v1.5 with:
        - A FactSet body containing project_name, description, hours, and jira_ref
        - Two Action.Submit buttons: Approve and Reject, both containing the entry_id

        Args:
            suggestion: Dict with keys entry_id, project_name, description,
                hours, and jira_ref.

        Returns:
            Adaptive Card JSON dict.
        """
        entry_id = suggestion.get("entry_id", "")

        card = {
            "$schema": self.ADAPTIVE_CARD_SCHEMA,
            "type": "AdaptiveCard",
            "version": self.ADAPTIVE_CARD_VERSION,
            "body": [
                {
                    "type": "FactSet",
                    "facts": [
                        {
                            "title": "Project",
                            "value": str(suggestion.get("project_name", "")),
                        },
                        {
                            "title": "Description",
                            "value": str(suggestion.get("description", "")),
                        },
                        {
                            "title": "Hours",
                            "value": str(suggestion.get("hours", "")),
                        },
                        {
                            "title": "Jira Ref",
                            "value": str(suggestion.get("jira_ref", "")),
                        },
                    ],
                }
            ],
            "actions": [
                {
                    "type": "Action.Submit",
                    "title": "Approve",
                    "data": {
                        "action": "approve",
                        "entry_id": entry_id,
                    },
                },
                {
                    "type": "Action.Submit",
                    "title": "Reject",
                    "data": {
                        "action": "reject",
                        "entry_id": entry_id,
                    },
                },
            ],
        }

        return card
