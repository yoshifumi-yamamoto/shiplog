"""Application configuration for Shiplog."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Container for environment-driven application settings."""

    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_key: str = os.getenv("SUPABASE_KEY", "")
    x_username: str = os.getenv("X_USERNAME", "")
    x_password: str = os.getenv("X_PASSWORD", "")
    linkedin_username: str = os.getenv("LINKEDIN_USERNAME", "")
    linkedin_password: str = os.getenv("LINKEDIN_PASSWORD", "")
    note_username: str = os.getenv("NOTE_USERNAME", "")
    headless_browser: bool = os.getenv("HEADLESS_BROWSER", "true").lower() == "true"
    note_base_url: str = os.getenv("NOTE_BASE_URL", "")
    x_analytics_url: str = os.getenv("X_ANALYTICS_URL", "https://analytics.twitter.com/")
    linkedin_analytics_url: str = os.getenv(
        "LINKEDIN_ANALYTICS_URL",
        "https://www.linkedin.com/analytics/",
    )

    def validate_supabase(self) -> None:
        """Raise when required Supabase credentials are not configured."""
        if not self.supabase_url or not self.supabase_key:
            raise ValueError("SUPABASE_URL and SUPABASE_KEY must be configured.")


settings = Settings()
