# Market Analyzer — Professional Personal Trading Intelligence

A high-performance personal trading intelligence platform engineered with a decoupled **FastAPI** backend, **Streamlit** dashboard (Version 1), **SQLite** versioned persistence layer, and a dedicated **Market Intelligence Hub**.

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Language** | Python 3.11+ | High-performance async runtime |
| **Backend API** | FastAPI + Uvicorn | Decoupled REST services & websockets |
| **Frontend V1** | Streamlit | Real-time monitoring & intelligence UI |
| **Frontend V2 (Future)** | React | Institutional trading interface |
| **Database** | SQLite (Dev) / PostgreSQL (Prod) | Structured state, audits & registries |
| **Cache & State** | Redis (when required) | Hot state caching & live price buffering |
| **Analytics** | pandas, NumPy, pandas-ta | Quantitative & technical computations |
| **Scheduler** | APScheduler (Celery for scale) | Multi-source scheduled ingestion |
| **AI Intelligence** | Claude API (Anthropic) | Verified financial news summarization |
| **Broker Integration** | Upstox API | Market data feed & gated execution |

---

## 🏛️ 22 Core Architecture Modules

Market Analyzer is architected into 22 decoupled modules:

```text
 1. Upstox Authentication          12. Market Bias Engine
 2. Instrument Master              13. Strategy Framework
 3. Historical Market Data         14. Backtesting Engine
 4. Live Market Feed               15. Risk Management (Risk Gate)
 5. Technical Analysis             16. Paper Trading Engine
 6. Options Analytics              17. Order Execution Gate
 7. Market Structure               18. Position and P&L Tracking
 8. Market Regime Detection        19. Trade Journal
 9. News Intelligence              20. Notification Engine
10. Global Market Cues             21. Quantitative Reporting
11. FII/DII Institutional Flows    22. System Monitoring
```

---

## 📁 Project Directory Structure

```text
proj stocks/
├── backend/
│   └── app/
│       ├── api/
│       │   └── v1/
│       │       ├── endpoints/
│       │       │   ├── health.py            # /health, /health/detailed, /health/db
│       │       │   ├── system.py            # /system/modules, /system/overview
│       │       │   └── intelligence.py      # /intelligence/sources, toggle
│       │       └── api.py                   # Master API router
│       ├── core/
│       │   ├── config.py                    # Pydantic Settings & .env loader
│       │   ├── database.py                  # SQLAlchemy engine & session factory
│       │   ├── exceptions.py                # Domain exception handlers
│       │   └── logging.py                   # Structured Loguru logging
│       ├── db/
│       │   ├── base.py                      # SQLAlchemy Base with all models
│       │   └── init_db.py                   # Database table generator & seeders
│       ├── models/
│       │   ├── system.py                    # ModuleStatus, SystemAuditLog
│       │   └── intelligence.py              # IntelligenceSource registry
│       ├── schemas/
│       │   ├── health.py                    # Health diagnostic schemas
│       │   ├── system.py                    # Module status schemas
│       │   └── intelligence.py              # Source registry schemas
│       ├── services/
│       │   ├── health_service.py            # Latency & subsystem health
│       │   ├── system_service.py            # Module registry management
│       │   └── intelligence_service.py      # Source registry & toggle
│       └── main.py                          # FastAPI master application
├── config/
│   └── .env.example                         # Environment configuration template
├── data/                                    # SQLite database storage
├── frontend/
│   └── streamlit/
│       ├── components/
│       │   ├── header.py                    # Reusable header banner
│       │   └── metrics.py                   # Metric cards & status pills
│       ├── pages/
│       │   ├── 1_📊_System_Monitor.py       # Detailed system & module metrics
│       │   └── 2_📰_Market_Intelligence.py  # Intelligence source registry
│       ├── api_client.py                    # Resilient backend API client
│       ├── app.py                           # Main dashboard page
│       └── config.py                        # Streamlit configuration
├── logs/                                    # Rotated log files
├── scripts/
│   ├── run_backend.py                       # FastAPI launcher
│   ├── run_frontend.py                      # Streamlit launcher
│   └── probe_server.py                      # Live probe verification script
├── tests/
│   ├── conftest.py                          # Pytest fixtures & in-memory test DB
│   └── unit/
│       ├── test_config.py
│       ├── test_database.py
│       ├── test_health_endpoints.py
│       ├── test_intelligence_endpoints.py
│       ├── test_logging.py
│       └── test_system_endpoints.py
├── .env                                     # Local environment file
├── .gitignore
├── pyproject.toml
├── README.md
└── requirements.txt
```

---

## ⚡ Setup & Installation

### 1. Prerequisites
- Python 3.11 or higher
- PowerShell or Bash terminal

### 2. Virtual Environment Setup
```powershell
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `config/.env.example` to `.env` (a safe default development `.env` is already created):
```bash
cp config/.env.example .env
```

---

## 🚀 Running the Application

### Start the FastAPI Backend
```powershell
.\.venv\Scripts\python.exe scripts/run_backend.py
```
- Swagger API Docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health Check: [http://127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health)
- Upstox Auth Status: [http://127.0.0.1:8000/api/v1/upstox/status](http://127.0.0.1:8000/api/v1/upstox/status)
- Instruments Search: [http://127.0.0.1:8000/api/v1/instruments/search?q=NIFTY](http://127.0.0.1:8000/api/v1/instruments/search?q=NIFTY)
- Market Feed Status: [http://127.0.0.1:8000/api/v1/market/status](http://127.0.0.1:8000/api/v1/market/status)
- Market Candles: [http://127.0.0.1:8000/api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m](http://127.0.0.1:8000/api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m)
- WebSocket Streaming: `ws://127.0.0.1:8000/api/v1/market/ws`
- Technical Indicators: [http://127.0.0.1:8000/api/v1/analytics/indicators?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m](http://127.0.0.1:8000/api/v1/analytics/indicators?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m)
- Daily Pivots: [http://127.0.0.1:8000/api/v1/analytics/pivots?instrument_key=NSE_INDEX|Nifty+50](http://127.0.0.1:8000/api/v1/analytics/pivots?instrument_key=NSE_INDEX|Nifty+50)
- Support & Resistance: [http://127.0.0.1:8000/api/v1/analytics/support-resistance?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m](http://127.0.0.1:8000/api/v1/analytics/support-resistance?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m)
- Candlestick Patterns: [http://127.0.0.1:8000/api/v1/analytics/candle-patterns?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m](http://127.0.0.1:8000/api/v1/analytics/candle-patterns?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m)
- Trend Classification: [http://127.0.0.1:8000/api/v1/analytics/trend?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m](http://127.0.0.1:8000/api/v1/analytics/trend?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m)
- Market Structure Overview: [http://127.0.0.1:8000/api/v1/analytics/market-structure?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m](http://127.0.0.1:8000/api/v1/analytics/market-structure?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m)
- Option Chain: [http://127.0.0.1:8000/api/v1/options/chain?underlying_key=NSE_INDEX|Nifty+50](http://127.0.0.1:8000/api/v1/options/chain?underlying_key=NSE_INDEX|Nifty+50)
- Option Greeks: [http://127.0.0.1:8000/api/v1/options/greeks?underlying_key=NSE_INDEX|Nifty+50](http://127.0.0.1:8000/api/v1/options/greeks?underlying_key=NSE_INDEX|Nifty+50)
- Put-Call Ratio: [http://127.0.0.1:8000/api/v1/options/pcr?underlying_key=NSE_INDEX|Nifty+50](http://127.0.0.1:8000/api/v1/options/pcr?underlying_key=NSE_INDEX|Nifty+50)
- Max Pain: [http://127.0.0.1:8000/api/v1/options/max-pain?underlying_key=NSE_INDEX|Nifty+50](http://127.0.0.1:8000/api/v1/options/max-pain?underlying_key=NSE_INDEX|Nifty+50)
- Open Interest Analysis: [http://127.0.0.1:8000/api/v1/options/oi-analysis?underlying_key=NSE_INDEX|Nifty+50](http://127.0.0.1:8000/api/v1/options/oi-analysis?underlying_key=NSE_INDEX|Nifty+50)
- Implied Volatility Skew: [http://127.0.0.1:8000/api/v1/options/iv-analysis?underlying_key=NSE_INDEX|Nifty+50](http://127.0.0.1:8000/api/v1/options/iv-analysis?underlying_key=NSE_INDEX|Nifty+50)
- Multi-Expiry Comparison: [http://127.0.0.1:8000/api/v1/options/expiry-analysis?underlying_key=NSE_INDEX|Nifty+50](http://127.0.0.1:8000/api/v1/options/expiry-analysis?underlying_key=NSE_INDEX|Nifty+50)

### Start the Streamlit Dashboard
```powershell
.\.venv\Scripts\python.exe scripts/run_frontend.py
```
- Streamlit Cockpit: [http://localhost:8501](http://localhost:8501)
  - Page 1: 📊 System Monitor
  - Page 2: 📰 Market Intelligence Hub
  - Page 3: 🔑 Upstox Authentication
  - Page 4: 🎯 Instrument Master
  - Page 5: 📈 Market Data Monitor (Candlestick & Volume Charts, Live Feed)
  - Page 6: 📊 Technical Analysis (Multi-Indicator Overlays, Pivots, S/R Zones & Patterns)
  - Page 7: 🎯 Options Analytics (Option Chain Matrix, Greeks, OI Buildup, Max Pain & Skew)

---

## 🔑 Upstox API Configuration

1. Create a developer account at [Upstox Developer Console](https://account.upstox.com/developer/apps).
2. Create an App with redirect URL:
   `http://127.0.0.1:8000/api/v1/upstox/auth/callback`
3. Update `.env`:
   ```env
   UPSTOX_API_KEY="your_api_key_here"
   UPSTOX_API_SECRET="your_api_secret_here"
   UPSTOX_REDIRECT_URI="http://127.0.0.1:8000/api/v1/upstox/auth/callback"
   ```
4. Open the Streamlit dashboard -> **🔑 Upstox Authentication** -> Click **Connect to Upstox**.
5. Once authenticated, tokens are encrypted at rest with Fernet cryptography and never displayed in plaintext.

---

## 🧪 Running Unit Tests

Run the comprehensive pytest suite:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

All 153 unit and integration tests validate:
- Configuration parsing and CORS policy
- SQLite engine initialization and table seeding
- Health, DB ping, and detailed latency metrics
- 22 architectural modules sequence and statuses
- Market Intelligence Source Registry filtering and toggling
- Domain exception handling and structured logging
- Upstox OAuth token encryption and lifecycle
- Instrument master download, parsing, and full-text search
- Multi-timeframe historical candles and candle resampling
- Simulated live feed WebSocket streaming and staleness tracking
- Data quality validation (OHLC validity, sequence, duplicate rejection)
- Moving averages (EMA 9, 20, 50, 200, SMA 20, 50, 200) with zero look-ahead bias
- Momentum indicators (RSI 14, MACD 12/26/9, ROC 14)
- Volatility (ATR 14, Bollinger Bands 20/2, Annualized Historical Volatility)
- Volume & Trend (VWAP daily reset, RVOL, Supertrend 10/3.0)
- Market Structure (PDH/PDL, PWH/PWL, Classic Floor & Fibonacci Pivots)
- Confirmed Swing Highs/Lows confirmed strictly at bar i + window
- S/R clustering and touch strength scoring
- Opening Range (30m) & Gap Classification (FULL_GAP_UP, PARTIAL_GAP, FLAT)
- Candlestick pattern recognition (Doji, Hammer, Shooting Star, Bullish/Bearish Engulfing)
- Trend classification engine (BULLISH, BEARISH, SIDEWAYS with conviction %)
- All 6 Technical Analysis REST endpoints (/api/v1/analytics/*)
- Black-Scholes European Call and Put theoretical pricing against known benchmarks
- Put-Call Parity exact mathematical validation
- Option Greeks (Delta bounds, Gamma symmetry, calendar-day Theta, 1% Vega, 1% Rho)
- Edge-case handling (expired T=0, zero volatility, deep ITM/OTM)
- Numerical Implied Volatility (IV) solver accuracy & arbitrage bounds
- Modular NSE Tuesday Expiry Calendar Provider with holiday shifting to previous trading days
- Year-boundary expiry transitions (Dec 2026 -> Jan 2027) and Instrument Master fallback
- European-style exercise mechanism (CE/PE) and physical delivery documentation for stock options
- Configurable contract specifications (lot size, tick size, freeze quantity, strike step)
- Heuristic Put-Call Ratio with configurable thresholds and safe division-by-zero handling
- Max Pain theoretical intrinsic payout calculation with contract count vs underlying quantity ($Q = \text{OI} \times \text{lot\_size}$) and tie-breaking closest to spot
- Neutral derivative buildup classifications (Price/OI joint direction)
- SQLite persistence of OptionChainSnapshot, OptionOIHistory, OptionGreek
- All Options Analytics REST endpoints (/api/v1/options/*)
- Permitted financial news source registry (20 configured sources across Indian, International, Global & Additional categories)
- Separation of registry entry from actual operational status (`OPERATIONAL`, `PENDING_LICENSE`, `AUTH_REQUIRED`)
- Modular RSS 2.0 and Atom XML news ingestion engine with HTML tag stripping and RFC 822/ISO 8601 date parsing
- Domain-specific financial NLP sentiment scoring engine (-1.0 to +1.0) with negation & intensifier handling
- Indian market entity recognition (NIFTY, BANKNIFTY, RELIANCE, TCS, INFY, HDFCBANK, RBI, SEBI, etc.)
- Corporate event classification (EARNINGS, MACRO, REGULATORY, CORPORATE_ACTION, INSTITUTIONAL_FLOWS, GLOBAL_CUES)
- Composite Market News Sentiment Index (-100 to +100) and entity sentiment leaderboard
- Deduplication and SQLite persistence of NewsArticle and MarketEvent models
- All News Intelligence REST endpoints (/api/v1/news/*)

---

## 🔒 Development Safety Rules & Boundaries

1. **Independent Risk Gate**: Order execution is completely decoupled from dashboard analytics. All future real or paper orders must pass an independent pre-trade risk filter.
2. **Data Integrity**: Real and simulated data are strictly partitioned. No mock market data will ever be presented as real.
3. **No Paywall / Bot Bypassing**: News and market data are ingested strictly through permitted RSS feeds, official APIs, or licensed endpoints.
