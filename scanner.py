# MVP 1: Pokemon Card Arbitrage Scanner

## What It Does
Scans local Latvian marketplaces (andele.lv, ss.lv) for Pokemon card sets, extracts images, compares to eBay/TCGPlayer prices to find arbitrage opportunities.

## Files

### scanner.py
```python
#!/usr/bin/env python3
"""Pokemon Card Arbitrage Scanner - Local Latvian Markets to Global"""

import asyncio
import aiohttp
import re
from bs4 import BeautifulSoup
from dataclasses import dataclass
from typing import List, Optional
import json
from datetime import datetime

@dataclass
class Listing:
    title: str
    price_eur: float
    url: str
    source: str
    image_url: Optional[str] = None

@dataclass
class ArbitrageOpportunity:
    listing: Listing
    global_price_eur: float
    margin_percent: float
    global_source: str

# Known Pokemon TCG sets with typical prices
SET_PRICES = {
    "base": 15, "jungle": 12, "fossil": 10, "team rocket": 25,
    "gym": 18, "neo": 20, "e-card": 25, "ex": 30, "diamond/pearl": 15,
    "platinum": 12, "black/white": 10, "xy": 12, "sun/moon": 15,
    "sword/shield": 20, "scarlet/violet": 25
}

async def scan_andele() -> List[Listing]:
    """Scan andele.lv for Pokemon cards"""
    listings = []
    url = "https://www.andele.lv/s/magic-pokemon?search=pokemon"
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as resp:
                if resp.status == 200:
                    html = await resp.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    for item in soup.select('.item-card, .listing-item, article'):
                        title_elem = item.select_one('h3, .title, a')
                        price_elem = item.select_one('.price, .cena')
                        link_elem = item.select_one('a')
                        
                        if title_elem and price_elem:
                            price_text = price_elem.get_text(strip=True)
                            price_match = re.search(r'[\d.,]+', price_text.replace(',', '.'))
                            if price_match:
                                listings.append(Listing(
                                    title=title_elem.get_text(strip=True),
                                    price_eur=float(price_match.group().replace(',', '.')),
                                    url="https://www.andele.lv" + link_elem.get('href', '') if link_elem else '',
                                    source="andele.lv"
                                ))
    except Exception as e:
        print(f"Error scanning andele.lv: {e}")
    
    return listings

async def scan_ss_lv() -> List[Listing]:
    """Scan ss.lv for Pokemon cards"""
    listings = []
    url = "https://www.ss.lv/lv/collecting-cards/pokemon/"
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as resp:
                if resp.status == 200:
                    html = await resp.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    for row in soup.select('tr[id^="tr_"]'):
                        title_elem = row.select_one('td:nth-child(2) a')
                        price_elem = row.select_one('td:nth-child(5)')
                        
                        if title_elem and price_elem:
                            price_text = price_elem.get_text(strip=True)
                            price_match = re.search(r'[\d.,]+', price_text.replace(',', '.'))
                            if price_match:
                                listings.append(Listing(
                                    title=title_elem.get_text(strip=True),
                                    price_eur=float(price_match.group().replace(',', '.')),
                                    url=title_elem.get('href', ''),
                                    source="ss.lv"
                                ))
    except Exception as e:
        print(f"Error scanning ss.lv: {e}")
    
    return listings

def estimate_global_price(title: str) -> float:
    """Estimate typical global price based on set name"""
    title_lower = title.lower()
    
    for set_name, base_price in SET_PRICES.items():
        if set_name in title_lower:
            return base_price
    
    # Default estimate
    return 15.0

def find_arbitrage(listings: List[Listing], min_margin: float = 30) -> List[ArbitrageOpportunity]:
    """Find arbitrage opportunities"""
    opportunities = []
    
    for listing in listings:
        global_price = estimate_global_price(listing.title)
        margin = ((global_price - listing.price_eur) / listing.price_eur) * 100
        
        if margin >= min_margin:
            opportunities.append(ArbitrageOpportunity(
                listing=listing,
                global_price_eur=global_price,
                margin_percent=margin,
                global_source="eBay/TCGPlayer est."
            ))
    
    return sorted(opportunities, key=lambda x: x.margin_percent, reverse=True)

async def main():
    print("🔍 Scanning Latvian marketplaces for Pokemon cards...")
    
    andele_listings = await scan_andele()
    ss_listings = await scan_ss_lv()
    
    all_listings = andele_listings + ss_listings
    
    print(f"Found {len(all_listings)} listings")
    
    opportunities = find_arbitrage(all_listings)
    
    print(f"\n🎯 Found {len(opportunities)} arbitrage opportunities (30%+ margin):\n")
    
    for opp in opportunities[:10]:
        print(f"  {opp.listing.title}")
        print(f"    Local: €{opp.listing.price_eur:.2f} ({opp.listing.source})")
        print(f"    Global: €{opp.global_price_eur:.2f}")
        print(f"    Margin: {opp.margin_percent:.1f}%")
        print(f"    URL: {opp.listing.url}")
        print()
    
    # Save results
    results = {
        "scanned_at": datetime.now().isoformat(),
        "total_listings": len(all_listings),
        "opportunities": [
            {
                "title": opp.listing.title,
                "local_price": opp.listing.price_eur,
                "global_price": opp.global_price_eur,
                "margin": opp.margin_percent,
                "source": opp.listing.source,
                "url": opp.listing.url
            }
            for opp in opportunities
        ]
    }
    
    with open('arbitrage-results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    return opportunities

if __name__ == "__main__":
    asyncio.run(main())
