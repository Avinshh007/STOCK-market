"""
Synthetic news test fixtures for offline development, deterministic testing,
and realistic derivative & equity sentiment validation.
Every fixture is explicitly labeled as simulated test data.
"""

from datetime import datetime, timedelta, timezone
from typing import List
from backend.app.services.news.provider_base import NewsItem

NOW = datetime.now(timezone.utc)

SAMPLE_NEWS_FIXTURES: List[NewsItem] = [
    # 1. Earnings (TCS) - Bullish
    NewsItem(
        title="TCS Q3 Net Profit Rises 11.2% YoY to ₹12,430 Crore; Declares ₹28 Dividend",
        source_name="Moneycontrol",
        source_category="Indian financial news",
        published_at=NOW - timedelta(minutes=45),
        url="https://www.moneycontrol.com/news/business/earnings/tcs-q3-results-profit-up-dividend.html",
        summary="India's largest IT exporter Tata Consultancy Services beat Street estimates with an 11.2% YoY net profit rise, led by robust cloud transformation deal wins.",
        guid="SYNTH_FIXTURE_TCS_Q3_001",
        is_simulated=True,
    ),
    # 2. Earnings (Reliance) - Bullish
    NewsItem(
        title="Reliance Industries Jio ARPU Expands to ₹182; Retail EBITDA Surges 17% YoY",
        source_name="Economic Times Markets",
        source_category="Indian financial news",
        published_at=NOW - timedelta(hours=2),
        url="https://economictimes.indiatimes.com/markets/stocks/earnings/reliance-industries-results-telecom-retail.cms",
        summary="Reliance reported resilient quarterly numbers as Jio recorded steady subscriber additions and digital services growth offset softness in O2C petrochemical margins.",
        guid="SYNTH_FIXTURE_RELIANCE_002",
        is_simulated=True,
    ),
    # 3. Earnings (Infosys) - Bearish
    NewsItem(
        title="Infosys Lowers Annual Revenue Guidance to 3.5%; Cites Discretionary Tech Spending Freeze",
        source_name="Mint / Livemint",
        source_category="Indian financial news",
        published_at=NOW - timedelta(hours=3, minutes=15),
        url="https://www.livemint.com/market/stock-market-news/infosys-q3-results-lowers-guidance-discretionary-spend.html",
        summary="Shares of Infosys face selling pressure after management tempered full-year revenue growth projections due to postponed digital transformation budgets in North America.",
        guid="SYNTH_FIXTURE_INFY_003",
        is_simulated=True,
    ),
    # 4. Macro (RBI Policy) - Neutral to Bullish
    NewsItem(
        title="RBI MPC Holds Repo Rate Steady at 6.50%; Affirms Robust Economic Growth Trajectory",
        source_name="CNBC-TV18",
        source_category="Indian financial news",
        published_at=NOW - timedelta(hours=4),
        url="https://www.cnbctv18.com/economy/rbi-monetary-policy-repo-rate-decision-inflation-gdp.html",
        summary="The Reserve Bank of India Monetary Policy Committee voted unanimously to maintain the benchmark repo rate at 6.5%, observing headline inflation aligns toward the 4% target.",
        guid="SYNTH_FIXTURE_RBI_004",
        is_simulated=True,
    ),
    # 5. Regulatory (SEBI Derivative Rules) - Bearish to Neutral
    NewsItem(
        title="SEBI Revises Index Derivative Contract Sizes; Introduces Stricter Intraday Margin Checks",
        source_name="Business Standard",
        source_category="Indian financial news",
        published_at=NOW - timedelta(hours=5),
        url="https://www.business-standard.com/markets/news/sebi-index-derivatives-margin-rules-lot-size.html",
        summary="Markets regulator SEBI notified revised framework for index options and futures to curb retail over-speculation, increasing minimum contract value threshold to ₹15 Lakh.",
        guid="SYNTH_FIXTURE_SEBI_005",
        is_simulated=True,
    ),
    # 6. Global Cues (GIFT Nifty / Wall Street) - Bullish
    NewsItem(
        title="GIFT Nifty Signals Strong Opening with 75-Point Premium Following Wall Street Tech Rally",
        source_name="Investing.com",
        source_category="Global market information",
        published_at=NOW - timedelta(hours=6),
        url="https://www.investing.com/news/stock-market-news/gift-nifty-pre-market-cues-wall-street.html",
        summary="Indian benchmark indices are positioned for an upbeat session as GIFT Nifty futures trade at 24,580, boosted by an overnight surge in the Nasdaq and S&P 500.",
        guid="SYNTH_FIXTURE_GLOBAL_006",
        is_simulated=True,
    ),
    # 7. Institutional Flows (FII / DII) - Bullish
    NewsItem(
        title="FIIs Turn Aggressive Net Buyers of ₹2,845 Crore in Cash Equities; DIIs Absorb Dips",
        source_name="NSE FII/DII Data",
        source_category="Additional sources",
        published_at=NOW - timedelta(hours=7),
        url="https://www.nseindia.com/reports/fii-dii-activity",
        summary="Foreign Institutional Investors registered their highest single-day net buying in two weeks, injecting fresh capital across large-cap private banking and automotive counters.",
        guid="SYNTH_FIXTURE_FIIDII_007",
        is_simulated=True,
    ),
    # 8. Macro / Commodities (Crude Oil) - Bullish for India
    NewsItem(
        title="Brent Crude Drops Below $77 as US Inventory Build Offsets Geopolitical Risk Premium",
        source_name="Reuters India",
        source_category="International financial news",
        published_at=NOW - timedelta(hours=8),
        url="https://www.reuters.com/markets/commodities/brent-crude-eia-inventory-build.html",
        summary="Crude oil benchmarks fell over 2% on Thursday, offering macro relief to net-importer economies like India by alleviating current account and retail inflation pressure.",
        guid="SYNTH_FIXTURE_CRUDE_008",
        is_simulated=True,
    ),
    # 9. Corporate Action / Banking - Bullish
    NewsItem(
        title="HDFC Bank Deposits Surge 14.8% YoY; Credit-Deposit Ratio Improves Substantially",
        source_name="Financial Express",
        source_category="Indian financial news",
        published_at=NOW - timedelta(hours=10),
        url="https://www.financialexpress.com/market/hdfc-bank-q3-business-update-deposits-advances.html",
        summary="HDFC Bank posted encouraging quarterly operational metrics with retail deposit mobilization outpacing credit growth, easing margin compression concerns.",
        guid="SYNTH_FIXTURE_HDFCBANK_009",
        is_simulated=True,
    ),
    # 10. Macro (Inflation) - Bullish
    NewsItem(
        title="India Retail Inflation Drops to 4.75% in October; Food Prices Show Moderate Cooling",
        source_name="NDTV Profit",
        source_category="Indian financial news",
        published_at=NOW - timedelta(hours=12),
        url="https://www.ndtvprofit.com/economy/india-cpi-inflation-october-prints.html",
        summary="Consumer Price Index inflation eased comfortably within the Reserve Bank's tolerance band of 2-6%, reinforcing expectations of a rate cut cycle in early 2027.",
        guid="SYNTH_FIXTURE_CPI_010",
        is_simulated=True,
    ),
]
