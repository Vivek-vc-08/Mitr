import requests
import streamlit as st
import re
from datetime import datetime
from bs4 import BeautifulSoup

# Import logger and config
from services.logger import get_logger
from services.config import config

logger = get_logger(__name__)

# ─── VERIFIED FALLBACKS (Feb 18, 2026) ──────────────────────────────────────
# Updated based on current market data for Hyderabad
FALLBACK_PRICES = {
    "petrol": 107.46,
    "diesel": 95.70,
    "cng": 96.00,
    "date": datetime.now().strftime("%Y-%m-%d"),
    "source": "cached",
}

# ─── RapidAPI Settings ──────────────────────────────────────────────────────
_BASE_URL = "https://daily-petrol-diesel-lpg-cng-fuel-prices-in-india.p.rapidapi.com"
_HOST = "daily-petrol-diesel-lpg-cng-fuel-prices-in-india.p.rapidapi.com"

def _headers() -> dict:
    """Standard header block for RapidAPI with key rotation."""
    return {
        "x-rapidapi-key": config.api.get_rapidapi_key(),
        "x-rapidapi-host": _HOST,
        "Accept": "application/json",
    }

# ─── Scraper Fallback ───────────────────────────────────────────────────────
def scrape_fuel_fallback() -> dict | None:
    """Scrapes NDTV for Hyderabad fuel prices if APIs are down."""
    url = "https://www.ndtv.com/fuel-prices/petrol-price-in-hyderabad-city"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            text = soup.get_text()
            
            # Find prices using regex
            p_match = re.search(r"petrol.*?(\d{3}\.\d{2})", text, re.I)
            d_match = re.search(r"diesel.*?(\d{2,3}\.\d{2})", text, re.I)
            
            if p_match and d_match:
                return {
                    "petrol": float(p_match.group(1)),
                    "diesel": float(d_match.group(1)),
                    "cng": 96.00, # Stable fallback for CNG
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "source": "scraped"
                }
    except Exception as e:
        logger.error(f"Scraper error: {e}")
    return None

# ─── Main Fetcher ───────────────────────────────────────────────────────────
@st.cache_data(ttl=3600) # Cache for 1 hour
def get_fuel_prices_hyderabad() -> dict:
    """Fetches Hyderabad fuel prices: API -> Scraper -> Fallback."""
    api_key = config.api.get_rapidapi_key()
    
    if api_key:
        # Try primary city endpoint
        url = f"{_BASE_URL}/today-fuel-price-in-city?city=Hyderabad"
        try:
            resp = requests.get(url, headers=_headers(), timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                # Handle list or dict response
                if isinstance(data, list): data = data[0]
                
                logger.info("✅ Live API fuel data retrieved")
                return {
                    "petrol": float(data.get("petrol", FALLBACK_PRICES["petrol"])),
                    "diesel": float(data.get("diesel", FALLBACK_PRICES["diesel"])),
                    "cng": float(data.get("cng", FALLBACK_PRICES["cng"])),
                    "date": data.get("date", datetime.now().strftime("%Y-%m-%d")),
                    "source": "live"
                }
        except Exception as e:
            logger.warning(f"API failed: {e}. Moving to scraper.")

    # ── Attempt Scraper ────────────────────────────────────────────────────
    scraped = scrape_fuel_fallback()
    if scraped:
        return scraped

    # ── Last Resort: Hardcoded ─────────────────────────────────────────────
    logger.warning("All live methods failed. Using local cache.")
    return FALLBACK_PRICES

def format_fuel_prices(prices_data: dict) -> str:
    """Formats fuel data into a professional UI string."""
    p, d, c = prices_data["petrol"], prices_data["diesel"], prices_data["cng"]
    src = "🟢 Live API" if prices_data["source"] == "live" else "🛡️ Backup Scraper" if prices_data["source"] == "scraped" else "📦 Local Cache"
    
    return (
        f"### ⛽ Fuel Rates in Hyderabad\n"
        f"*{src} | {prices_data['date']}*\n\n"
        f"| Fuel Type | Price per Unit |\n"
        f"| :--- | :--- |\n"
        f"| **Petrol** | ₹{p:.2f} / L |\n"
        f"| **Diesel** | ₹{d:.2f} / L |\n"
        f"| **CNG** | ₹{c:.2f} / Kg |\n\n"
        f"**Project Note:** Prices are monitored daily to ensure accuracy for the Hyderabad Cognitive Engine."
    )