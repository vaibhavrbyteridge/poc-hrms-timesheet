"""Submission Agent node for the autonomous timesheet pipeline.

This node persists all approved timesheet entries to the HRMS database via the
update_timesheet tool, generating a confirmation message on success or retaining
entries for retry on failure.

Requirements:
- 7.1: Persist all timesheet entries to the HRMS database upon user approval
- 7.2: Store each entry with original source (jira, calendar, teams_call, user_input, kpi_kra)
- 7.3: Send confirmation with entry count and total hours on success
- 7.4: On failure, inform user, retain entries in memory, offer retry
"""

import logging
from datetime import UTC, datetime

from app.agent.state import AgentState
from app.agent.tools.update_timesheet import ToolExecutionError, update_timesheet

logger = logging.getLogger(__name__)


async def submission_agent_node(state: AgentState) -> dict:
    """Persist all approved entries to the database via update_timesheet tool.

    This node:
    1. Reads approved_entries from state
    2. Preserves the original source (jira, calendar, etc.) on each entry
    3. Calls update_timesheet for each entry
    4. On success: generates confirmation with entry count and total hours
    5. On failure: retains entries, informs user, offers retry
    6. Handles partial failures: reports which entries succeeded/failed

    Args:
        state: The current AgentState with approved_entries and user_id.

    Returns:
        Partial state update with submission_result, response, and
        optionally agent_errors and approved_entries (on failure).
    """
    user_id = state.get("user_id", "")
    approved_entries = list(state.get("approved_entries", []))

    logger.info(
        "Submission Agent: persisting %d entries for user=%s",
        len(approved_entries),
        user_id,
    )

    if not approved_entries:
        logger.warning("Submission Agent: no approved entries to submit for user=%s", user_id)
        return {
            "submission_result": {
                "status": "no_entries",
                "message": "No entries to submit.",
                "timestamp": datetime.now(UTC).isoformat(),
            },
            "response": "There are no approved entries to submit.",
        }

    succeeded: list[dict] = []
    failed: list[dict] = []

    for entry in approved_entries:
        # Preserve the original source from where the entry came (jira, calendar, etc.)
        # Map old source values to new standardized values
        original_source = entry.get("source", "user_input")
        source_mapping = {
            "jira": "jira",
            "calendar": "calendar",
            "teams": "teams_call",
            "teams_call": "teams_call",
            "manual": "user_input",
            "user_input": "user_input",
            "kpi_kra": "kpi_kra",
            "ai_suggested": "user_input",  # Legacy value
            "ai_agent": "user_input",  # Legacy value
            "web": "user_input",  # Legacy value
        }
        mapped_source = source_mapping.get(original_source, "user_input")
        entry_to_persist = {**entry, "source": mapped_source}

        try:
            result = await update_timesheet.ainvoke(
                {"user_id": user_id, "entry": entry_to_persist}
            )
            succeeded.append({**entry_to_persist, "persisted_id": result.get("id")})
            logger.info(
                "Submission Agent: persisted entry '%s' for user=%s",
                entry_to_persist.get("description", "unknown"),
                user_id,
            )

        except ToolExecutionError as e:
            logger.error(
                "Submission Agent: tool execution failed for entry '%s', user=%s: %s",
                entry_to_persist.get("description", "unknown"),
                user_id,
                str(e),
            )
            failed.append({
                "entry": entry_to_persist,
                "error": str(e),
            })

        except Exception as e:
            logger.exception(
                "Submission Agent: unexpected error for entry '%s', user=%s: %s",
                entry_to_persist.get("description", "unknown"),
                user_id,
                str(e),
            )
            failed.append({
                "entry": entry_to_persist,
                "error": f"Unexpected error: {str(e)}",
            })

    # Build response based on results
    total_succeeded = len(succeeded)
    total_failed = len(failed)
    succeeded_hours = sum(e.get("hours", 0) for e in succeeded)

    if total_failed == 0:
        # All entries succeeded (Requirement 7.3)
        confirmation_msg = (
            f"✅ Done! I've submitted {total_succeeded} timesheet "
            f"{'entry' if total_succeeded == 1 else 'entries'} "
            f"totaling {succeeded_hours:.1f} hours."
        )
        return {
            "submission_result": {
                "status": "success",
                "entries_submitted": total_succeeded,
                "total_hours": succeeded_hours,
                "timestamp": datetime.now(UTC).isoformat(),
            },
            "approved_entries": [],
            "response": confirmation_msg,
        }

    elif total_succeeded == 0:
        # All entries failed (Requirement 7.4)
        first_error = failed[0]["error"] if failed else "unknown error"
        failure_msg = (
            f"I wasn't able to save your entries due to: {first_error}. "
            "Your entries are still saved here — would you like me to try again?"
        )
        error_entry = {
            "source": "submission_agent",
            "error": first_error,
            "failed_count": total_failed,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        existing_errors = list(state.get("agent_errors", []))
        existing_errors.append(error_entry)

        return {
            "submission_result": {
                "status": "failed",
                "error": first_error,
                "failed_count": total_failed,
                "timestamp": datetime.now(UTC).isoformat(),
            },
            "approved_entries": approved_entries,  # Retain for retry
            "agent_errors": existing_errors,
            "response": failure_msg,
        }

    else:
        # Partial failure: some succeeded, some failed
        failed_entries = [f["entry"] for f in failed]
        first_error = failed[0]["error"] if failed else "unknown error"
        partial_msg = (
            f"⚠️ Partial submission: {total_succeeded} "
            f"{'entry' if total_succeeded == 1 else 'entries'} "
            f"({succeeded_hours:.1f} hours) submitted successfully, "
            f"but {total_failed} {'entry' if total_failed == 1 else 'entries'} "
            f"failed due to: {first_error}. "
            "Would you like me to retry the failed entries?"
        )
        error_entry = {
            "source": "submission_agent",
            "error": f"Partial failure: {total_failed} entries failed",
            "failed_count": total_failed,
            "succeeded_count": total_succeeded,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        existing_errors = list(state.get("agent_errors", []))
        existing_errors.append(error_entry)

        return {
            "submission_result": {
                "status": "partial",
                "entries_submitted": total_succeeded,
                "entries_failed": total_failed,
                "total_hours_submitted": succeeded_hours,
                "error": first_error,
                "timestamp": datetime.now(UTC).isoformat(),
            },
            "approved_entries": failed_entries,  # Retain only failed entries for retry
            "agent_errors": existing_errors,
            "response": partial_msg,
        }
