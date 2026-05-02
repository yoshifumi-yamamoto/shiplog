"""MCP stdio server exposing Shiplog data tools."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from mcp.server.fastmcp import FastMCP

from db import ShiplogDB

db = ShiplogDB.from_env()
mcp = FastMCP("shiplog")


def _parse_date(value: str | None) -> date | None:
    """Convert ISO date strings to date objects when provided."""
    return date.fromisoformat(value) if value else None


@mcp.tool()
def get_contents(limit: int = 100) -> str:
    """Return recent contents as JSON."""
    return json.dumps(db.get_contents(limit=limit), ensure_ascii=False, default=str)


@mcp.tool()
def get_performance(
    start_date: str | None = None,
    end_date: str | None = None,
    content_id: str | None = None,
) -> str:
    """Return performance rows as JSON."""
    return json.dumps(
        db.get_performance(
            start_date=_parse_date(start_date),
            end_date=_parse_date(end_date),
            content_id=content_id,
        ),
        ensure_ascii=False,
        default=str,
    )


@mcp.tool()
def get_weekly_analysis(limit: int = 52) -> str:
    """Return weekly analysis rows as JSON."""
    return json.dumps(db.get_weekly_analysis(limit=limit), ensure_ascii=False, default=str)


@mcp.tool()
def insert_content(payload: dict[str, Any]) -> str:
    """Insert a content record and return JSON."""
    return json.dumps(db.insert_content(payload), ensure_ascii=False, default=str)


@mcp.tool()
def insert_weekly_analysis(payload: dict[str, Any]) -> str:
    """Insert a weekly analysis record and return JSON."""
    return json.dumps(db.insert_weekly_analysis(payload), ensure_ascii=False, default=str)


if __name__ == "__main__":
    mcp.run(transport="stdio")
