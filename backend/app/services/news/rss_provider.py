"""
Standard RSS 2.0 and Atom XML News Ingestion Provider.
Parses published news items from permitted publishers with robust error handling,
HTML tag stripping, and date normalization.
"""

import re
import html
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
import requests

from backend.app.services.news.provider_base import NewsProvider, NewsItem
from backend.app.core.logging import app_logger


def clean_html(raw_html: Optional[str]) -> str:
    """Removes HTML tags and unescapes entities from feed text."""
    if not raw_html:
        return ""
    # Remove script and style elements
    clean = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", raw_html, flags=re.DOTALL | re.IGNORECASE)
    # Remove HTML tags
    clean = re.sub(r"<[^>]+>", " ", clean)
    # Unescape HTML entities (&amp;, &lt;, etc.)
    clean = html.unescape(clean)
    # Collapse consecutive whitespace
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def parse_feed_datetime(date_str: Optional[str]) -> datetime:
    """Parses various RSS and Atom datetime formats into timezone-aware UTC datetime."""
    if not date_str:
        return datetime.now(timezone.utc)
    date_str = date_str.strip()
    # 1. Try RFC 822 / 1123 (Standard RSS 2.0 pubDate, e.g., 'Mon, 12 Nov 2026 09:30:00 +0530')
    try:
        dt = parsedate_to_datetime(date_str)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass

    # 2. Try ISO 8601 (Standard Atom <updated> / <published>)
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass

    return datetime.now(timezone.utc)


class RSSNewsProvider(NewsProvider):
    """Parses permitted RSS 2.0 and Atom feeds."""

    def __init__(
        self,
        source_name: str,
        category: str,
        feed_url: str,
        timeout_seconds: float = 6.0,
    ):
        super().__init__(source_name=source_name, category=category, feed_url=feed_url)
        self.timeout_seconds = timeout_seconds
        self._user_agent = "MarketAnalyzer/0.1.0 (Personal Trading Intelligence Hub; Permitted RSS Ingestion)"

    def fetch_news_with_telemetry(self, limit: int = 20) -> Tuple[List[NewsItem], Optional[int], Optional[str], float]:
        """
        Fetches and parses feed content while capturing HTTP telemetry:
        returns (items, http_status_code, error_message, duration_ms).
        """
        if not self.feed_url:
            return [], None, "No feed URL configured", 0.0

        headers = {
            "User-Agent": self._user_agent,
            "Accept": "application/rss+xml, application/xml, text/xml, application/atom+xml, */*",
        }

        start_time = datetime.now(timezone.utc)
        try:
            resp = requests.get(self.feed_url, headers=headers, timeout=self.timeout_seconds)
            duration_ms = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)

            if resp.status_code != 200:
                err_msg = f"HTTP {resp.status_code}"
                app_logger.warning(
                    "RSS fetch for '{}' failed with status code {}: {}",
                    self.source_name,
                    resp.status_code,
                    self.feed_url,
                )
                return [], resp.status_code, err_msg, duration_ms

            items = self.parse_xml(resp.content, limit=limit)
            return items, resp.status_code, None, duration_ms
        except requests.exceptions.Timeout as exc:
            duration_ms = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)
            return [], None, f"Timeout after {self.timeout_seconds}s: {exc}", duration_ms
        except requests.exceptions.RequestException as exc:
            duration_ms = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)
            return [], None, f"Network error: {exc}", duration_ms
        except Exception as exc:
            duration_ms = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)
            return [], None, f"Unexpected error: {exc}", duration_ms

    def fetch_news(self, limit: int = 20) -> List[NewsItem]:
        """Fetches and parses RSS/Atom feed content."""
        items, _, _, _ = self.fetch_news_with_telemetry(limit=limit)
        return items

    def parse_xml(self, xml_bytes: bytes, limit: int = 20) -> List[NewsItem]:
        """Parses RSS or Atom XML byte payload into normalized NewsItems."""
        items: List[NewsItem] = []
        try:
            root = ET.fromstring(xml_bytes)
        except ET.ParseError as pe:
            app_logger.warning("Failed to parse XML for '{}': {}", self.source_name, pe)
            return []

        # Check for RSS 2.0 (<rss><channel><item>)
        channel = root.find("channel")
        if channel is not None:
            for item in channel.findall("item"):
                if len(items) >= limit:
                    break
                title = clean_html(item.findtext("title") or "")
                link = (item.findtext("link") or "").strip()
                description = clean_html(item.findtext("description") or "")
                pub_date_str = item.findtext("pubDate") or item.findtext("{http://purl.org/dc/elements/1.1/}date")
                guid = (item.findtext("guid") or link or title).strip()

                if not title:
                    continue

                pub_dt = parse_feed_datetime(pub_date_str)
                items.append(
                    NewsItem(
                        title=title,
                        source_name=self.source_name,
                        source_category=self.category,
                        published_at=pub_dt,
                        url=link if link else None,
                        summary=description[:500] if description else None,
                        guid=guid,
                        is_simulated=False,
                    )
                )
            return items

        # Check for Atom (<feed><entry>)
        entries = root.findall("{http://www.w3.org/2005/Atom}entry")
        if not entries:
            entries = root.findall("entry")

        for entry in entries:
            if len(items) >= limit:
                break
            title_node = entry.find("{http://www.w3.org/2005/Atom}title")
            if title_node is None:
                title_node = entry.find("title")
            title = clean_html(title_node.text if title_node is not None else "")

            link = ""
            link_tags = entry.findall("{http://www.w3.org/2005/Atom}link") or entry.findall("link")
            for l_tag in link_tags:
                href = l_tag.get("href")
                if href:
                    link = href.strip()
                    break

            summary_node = entry.find("{http://www.w3.org/2005/Atom}summary")
            if summary_node is None:
                summary_node = entry.find("summary")
            if summary_node is None:
                summary_node = entry.find("{http://www.w3.org/2005/Atom}content")
            if summary_node is None:
                summary_node = entry.find("content")
            summary = clean_html(summary_node.text if summary_node is not None else "")

            updated_node = entry.find("{http://www.w3.org/2005/Atom}published")
            if updated_node is None:
                updated_node = entry.find("published")
            if updated_node is None:
                updated_node = entry.find("{http://www.w3.org/2005/Atom}updated")
            if updated_node is None:
                updated_node = entry.find("updated")
            pub_date_str = updated_node.text if updated_node is not None else None

            id_node = entry.find("{http://www.w3.org/2005/Atom}id")
            if id_node is None:
                id_node = entry.find("id")
            guid = (id_node.text if id_node is not None else link or title).strip()

            if not title:
                continue

            pub_dt = parse_feed_datetime(pub_date_str)
            items.append(
                NewsItem(
                    title=title,
                    source_name=self.source_name,
                    source_category=self.category,
                    published_at=pub_dt,
                    url=link if link else None,
                    summary=summary[:500] if summary else None,
                    guid=guid,
                    is_simulated=False,
                )
            )

        return items

    def health_check(self) -> Dict[str, Any]:
        """Performs a lightweight HTTP HEAD / GET to check feed endpoint availability."""
        if not self.feed_url:
            return {"status": "DISCONNECTED", "latency_ms": None, "error": "No feed URL configured"}
        try:
            start = datetime.now(timezone.utc)
            resp = requests.head(self.feed_url, timeout=self.timeout_seconds, headers={"User-Agent": self._user_agent})
            latency = (datetime.now(timezone.utc) - start).total_seconds() * 1000.0
            if resp.status_code in (200, 301, 302):
                return {"status": "HEALTHY", "latency_ms": round(latency, 1), "error": None}
            return {"status": "DEGRADED", "latency_ms": round(latency, 1), "error": f"HTTP {resp.status_code}"}
        except Exception as exc:
            return {"status": "ERROR", "latency_ms": None, "error": str(exc)}
