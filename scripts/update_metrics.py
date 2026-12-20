"""Hourly collector for the FLR tracker.

Writes data/metrics.json. Secrets come from environment variables only:
  CMC_API_KEY  - CoinMarketCap Basic (free) key, stored as a GitHub Actions secret.

Sources:
  - CoinMarketCap: FLR price, market cap, circulating and total supply.
  - DefiLlama (no key): Flare fee and revenue totals.
  - On-chain (Flare RPC, no key): placeholders until contract addresses are confirmed.
"""
import json
import os
import datetime as dt
import urllib.request

CMC_URL = "https://pro-api.coinmarketcap.com/v2/cryptocurrency/quotes/latest?slug=flare"
DEFILLAMA_URL = "https://api.llama.fi/overview/fees/flare?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true"
DEFILLAMA_REVENUE_URL = DEFILLAMA_URL + "&dataType=dailyRevenue"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "metrics.json")


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def cmc():
    key = os.environ["CMC_API_KEY"]
    data = get_json(CMC_URL, {"Accept": "application/json", "X-CMC_PRO_API_KEY": key})
    coin = next(iter(data["data"].values()))
    if isinstance(coin, list):
        coin = coin[0]
    q = coin["quote"]["USD"]
    return {
        "price_usd": q["price"],
        "market_cap_usd": q["market_cap"],
        "circulating_supply": coin["circulating_supply"],
        "total_supply": coin["total_supply"],
        "source_time": q.get("last_updated"),
    }


def defillama():
    fees = get_json(DEFILLAMA_URL)
    rev = get_json(DEFILLAMA_REVENUE_URL)
    return {
        "fees_24h_usd": fees.get("total24h"),
        "fees_7d_usd": fees.get("total7d"),
        "fees_30d_usd": fees.get("total30d"),
        "revenue_24h_usd": rev.get("total24h"),
        "revenue_7d_usd": rev.get("total7d"),
        "revenue_30d_usd": rev.get("total30d"),
    }


def main():
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    out = {
        "updated_at": now,
        "cmc": cmc(),
        "defillama_flare": defillama(),
        "onchain": {
            "fxrp_minted": None,
            "fxrp_deployed": None,
            "flr_burned_total": None,
            "fire_balance_flr": None,
            "note": "Pending: contract addresses to be confirmed against Flare developer docs.",
        },
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
