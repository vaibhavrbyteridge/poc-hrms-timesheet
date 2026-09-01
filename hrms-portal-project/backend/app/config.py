"""Application configuration using Pydantic settings with environment variable validation.

The system will fail to start if any required environment variable is missing (Req 15.3).
"""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings validated from environment variables.

    All required fields must be set as environment variables.
    The application will fail to start with a clear error message
    if any required variable is missing.
    """

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/timesheet.db",
        description="Database connection URL (default: SQLite at ./data/timesheet.db)",
    )

    # Authentication
    jwt_secret_key: str = Field(
        ...,
        description="Secret key used for signing JWT tokens",
    )
    jwt_algorithm: str = Field(
        default="HS256",
        description="Algorithm used for JWT token encoding",
    )
    jwt_expiry_minutes: int = Field(
        default=60,
        description="JWT token expiry time in minutes",
    )

    # Microsoft Entra ID
    entra_client_id: str = Field(
        ...,
        description="Microsoft Entra ID application (client) ID",
    )
    entra_client_secret: str = Field(
        ...,
        description="Microsoft Entra ID client secret",
    )
    entra_tenant_id: str = Field(
        ...,
        description="Microsoft Entra ID tenant ID",
    )

    # Jira
    jira_base_url: str = Field(
        ...,
        description="Jira instance base URL (e.g. https://company.atlassian.net)",
    )
    jira_api_token: str = Field(
        ...,
        description="Jira API token for authentication",
    )
    jira_user_email: str = Field(
        ...,
        description="Email associated with the Jira API token",
    )

    # Groq
    groq_api_key: str = Field(
        ...,
        description="Groq API key for LLM reasoning",
    )
    groq_model: str = Field(
        default="openai/gpt-oss-120b",
        description="Groq model for complex reasoning tasks. GPT-OSS 120B is recommended for structured output and reasoning.",
    )
    groq_model_fast: str = Field(
        default="openai/gpt-oss-20b",
        description="Groq model for fast, simple tasks like intent classification. GPT-OSS 20B offers ~1000 tok/s.",
    )

    # Microsoft Graph
    ms_graph_client_id: str = Field(
        ...,
        description="Microsoft Graph application (client) ID",
    )
    ms_graph_client_secret: str = Field(
        ...,
        description="Microsoft Graph client secret",
    )
    ms_graph_tenant_id: str = Field(
        ...,
        description="Microsoft Graph tenant ID",
    )
    ms_graph_base_url: str = Field(
        default="https://graph.microsoft.com/v1.0",
        description="Microsoft Graph API base URL. Use the real Graph URL for production.",
    )
    ms_graph_redirect_uri: str = Field(
        default="http://localhost:8080/api/microsoft/auth/callback",
        description="OAuth2 redirect URI registered in the Entra app for the delegated auth-code flow.",
    )
    ms_graph_scopes: str = Field(
        default="User.Read Calendars.Read Mail.Read offline_access",
        description="Space-separated Microsoft Graph delegated scopes requested during OAuth.",
    )
    ms_graph_post_login_redirect: str = Field(
        default="http://localhost:4000/",
        description="Frontend URL to redirect the user to after OAuth callback completes.",
    )

    @property
    def ms_graph_scopes_list(self) -> list[str]:
        """Parse space-separated Graph scopes into a list."""
        return [s.strip() for s in self.ms_graph_scopes.split() if s.strip()]

    @property
    def ms_graph_is_mock(self) -> bool:
        """True when the configured Graph base URL points at a local mock service.

        When False (real Graph), the app must never fall back to mock data and
        must use real delegated OAuth tokens.
        """
        url = (self.ms_graph_base_url or "").lower()
        return "localhost" in url or "127.0.0.1" in url

    @property
    def ms_graph_authority(self) -> str:
        """Entra authority URL for the configured tenant."""
        return f"https://login.microsoftonline.com/{self.ms_graph_tenant_id}"

    # Teams-HRMS Integration (optional - with defaults for local dev)
    bot_callback_url: str = Field(
        default="http://localhost:8003/api/proactive",
        description="Bot Service callback URL for proactive messages",
    )
    bot_auth_token: str = Field(
        default="mock-bot-token",
        description="Bearer token for Bot Framework authentication",
    )

    # CORS
    allowed_origins: str = Field(
        default="http://localhost:3000",
        description="Comma-separated list of allowed CORS origins",
    )

    # Application
    app_name: str = Field(
        default="AI Timesheet Compliance Assistant",
        description="Application display name",
    )
    debug: bool = Field(
        default=False,
        description="Enable debug mode (do not use in production)",
    )

    # Bcrypt
    bcrypt_work_factor: int = Field(
        default=12,
        description="Bcrypt hashing work factor (minimum 12)",
    )

    @property
    def allowed_origins_list(self) -> list[str]:
        """Parse comma-separated allowed origins into a list."""
        return [origin.strip() for origin in self.allowed_origins.split(",")]

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


def get_settings() -> Settings:
    """Create and return validated settings.

    Raises:
        pydantic_settings.ValidationError: If any required environment variable is missing.
            The error message will indicate which variable(s) are not set.
    """
    return Settings()
