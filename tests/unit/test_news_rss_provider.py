"""
Unit tests for RSS 2.0 and Atom XML News Ingestion Provider.
Validates XML parsing, HTML tag stripping, date parsing, and resilience.
"""

import pytest
from datetime import datetime, timezone
from backend.app.services.news.rss_provider import (
    RSSNewsProvider,
    clean_html,
    parse_feed_datetime,
)

SAMPLE_RSS_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
    <channel>
        <title>Moneycontrol Top News</title>
        <link>https://www.moneycontrol.com</link>
        <description>Latest market updates</description>
        <item>
            <title><![CDATA[Reliance Q3 Net Profit Surges 15% YoY]]></title>
            <link>https://www.moneycontrol.com/news/reliance-q3-profit-surges</link>
            <description><![CDATA[<p>Reliance Industries reported <b>strong</b> operational gains across retail &amp; telecom.</p>]]></description>
            <pubDate>Thu, 12 Nov 2026 09:30:00 +0530</pubDate>
            <guid>MC_NEWS_REL_12345</guid>
        </item>
        <item>
            <title>TCS Beats Estimates With 10% Margin Expansion</title>
            <link>https://www.moneycontrol.com/news/tcs-beats-estimates</link>
            <description>Tata Consultancy Services posted resilient numbers.</description>
            <pubDate>Thu, 12 Nov 2026 08:00:00 +0530</pubDate>
            <guid>MC_NEWS_TCS_67890</guid>
        </item>
    </channel>
</rss>
"""

SAMPLE_ATOM_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
    <title>Reuters Markets Wire</title>
    <link href="https://www.reuters.com"/>
    <updated>2026-11-12T04:00:00Z</updated>
    <entry>
        <title>Global crude prices plunge as inventory expands</title>
        <link href="https://www.reuters.com/markets/crude-oil-drops"/>
        <id>urn:uuid:reuters-oil-001</id>
        <published>2026-11-12T03:30:00Z</published>
        <summary>Oil markets weakened on Thursday following US inventory build.</summary>
    </entry>
</feed>
"""


def test_clean_html_strips_tags_and_unescapes():
    """Verify HTML cleanup, tag stripping, and entity unescaping."""
    raw = "<p>Nifty <b>surges</b> past 24,500 &amp; Sensex rallies &gt; 500 pts!</p>"
    cleaned = clean_html(raw)
    assert "<b>" not in cleaned
    assert "<p>" not in cleaned
    assert "&amp;" not in cleaned
    assert "Nifty surges past 24,500 & Sensex rallies > 500 pts!" == cleaned


def test_parse_feed_datetime_rfc822():
    """Verify parsing of standard RFC 822 pubDate string."""
    date_str = "Thu, 12 Nov 2026 09:30:00 +0530"
    dt = parse_feed_datetime(date_str)
    assert dt.year == 2026
    assert dt.month == 11
    assert dt.day == 12
    assert dt.tzinfo is not None
    # 09:30 IST is 04:00 UTC
    assert dt.hour == 4


def test_parse_feed_datetime_iso8601():
    """Verify parsing of ISO 8601 / Atom updated string."""
    date_str = "2026-11-12T04:00:00Z"
    dt = parse_feed_datetime(date_str)
    assert dt.year == 2026
    assert dt.hour == 4
    assert dt.tzinfo is not None


def test_rss_xml_parsing():
    """Verify standard RSS 2.0 extraction."""
    provider = RSSNewsProvider("Moneycontrol", "Indian financial news", "https://example.com/rss")
    items = provider.parse_xml(SAMPLE_RSS_XML, limit=10)

    assert len(items) == 2
    assert items[0].title == "Reliance Q3 Net Profit Surges 15% YoY"
    assert items[0].source_name == "Moneycontrol"
    assert "strong operational gains" in items[0].summary
    assert items[0].guid == "MC_NEWS_REL_12345"
    assert items[0].is_simulated is False


def test_atom_xml_parsing():
    """Verify Atom feed extraction."""
    provider = RSSNewsProvider("Reuters India", "International financial news", "https://example.com/atom")
    items = provider.parse_xml(SAMPLE_ATOM_XML, limit=10)

    assert len(items) == 1
    assert "Global crude prices plunge" in items[0].title
    assert items[0].source_name == "Reuters India"
    assert items[0].guid == "urn:uuid:reuters-oil-001"


def test_malformed_xml_handling():
    """Verify resilience against malformed / corrupt XML."""
    provider = RSSNewsProvider("CorruptFeed", "Indian financial news", "https://example.com/bad")
    items = provider.parse_xml(b"<not valid xml", limit=10)
    assert items == []
