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

from web3 import Web3

CMC_URL = "https://pro-api.coinmarketcap.com/v2/cryptocurrency/quotes/latest?slug=flare"
DEFILLAMA_URL = "https://api.llama.fi/overview/fees/flare?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true"
DEFILLAMA_REVENUE_URL = DEFILLAMA_URL + "&dataType=dailyRevenue"
RPC_URL = "https://flare-api.flare.network/ext/C/rpc"
CONTRACT_REGISTRY = "0xaD67FE66660Fb8dFE9d6b1b4240d8650e30F6019"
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


REGISTRY_ABI = [{"inputs": [{"name": "_name", "type": "string"}], "name": "getContractAddressByName",
                 "outputs": [{"name": "", "type": "address"}], "stateMutability": "view", "type": "function"}]
ASSET_MANAGER_ABI = [{"inputs": [], "name": "fAsset", "outputs": [{"name": "", "type": "address"}],
                      "stateMutability": "view", "type": "function"}]
ERC20_ABI = [
    {"inputs": [], "name": "totalSupply", "outputs": [{"name": "", "type": "uint256"}],
     "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}],
     "stateMutability": "view", "type": "function"},
]


def onchain():
    """Read FXRP supply from Flare's RPC. Addresses come from the on-chain registry, not hardcoded."""
    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 30}))
    registry = w3.eth.contract(address=Web3.to_checksum_address(CONTRACT_REGISTRY), abi=REGISTRY_ABI)
    am_addr = registry.functions.getContractAddressByName("AssetManagerFXRP").call()
    am = w3.eth.contract(address=am_addr, abi=ASSET_MANAGER_ABI)
    fxrp_addr = am.functions.fAsset().call()
    token = w3.eth.contract(address=fxrp_addr, abi=ERC20_ABI)
    decimals = token.functions.decimals().call()
    supply = token.functions.totalSupply().call()
    return {
        "fxrp_address": fxrp_addr,
        "fxrp_minted": supply / 10 ** decimals,
        "fxrp_deployed": None,
        "flr_burned_total": None,
        "fire_balance_flr": None,
        "note": "FXRP minted read on-chain. Deployed, burned and FIRE balance still need contract addresses.",
    }


def main():
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    out = {
        "updated_at": now,
        "cmc": cmc(),
        "defillama_flare": defillama(),
        "onchain": onchain(),
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
