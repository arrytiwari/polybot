from __future__ import annotations
import asyncio
import json
import time
from datetime import datetime

import httpx

from config import POLL_INTERVAL
from fetcher import fetch_markets, fetch_orderbook, extract_prices
from analyzer import analyze
from formatter import to_api_signal

# In-memory price history: market_id → [(timestamp, yes_price), ...]
_price_history: dict[str, list[tuple[float, float]]] = {}


async def _fetch_orderbooks(markets: list[dict]) -> dict[str, dict | None]:
    """Fetch YES-side order books for the top 20 markets concurrently."""
    top = markets[:20]
    results: dict[str, dict | None] = {}

    async def _get(token_id: str) -> None:
        results[token_id] = await fetch_orderbook(token_id)

    tasks = []
    for m in top:
        tokens = m.get("tokens") or []
        yes_id = next(
            (t.get("token_id") for t in tokens if str(t.get("outcome", "")).lower() == "yes"),
            None,
        )
        if yes_id:
            tasks.append(_get(yes_id))

    await asyncio.gather(*tasks, return_exceptions=True)
    return results


def _update_price_history(markets: list[dict]) -> None:
    now = time.time()
    cutoff = now - 86_400  # keep 24h
    for m in markets:
        mid = m.get("id")
        if not mid:
            continue
        yes_p, _ = extract_prices(m)
        history = _price_history.setdefault(mid, [])
        history.append((now, yes_p))
        _price_history[mid] = [(t, p) for t, p in history if t >= cutoff]


def _print_signal(sig: dict, idx: int) -> None:
    bar = "█" * (sig["buy_percent"] // 10) + "░" * (10 - sig["buy_percent"] // 10)
    print(f"\n  [{idx}] {sig['emoji']}  {sig['label']}  ·  {sig['type_label']}")
    print(f"       {sig['asset']}")
    print(f"       {sig['signal_strength']}  [{bar}] {sig['buy_percent']}%")
    for k, v in sig["key_levels"].items():
        print(f"       {k}: {v}")
    print(f"       ↳ {sig['ai_insight']}")


async def run() -> None:
    scan = 0
    print("\n" + "═" * 62)
    print("  POLYMARKET SIGNAL BOT")
    print("  Edges: spread_arb · orderbook_spread · momentum · volume_spike")
    print("═" * 62 + "\n")

    while True:
        scan += 1
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"[{ts}]  Scan #{scan} — fetching markets …")

        try:
            markets    = await fetch_markets()
            orderbooks = await _fetch_orderbooks(markets)
            _update_price_history(markets)

            edges   = analyze(markets, orderbooks, _price_history)
            signals = [to_api_signal(e) for e in edges]

            if signals:
                print(f"  🎯  {len(signals)} signal(s) found")
                for i, s in enumerate(signals, 1):
                    _print_signal(s, i)
                # Also dump full JSON for downstream consumption
                with open("signals_output.json", "w") as f:
                    json.dump(signals, f, indent=2)
                print(f"\n  Full JSON → signals_output.json")
            else:
                print(f"  No signals this scan  (markets checked: {len(markets)})")

        except httpx.HTTPError as exc:
            print(f"  HTTP error: {exc}")
        except Exception as exc:
            print(f"  Error: {exc}")

        print(f"\n  Next scan in {POLL_INTERVAL}s …\n")
        await asyncio.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    asyncio.run(run())
