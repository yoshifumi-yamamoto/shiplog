"""Supabase data access helpers for Shiplog."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from supabase import Client, create_client

from config import settings


@dataclass
class ShiplogDB:
    """Thin repository layer around Supabase tables."""

    client: Client

    @classmethod
    def from_env(cls) -> "ShiplogDB":
        """Create a database client from environment variables."""
        settings.validate_supabase()
        return cls(create_client(settings.supabase_url, settings.supabase_key))

    def get_contents(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return recent content records."""
        response = (
            self.client.table("contents")
            .select("*")
            .order("published_date", desc=True)
            .limit(limit)
            .execute()
        )
        return response.data or []

    def get_performance(
        self,
        start_date: date | None = None,
        end_date: date | None = None,
        content_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return performance rows filtered by date range and content id."""
        query = self.client.table("performance").select("*, contents(title, platform, phase)")
        if start_date:
            query = query.gte("measured_date", start_date.isoformat())
        if end_date:
            query = query.lte("measured_date", end_date.isoformat())
        if content_id:
            query = query.eq("content_id", content_id)
        response = query.order("measured_date", desc=True).execute()
        return response.data or []

    def get_weekly_analysis(self, limit: int = 52) -> list[dict[str, Any]]:
        """Return recent weekly analysis rows."""
        response = (
            self.client.table("weekly_analysis")
            .select("*, contents!weekly_analysis_top_content_id_fkey(title, platform)")
            .order("week_start", desc=True)
            .limit(limit)
            .execute()
        )
        return response.data or []

    def insert_content(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Insert a content row and return the created record."""
        response = self.client.table("contents").insert(payload).execute()
        return (response.data or [None])[0]

    def insert_weekly_analysis(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Insert a weekly analysis row and return the created record."""
        response = self.client.table("weekly_analysis").insert(payload).execute()
        return (response.data or [None])[0]

    def upsert_performance(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Upsert a performance row by content/date and return the stored record."""
        response = (
            self.client.table("performance")
            .upsert(payload, on_conflict="content_id,measured_date")
            .execute()
        )
        return (response.data or [None])[0]

    def find_content_by_url(self, url: str) -> dict[str, Any] | None:
        """Return the first content row matching the given URL."""
        response = self.client.table("contents").select("*").eq("url", url).limit(1).execute()
        rows = response.data or []
        return rows[0] if rows else None
