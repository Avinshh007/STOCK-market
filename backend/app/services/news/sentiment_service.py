"""
Financial Sentiment Analysis & Event Detection Engine.
Tailored for Indian equity and derivative markets with financial NLP lexicons,
entity extraction, corporate event classification, and Claude API integration hooks.
"""

import re
import json
from typing import Dict, List, Tuple, Optional, Any
from backend.app.core.config import settings
from backend.app.core.logging import app_logger

# Domain-specific financial sentiment lexicons calibrated for Indian equities & indices
BULLISH_LEXICON: Dict[str, float] = {
    "rally": 0.8,
    "rallies": 0.8,
    "surge": 0.85,
    "surges": 0.85,
    "soar": 0.9,
    "soars": 0.9,
    "jump": 0.8,
    "jumps": 0.8,
    "gain": 0.6,
    "gains": 0.6,
    "profit": 0.7,
    "profits": 0.7,
    "outperform": 0.85,
    "outperformed": 0.85,
    "upgrade": 0.8,
    "upgrades": 0.8,
    "upgraded": 0.8,
    "buy": 0.65,
    "record high": 0.95,
    "all-time high": 0.95,
    "expansion": 0.6,
    "expands": 0.6,
    "beat": 0.8,
    "beats": 0.8,
    "beating": 0.8,
    "growth": 0.65,
    "dividend": 0.6,
    "bullish": 0.85,
    "inflows": 0.75,
    "cooling": 0.65,
    "eases": 0.65,
    "easing": 0.65,
    "upside": 0.75,
    "robust": 0.7,
    "strong": 0.6,
    "relief": 0.6,
    "optimism": 0.7,
    "breakout": 0.8,
    "net buyer": 0.8,
    "net buyers": 0.8,
    "recovery": 0.65,
    "rebound": 0.7,
    "improves": 0.65,
    "improving": 0.65,
    "premium": 0.6,
}

BEARISH_LEXICON: Dict[str, float] = {
    "plunge": -0.85,
    "plunges": -0.85,
    "slump": -0.85,
    "slumps": -0.85,
    "crash": -0.95,
    "crashes": -0.95,
    "drop": -0.6,
    "drops": -0.6,
    "fall": -0.6,
    "falls": -0.6,
    "loss": -0.75,
    "losses": -0.75,
    "downgrade": -0.85,
    "downgrades": -0.85,
    "downgraded": -0.85,
    "sell": -0.65,
    "selloff": -0.9,
    "drag": -0.65,
    "drags": -0.65,
    "miss": -0.8,
    "misses": -0.8,
    "missed": -0.8,
    "lowers": -0.75,
    "lowering": -0.75,
    "probe": -0.8,
    "probes": -0.8,
    "scrutiny": -0.7,
    "fraud": -0.95,
    "penalty": -0.8,
    "bearish": -0.85,
    "outflows": -0.75,
    "cut": -0.6,
    "cuts": -0.6,
    "curb": -0.65,
    "curbs": -0.65,
    "weak": -0.65,
    "weakness": -0.65,
    "inflation spike": -0.75,
    "risk": -0.5,
    "risks": -0.5,
    "default": -0.95,
    "freeze": -0.7,
    "softness": -0.6,
    "deficit": -0.65,
    "pressure": -0.6,
    "selling pressure": -0.8,
    "tumble": -0.8,
    "tumbles": -0.8,
    "headwinds": -0.65,
}

NEGATION_TOKENS = {"not", "no", "never", "neither", "hardly", "barely", "fails", "failed", "unlikely"}
INTENSIFIER_TOKENS = {
    "sharply": 1.35,
    "significantly": 1.3,
    "substantially": 1.25,
    "heavily": 1.3,
    "massively": 1.4,
    "aggressively": 1.3,
    "slightly": 0.6,
    "modestly": 0.7,
}

# Entity extraction dictionary: {Pattern: Canonical Symbol}
ENTITY_PATTERNS = [
    (r"\b(nifty|nifty 50|nifty50)\b", "NIFTY"),
    (r"\b(bank nifty|banknifty|nifty bank)\b", "BANKNIFTY"),
    (r"\b(sensex|bse sensex)\b", "SENSEX"),
    (r"\b(reliance|reliance industries|ril|jio)\b", "RELIANCE"),
    (r"\b(tcs|tata consultancy services)\b", "TCS"),
    (r"\b(infosys|infy)\b", "INFY"),
    (r"\b(hdfc bank|hdfcbank|hdfc)\b", "HDFCBANK"),
    (r"\b(icici bank|icicibank)\b", "ICICIBANK"),
    (r"\b(tata motors|tatamotors)\b", "TATAMOTORS"),
    (r"\b(state bank of india|sbi|sbin)\b", "SBIN"),
    (r"\b(itc|itc limited)\b", "ITC"),
    (r"\b(bharti airtel|airtel|bhartiartl)\b", "BHARTIARTL"),
    (r"\b(larsen & toubro|l&t|lt)\b", "LT"),
    (r"\b(rbi|reserve bank of india|monetary policy committee|mpc)\b", "RBI"),
    (r"\b(sebi|securities and exchange board of india)\b", "SEBI"),
    (r"\b(fii|fiis|foreign institutional investors)\b", "FII"),
    (r"\b(dii|diis|domestic institutional investors)\b", "DII"),
    (r"\b(gift nifty|giftnifty)\b", "GIFT_NIFTY"),
    (r"\b(brent crude|crude oil|wti)\b", "CRUDE_OIL"),
    (r"\b(federal reserve|us fed|fomc)\b", "FED"),
]

# Event detection keywords
EVENT_PATTERNS = [
    ("EARNINGS", [r"\b(q1|q2|q3|q4|quarterly|net profit|revenue|pat|ebitda|margin|financial results|earnings|guidance)\b"]),
    ("MACRO", [r"\b(inflation|cpi|wpi|gdp|iip|repo rate|monetary policy|mpc|interest rate|fiscal deficit|trade balance)\b"]),
    ("REGULATORY", [r"\b(sebi|rbi circular|investigation|penalty|ban|margin rules|lot size|compliance|court|order)\b"]),
    ("CORPORATE_ACTION", [r"\b(dividend|stock split|bonus issue|buyback|merger|acquisition|demerger|rights issue)\b"]),
    ("INSTITUTIONAL_FLOWS", [r"\b(fii|fiis|dii|diis|foreign institutional|net buyer|net buyers|net buying|net seller|net sellers|net selling|block deal|bulk deal|institutional flows|inflow|inflows|outflow|outflows)\b"]),
    ("GLOBAL_CUES", [r"\b(wall street|nasdaq|s&p 500|dow jones|crude oil|brent|gift nifty|us yields|dollar index)\b"]),
]


class SentimentService:
    """Financial sentiment, entity extraction, and corporate event classifier."""

    @classmethod
    def analyze_text(cls, title: str, summary: Optional[str] = None) -> Dict[str, Any]:
        """
        Analyzes headline and summary:
        Returns sentiment score (-1.0 to 1.0), label (BULLISH/BEARISH/NEUTRAL),
        confidence, impact rating, primary entity, tagged entities, and event category.
        """
        full_text = f"{title}. {summary or ''}".lower()
        words = re.findall(r"\b[a-z\-]+\b", full_text)

        score = 0.0
        matches = 0
        negate_next = False
        multiplier = 1.0

        i = 0
        n = len(words)
        while i < n:
            word = words[i]

            # Check two-word phrases first (e.g., 'record high', 'net buyer', 'inflation spike')
            if i + 1 < n:
                phrase = f"{word} {words[i+1]}"
                if phrase in BULLISH_LEXICON:
                    val = BULLISH_LEXICON[phrase] * multiplier * (-1.0 if negate_next else 1.0)
                    score += val
                    matches += 1
                    negate_next = False
                    multiplier = 1.0
                    i += 2
                    continue
                elif phrase in BEARISH_LEXICON:
                    val = BEARISH_LEXICON[phrase] * multiplier * (-1.0 if negate_next else 1.0)
                    score += val
                    matches += 1
                    negate_next = False
                    multiplier = 1.0
                    i += 2
                    continue

            # Check intensifiers
            if word in INTENSIFIER_TOKENS:
                multiplier = INTENSIFIER_TOKENS[word]
                i += 1
                continue

            # Check negations
            if word in NEGATION_TOKENS:
                negate_next = True
                i += 1
                continue

            # Single word tokens
            if word in BULLISH_LEXICON:
                val = BULLISH_LEXICON[word] * multiplier * (-1.0 if negate_next else 1.0)
                score += val
                matches += 1
                negate_next = False
                multiplier = 1.0
            elif word in BEARISH_LEXICON:
                val = BEARISH_LEXICON[word] * multiplier * (-1.0 if negate_next else 1.0)
                score += val
                matches += 1
                negate_next = False
                multiplier = 1.0

            i += 1

        # Normalize score into [-1.0, 1.0]
        if matches > 0:
            norm_score = max(-1.0, min(1.0, round(score / (matches ** 0.6), 2)))
            confidence = min(0.95, round(0.5 + (0.1 * min(matches, 5)), 2))
        else:
            norm_score = 0.0
            confidence = 0.40

        # Sentiment label thresholding
        if norm_score >= 0.15:
            sentiment_label = "BULLISH"
        elif norm_score <= -0.15:
            sentiment_label = "BEARISH"
        else:
            sentiment_label = "NEUTRAL"

        # Entity Extraction
        entities = cls.extract_entities(full_text)
        primary_entity = entities[0] if entities else None

        # Event Classification
        event_category = cls.classify_event(full_text)

        # Impact Rating
        impact = cls.calculate_impact(full_text, entities, event_category, abs(norm_score))

        return {
            "sentiment_score": norm_score,
            "sentiment_label": sentiment_label,
            "confidence": confidence,
            "impact_rating": impact,
            "primary_entity": primary_entity,
            "tagged_entities": entities,
            "event_category": event_category,
        }

    @staticmethod
    def extract_entities(text: str) -> List[str]:
        """Identifies mentioned tickers and market benchmarks in text."""
        found = []
        for pattern, symbol in ENTITY_PATTERNS:
            if re.search(pattern, text, flags=re.IGNORECASE):
                if symbol not in found:
                    found.append(symbol)
        return found

    @staticmethod
    def classify_event(text: str) -> str:
        """Categorizes financial event type."""
        for category, patterns in EVENT_PATTERNS:
            for p in patterns:
                if re.search(p, text, flags=re.IGNORECASE):
                    return category
        return "GENERAL_MARKET"

    @staticmethod
    def calculate_impact(text: str, entities: List[str], event_cat: str, score_magnitude: float) -> str:
        """Determines event significance (HIGH, MEDIUM, LOW)."""
        # Critical market-wide catalysts
        high_impact_keywords = [r"\b(rbi\b|repo rate|monetary policy|sebi order|gdp|inflation print|merger|default)\b"]
        for p in high_impact_keywords:
            if re.search(p, text, flags=re.IGNORECASE):
                return "HIGH"

        if event_cat in ("MACRO", "REGULATORY") or (event_cat == "EARNINGS" and any(e in ["NIFTY", "RELIANCE", "TCS", "HDFCBANK"] for e in entities)):
            return "HIGH"

        if score_magnitude >= 0.50 or len(entities) >= 2 or event_cat in ("EARNINGS", "INSTITUTIONAL_FLOWS", "GLOBAL_CUES"):
            return "MEDIUM"

        return "LOW"

    @classmethod
    def synthesize_with_claude_ai(cls, headlines: List[str]) -> Optional[str]:
        """
        Uses Claude API (Anthropic) for executive financial summarization when API key is configured.
        Falls back gracefully when key is absent.
        """
        api_key = settings.ANTHROPIC_API_KEY
        if not api_key:
            return None

        try:
            import requests

            prompt = (
                "You are an institutional trading intelligence AI. Summarize the following Indian and global financial "
                "news headlines into 3 concise bullet points highlighting key market drivers, sector impacts, and market bias:\n\n"
                + "\n".join(f"- {h}" for h in headlines[:15])
            )

            headers = {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            payload = {
                "model": settings.CLAUDE_MODEL,
                "max_tokens": 300,
                "messages": [{"role": "user", "content": prompt}],
            }

            resp = requests.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload, timeout=8.0)
            if resp.status_code == 200:
                data = resp.json()
                content = data.get("content", [])
                if content and isinstance(content, list):
                    return content[0].get("text")
        except Exception as exc:
            app_logger.warning("Claude API summarization request skipped: {}", exc)

        return None
