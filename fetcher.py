from __future__ import annotations
import json
import httpx
from config import GAMMA_API, CLOB_API, MARKETS_LIMIT, MIN_VOLUME_24H, MIN_LIQUIDITY

TIMEOUT = httpx.Timeout(15.0)


async def fetch_markets() -> list[dict]:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        r = await client.get(f"{GAMMA_API}/markets", params={
            "limit": MARKETS_LIMIT,
            "active": "true",
            "closed": "false",
            "order": "volume24hr",
            "ascending": "false",
        })
        r.raise_for_status()
        markets = r.json()

    return [m for m in markets if _liquid_enough(m)]


def _liquid_enough(m: dict) -> bool:
    try:
        vol = float(m.get("volume24hr") or 0)
        liq = float(m.get("liquidity") or 0)
        return vol >= MIN_VOLUME_24H and liq >= MIN_LIQUIDITY
    except (TypeError, ValueError):
        return False


async def fetch_orderbook(token_id: str) -> dict | None:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        try:
            r = await client.get(f"{CLOB_API}/orderbook/{token_id}")
            r.raise_for_status()
            return r.json()
        except Exception:
            return None


def extract_prices(market: dict) -> tuple[float, float]:
    """Return (yes_price, no_price) from whichever field the API uses."""
    tokens = market.get("tokens") or []
    if tokens:
        yes = next((t for t in tokens if str(t.get("outcome", "")).lower() == "yes"), None)
        no  = next((t for t in tokens if str(t.get("outcome", "")).lower() == "no"),  None)
        if yes and no:
            return float(yes.get("price", 0.5)), float(no.get("price", 0.5))

    prices = market.get("outcomePrices") or []
    if isinstance(prices, str):
        try:
            prices = json.loads(prices)
        except (json.JSONDecodeError, ValueError):
            prices = []
    if len(prices) >= 2:
        return float(prices[0]), float(prices[1])

    return 0.5, 0.5
