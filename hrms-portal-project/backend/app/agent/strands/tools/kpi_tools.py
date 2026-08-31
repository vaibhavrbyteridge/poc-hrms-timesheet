"""KPI/KRA-related Strands tools.

Tool for retrieving KPI/KRA progress data.
"""

import logging

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.kpi")


@tool
def retrieve_kpi_data() -> str:
    """Retrieve KPI/KRA progress for the current quarter.

    Use this tool when the user asks about:
    - Their KPIs or KRAs
    - Performance goals
    - Quarterly objectives
    - KPI progress or completion

    Returns:
        A formatted string showing KPI progress including total KPIs,
        completed count, mandatory status, days remaining, and pending items.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    logger.info("retrieve_kpi_data called for user=%s", user_id)
    
    try:
        kpi_data = run_async(
            _fetch_kpi_data(str(user_id))
        )
        
        if not kpi_data or not kpi_data.get("has_active_quarter"):
            return "No active KPI quarter found. KPI tracking is not currently configured."
        
        if kpi_data.get("error"):
            return f"Unable to retrieve KPI data: {kpi_data['error']}"
        
        # Format KPI data
        lines = []
        
        quarter_name = kpi_data.get("quarter_name", "Current Quarter")
        deadline = kpi_data.get("deadline", "N/A")
        days_remaining = kpi_data.get("days_remaining", 0)
        
        # Header
        lines.append(f"**🎯 KPI Progress — {quarter_name}**\n")
        
        # Progress summary
        total = kpi_data.get("total_kpis", 0)
        completed = kpi_data.get("completed_kpis", 0)
        progress = kpi_data.get("progress_percentage", 0)
        status = kpi_data.get("status", "Unknown")
        
        # Progress bar
        filled = int(progress / 10)
        bar = "█" * filled + "░" * (10 - filled)
        lines.append(f"  [{bar}] {progress}% ({completed}/{total} KPIs)")
        lines.append(f"  Status: **{status}** | Deadline: {deadline} ({days_remaining} days left)\n")
        
        # Mandatory KPIs
        mandatory_total = kpi_data.get("mandatory_total", 0)
        mandatory_completed = kpi_data.get("mandatory_completed", 0)
        
        lines.append(f"**📌 Mandatory KPIs** ({mandatory_completed}/{mandatory_total} completed)")
        
        # Show completed mandatory
        mandatory_done = mandatory_total - len(kpi_data.get("incomplete_mandatory", []))
        if mandatory_done > 0:
            # We don't have the titles of completed ones, just show count
            pass
        
        incomplete_mandatory = kpi_data.get("incomplete_mandatory", [])
        if incomplete_mandatory:
            for kpi_title in incomplete_mandatory:
                lines.append(f"  ⬜ {kpi_title}")
        
        if mandatory_completed > 0:
            lines.append(f"  ✅ {mandatory_completed} completed")
        lines.append("")
        
        # Optional KPIs
        incomplete_optional = kpi_data.get("incomplete_optional", [])
        optional_total = total - mandatory_total
        optional_completed = completed - mandatory_completed
        
        lines.append(f"**📋 Optional KPIs** ({optional_completed}/{optional_total} completed)")
        if incomplete_optional:
            for kpi_title in incomplete_optional[:5]:
                lines.append(f"  ⬜ {kpi_title}")
            if len(incomplete_optional) > 5:
                lines.append(f"  ... and {len(incomplete_optional) - 5} more")
        if optional_completed > 0:
            lines.append(f"  ✅ {optional_completed} completed")
        lines.append("")
        
        # Warning / recommendation
        lines.append("───────────────────────────")
        if status in ("At Risk", "Behind") and incomplete_mandatory:
            lines.append(f"⚠️ **Action needed:** {len(incomplete_mandatory)} mandatory KPI(s) pending with {days_remaining} days remaining.")
        elif incomplete_mandatory:
            lines.append(f"💡 Focus on completing remaining {len(incomplete_mandatory)} mandatory KPI(s) before the quarter ends.")
        else:
            lines.append("✅ All mandatory KPIs are completed! Great progress.")
        lines.append("───────────────────────────")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error("Failed to retrieve KPI data: %s", e, exc_info=True)
        return f"Unable to retrieve KPI data: {str(e)}"


async def _fetch_kpi_data(user_id: str) -> dict:
    """Internal function to fetch KPI data using existing tool."""
    from app.agent.tools.retrieve_kpi_data import retrieve_kpi_data as _retrieve
    return await _retrieve(user_id)
