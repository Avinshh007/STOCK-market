"""
Diagnostic audit script to probe all 20 intelligence sources directly.
Records exact HTTP status code, response headers, latency, XML/JSON parsing,
and actual articles retrieved without fallback fixtures.
"""

import sys
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import requests
import json
from datetime import datetime, timezone
from backend.app.core.database import SessionLocal
from backend.app.models.intelligence import IntelligenceSource
from backend.app.services.news.rss_provider import RSSNewsProvider

def audit_sources():
    db = SessionLocal()
    sources = db.query(IntelligenceSource).order_by(IntelligenceSource.id).all()
    
    results = []
    
    headers = {
        "User-Agent": "MarketAnalyzer/0.1.0 (Personal Research & Market Intelligence Hub; Educational Prototype)",
        "Accept": "application/rss+xml, application/xml, text/xml, application/atom+xml, application/json, */*",
    }
    
    print(f"Auditing {len(sources)} sources at {datetime.now(timezone.utc).isoformat()}...\n")
    
    for s in sources:
        item = {
            "id": s.id,
            "name": s.source_name,
            "category": s.category,
            "access_method": s.access_method,
            "endpoint": s.endpoint_or_feed_url,
            "auth_required": s.auth_required,
            "auth_type": s.auth_type,
            "license_notes": s.license_notes,
            "configured_operational_status": s.operational_status,
            "http_status": None,
            "latency_ms": None,
            "articles_fetched": 0,
            "error": None,
            "evidence_verdict": None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        
        if not s.endpoint_or_feed_url:
            item["error"] = "No endpoint URL configured"
            item["evidence_verdict"] = "REGISTRY_ONLY"
            results.append(item)
            continue
            
        if s.auth_required:
            # Source requires commercial credentials or active session
            item["error"] = f"Requires credentials ({s.auth_type}): {s.license_notes}"
            if "license" in (s.license_notes or "").lower() or s.operational_status == "PENDING_LICENSE":
                item["evidence_verdict"] = "PENDING_LICENSE"
            else:
                item["evidence_verdict"] = "AUTH_REQUIRED"
            results.append(item)
            continue
            
        # Try probing the endpoint
        start = datetime.now(timezone.utc)
        try:
            resp = requests.get(s.endpoint_or_feed_url, headers=headers, timeout=8.0)
            dur = (datetime.now(timezone.utc) - start).total_seconds() * 1000.0
            item["http_status"] = resp.status_code
            item["latency_ms"] = round(dur, 1)
            
            if resp.status_code == 200:
                if "xml" in resp.headers.get("content-type", "").lower() or resp.content.strip().startswith(b"<"):
                    provider = RSSNewsProvider(s.source_name, s.category, s.endpoint_or_feed_url)
                    articles = provider.parse_xml(resp.content, limit=15)
                    item["articles_fetched"] = len(articles)
                    if len(articles) > 0:
                        item["evidence_verdict"] = "OPERATIONAL (Verified Ingestion)"
                    else:
                        item["evidence_verdict"] = "DEGRADED (200 OK but 0 items parsed)"
                        item["error"] = "XML returned 0 parsed items"
                elif "json" in resp.headers.get("content-type", "").lower() or resp.content.strip().startswith(b"{") or resp.content.strip().startswith(b"["):
                    item["evidence_verdict"] = "OPERATIONAL (JSON API 200 OK)"
                else:
                    item["evidence_verdict"] = "DEGRADED (Unexpected Content-Type)"
                    item["error"] = f"Content-Type: {resp.headers.get('content-type')}"
            else:
                item["error"] = f"HTTP {resp.status_code}"
                item["evidence_verdict"] = f"TEMPORARILY_UNAVAILABLE ({resp.status_code})"
        except requests.exceptions.Timeout:
            item["error"] = "Connection timed out (8.0s)"
            item["evidence_verdict"] = "TEMPORARILY_UNAVAILABLE (Timeout)"
        except Exception as exc:
            item["error"] = str(exc)
            item["evidence_verdict"] = "TEMPORARILY_UNAVAILABLE (Network/SSL)"
            
        results.append(item)
        print(f"[{item['id']:2d}] {item['name'][:25]:25s} | Method: {item['access_method'][:15]:15s} | HTTP: {str(item['http_status']):4s} | Items: {item['articles_fetched']:2d} | Verdict: {item['evidence_verdict']}")
        
    db.close()
    
    with open("scripts/audit_sources_output.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    audit_sources()
