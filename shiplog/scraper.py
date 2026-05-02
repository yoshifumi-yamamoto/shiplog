"""Scraping utilities for note, X, and LinkedIn analytics."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config import settings
from db import ShiplogDB

logger = logging.getLogger(__name__)


def _safe_int(value: str | None) -> int:
    """Parse integers that may include commas or compact suffixes."""
    if not value:
        return 0
    normalized = value.strip().lower().replace(",", "")
    multipliers = {"k": 1_000, "m": 1_000_000}
    if normalized[-1:] in multipliers:
        return int(float(normalized[:-1]) * multipliers[normalized[-1]])
    digits = "".join(ch for ch in normalized if ch.isdigit() or ch == "-")
    return int(digits) if digits else 0


def _safe_date(value: str | None) -> date | None:
    """Parse common date strings into date objects."""
    if not value:
        return None
    patterns = ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%b %d, %Y", "%Y年%m月%d日")
    for pattern in patterns:
        try:
            return datetime.strptime(value.strip(), pattern).date()
        except ValueError:
            continue
    logger.warning("Could not parse date value: %s", value)
    return None


@dataclass
class NoteArticleMetrics:
    """Normalized note article metrics payload."""

    title: str
    url: str
    published_date: date | None
    pv: int
    likes: int
    comments: int


class BrowserFactory:
    """Construct selenium drivers with shared options."""

    @staticmethod
    def create() -> WebDriver:
        options = Options()
        if settings.headless_browser:
            options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--window-size=1440,1280")
        return webdriver.Chrome(options=options)


class ShiplogScraper:
    """Collect metrics from supported publishing platforms."""

    def __init__(self, db: ShiplogDB | None = None) -> None:
        self.db = db or ShiplogDB.from_env()

    def scrape_note(self, account_url: str | None = None) -> list[NoteArticleMetrics]:
        """Fetch note article cards from a public account page."""
        target_url = account_url or settings.note_base_url
        if not target_url:
            raise ValueError("NOTE_BASE_URL or account_url is required for note scraping.")

        response = requests.get(target_url, timeout=20)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        articles: list[NoteArticleMetrics] = []
        for card in soup.select("article, .o-timelineNote__item, .m-card"):
            title_el = card.select_one("h3, h4, .m-card__title, .o-noteContentText__title")
            link_el = card.select_one("a[href]")
            if not title_el or not link_el:
                continue

            metric_text = card.get_text(" ", strip=True)
            articles.append(
                NoteArticleMetrics(
                    title=title_el.get_text(strip=True),
                    url=link_el["href"],
                    published_date=_safe_date(_extract_by_keywords(metric_text, ["公開", "投稿日"])),
                    pv=_safe_int(_extract_by_keywords(metric_text, ["PV", "view"])),
                    likes=_safe_int(_extract_by_keywords(metric_text, ["スキ", "like"])),
                    comments=_safe_int(_extract_by_keywords(metric_text, ["コメント", "comment"])),
                )
            )
        return articles

    def scrape_x(self) -> list[dict[str, Any]]:
        """Log into X analytics and collect post metrics."""
        with BrowserFactory.create() as driver:
            self._login_x(driver)
            driver.get(settings.x_analytics_url)
            self._wait_for_page(driver, "[data-testid='AppTabBar_Home_Link'], table")

            rows: list[dict[str, Any]] = []
            for row in driver.find_elements(By.CSS_SELECTOR, "table tbody tr"):
                cells = row.find_elements(By.CSS_SELECTOR, "td")
                if len(cells) < 5:
                    continue
                rows.append(
                    {
                        "title": cells[0].text[:120],
                        "impressions": _safe_int(cells[1].text),
                        "likes": _safe_int(cells[2].text),
                        "shares": _safe_int(cells[3].text),
                        "clicks": _safe_int(cells[4].text),
                    }
                )

            followers = self._extract_single_metric(driver, "Followers")
            measured_date = date.today().isoformat()
            for row in rows:
                row["followers_delta"] = 0
                row["measured_date"] = measured_date
                row["follower_count"] = followers
            return rows

    def scrape_linkedin(self) -> dict[str, int]:
        """Log into LinkedIn analytics and collect account-level metrics."""
        with BrowserFactory.create() as driver:
            self._login_linkedin(driver)
            driver.get(settings.linkedin_analytics_url)
            self._wait_for_page(driver, "body")
            return {
                "impressions": self._extract_single_metric(driver, "Impressions"),
                "likes": self._extract_single_metric(driver, "Reactions"),
                "comments": self._extract_single_metric(driver, "Comments"),
                "followers": self._extract_single_metric(driver, "Followers"),
                "profile_views": self._extract_single_metric(driver, "Profile views"),
            }

    def sync_note_performance(self, account_url: str | None = None) -> list[dict[str, Any]]:
        """Scrape note and persist rows to contents/performance tables."""
        persisted: list[dict[str, Any]] = []
        for article in self.scrape_note(account_url):
            content = self.db.find_content_by_url(article.url)
            if content is None:
                content = self.db.insert_content(
                    {
                        "title": article.title,
                        "platform": "note",
                        "phase": None,
                        "core_message": None,
                        "published_date": article.published_date.isoformat() if article.published_date else None,
                        "status": "published",
                        "tags": [],
                        "next_idea": None,
                        "url": article.url,
                    }
                )

            persisted.append(
                self.db.upsert_performance(
                    {
                        "content_id": content["id"],
                        "measured_date": date.today().isoformat(),
                        "impressions": article.pv,
                        "likes": article.likes,
                        "comments": article.comments,
                        "shares": 0,
                        "clicks": 0,
                        "followers_delta": 0,
                    }
                )
            )
        return persisted

    def _login_x(self, driver: WebDriver) -> None:
        """Authenticate to X with provided credentials."""
        if not settings.x_username or not settings.x_password:
            raise ValueError("X_USERNAME and X_PASSWORD must be configured.")

        driver.get("https://x.com/i/flow/login")
        self._wait_for_page(driver, "input")
        inputs = driver.find_elements(By.TAG_NAME, "input")
        if not inputs:
            raise RuntimeError("X login page did not render expected inputs.")
        inputs[0].send_keys(settings.x_username)
        inputs[0].submit()
        time.sleep(2)
        password_input = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.NAME, "password"))
        )
        password_input.send_keys(settings.x_password)
        password_input.submit()
        time.sleep(3)

    def _login_linkedin(self, driver: WebDriver) -> None:
        """Authenticate to LinkedIn with provided credentials."""
        if not settings.linkedin_username or not settings.linkedin_password:
            raise ValueError("LINKEDIN_USERNAME and LINKEDIN_PASSWORD must be configured.")

        driver.get("https://www.linkedin.com/login")
        WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.ID, "username"))).send_keys(
            settings.linkedin_username
        )
        driver.find_element(By.ID, "password").send_keys(settings.linkedin_password)
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(3)

    def _extract_single_metric(self, driver: WebDriver, label: str) -> int:
        """Find a metric card based on visible label text."""
        selectors = [
            f"//*[contains(text(), '{label}')]/following::*[self::span or self::div][1]",
            f"//*[contains(@aria-label, '{label}')]",
        ]
        for selector in selectors:
            try:
                element = driver.find_element(By.XPATH, selector)
                return _safe_int(element.text)
            except NoSuchElementException:
                continue
        logger.warning("Metric label not found: %s", label)
        return 0

    def _wait_for_page(self, driver: WebDriver, selector: str, timeout: int = 20) -> None:
        """Wait until a CSS selector exists on the page."""
        try:
            WebDriverWait(driver, timeout).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, selector))
            )
        except TimeoutException as exc:
            raise RuntimeError(f"Timed out waiting for selector: {selector}") from exc


def _extract_by_keywords(text: str, keywords: list[str]) -> str | None:
    """Extract a token following a keyword from free text."""
    for keyword in keywords:
        idx = text.lower().find(keyword.lower())
        if idx == -1:
            continue
        chunk = text[idx : idx + 40]
        tokens = chunk.replace(":", " ").split()
        for token in tokens[1:]:
            if any(char.isdigit() for char in token):
                return token
    return None
