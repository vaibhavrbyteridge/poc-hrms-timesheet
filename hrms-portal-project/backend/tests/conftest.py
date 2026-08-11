"""Shared test fixtures and configuration for the backend test suite.

Provides monkeypatches for service integrations that require external
infrastructure (Redis, Jira API, etc.) so unit tests can run without
a full environment.
"""

import sys

import pytest


@pytest.fixture(autouse=True)
def patch_jira_tool_fetch(monkeypatch):
    """Patch the internal _fetch_jira_tickets to return an empty list.

    This ensures tests that invoke the get_jira_tickets tool (directly or
    via the context retriever) don't require Redis or a live Jira API.
    Tests that specifically test JiraService should use their own fixtures.
    """
    # Import the module directly (not the tool object which shares the name)
    import importlib
    jira_tool_module = importlib.import_module("app.agent.tools.get_jira_tickets")

    async def _stub_fetch(user_id: str, days: int) -> list[dict]:
        return []

    monkeypatch.setattr(
        jira_tool_module,
        "_fetch_jira_tickets",
        _stub_fetch,
    )
