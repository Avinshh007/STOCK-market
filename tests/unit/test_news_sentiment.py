"""
Unit tests for Financial Sentiment Analysis and Event Detection Engine.
"""

import pytest
from backend.app.services.news.sentiment_service import SentimentService


def test_bullish_sentiment_classification():
    """Verify strong positive score for bullish financial headlines."""
    title = "TCS Net Profit Surges 15% YoY as Robust Deal Wins Outperform Estimates"
    res = SentimentService.analyze_text(title)

    assert res["sentiment_label"] == "BULLISH"
    assert res["sentiment_score"] > 0.40
    assert "TCS" in res["tagged_entities"]
    assert res["event_category"] == "EARNINGS"


def test_bearish_sentiment_classification():
    """Verify negative score for bearish financial headlines."""
    title = "Infosys Plunges 6% After Slashing Growth Guidance Amid Heavy IT Spending Freeze"
    res = SentimentService.analyze_text(title)

    assert res["sentiment_label"] == "BEARISH"
    assert res["sentiment_score"] < -0.40
    assert "INFY" in res["tagged_entities"]


def test_neutral_sentiment_classification():
    """Verify neutral score for balanced / routine headlines."""
    title = "NSE Releases Trading Holiday Calendar for Next Calendar Year"
    res = SentimentService.analyze_text(title)

    assert res["sentiment_label"] == "NEUTRAL"
    assert -0.15 <= res["sentiment_score"] <= 0.15


def test_negation_handling():
    """Verify negation inverts the sentiment score."""
    # "Profit surges" vs "Profit does not surge"
    pos = SentimentService.analyze_text("Company profit surges sharply")
    neg = SentimentService.analyze_text("Company profit does not surge")

    assert pos["sentiment_score"] > 0
    assert neg["sentiment_score"] <= 0


def test_entity_extraction_multiticker():
    """Verify extraction of multiple Indian equities and index benchmarks."""
    text = "Nifty jumps 150 points as Reliance, HDFC Bank, and Tata Motors lead broader market rally."
    entities = SentimentService.extract_entities(text)

    assert "NIFTY" in entities
    assert "RELIANCE" in entities
    assert "HDFCBANK" in entities
    assert "TATAMOTORS" in entities


def test_event_classification():
    """Verify accurate detection of financial event categories."""
    # Earnings
    assert SentimentService.classify_event("Wipro Q3 PAT and EBITDA margin analysis") == "EARNINGS"
    # Macro
    assert SentimentService.classify_event("RBI MPC maintains repo rate at 6.5% amid cooling inflation") == "MACRO"
    # Regulatory
    assert SentimentService.classify_event("SEBI issues circular revising derivative lot size regulations") == "REGULATORY"
    # Corporate Action
    assert SentimentService.classify_event("ITC announces 1:1 bonus issue and interim dividend") == "CORPORATE_ACTION"
    # Institutional flows
    assert SentimentService.classify_event("FIIs record massive net buying in cash segment") == "INSTITUTIONAL_FLOWS"
    # Global cues
    assert SentimentService.classify_event("GIFT Nifty signals gap up following Wall Street tech rally") == "GLOBAL_CUES"


def test_impact_rating_calculation():
    """Verify high-impact classification for macro and regulatory catalysts."""
    high_res = SentimentService.analyze_text("RBI Governor announces surprise 25 bps repo rate cut")
    assert high_res["impact_rating"] == "HIGH"

    med_res = SentimentService.analyze_text("Midcap IT firm posts modest quarterly profit growth")
    assert med_res["impact_rating"] in ("MEDIUM", "LOW")
