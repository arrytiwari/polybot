from __future__ import annotations
import time
from dataclasses import dataclass
from fetcher import extract_prices
from config import (
    SPREAD_ARB_THRESHOLD,
    ORDERBOOK_SPREAD_THRESHOLD,
    MOMENTUM_THRESHOLD,
    MOMENTUM_WINDOW_SEC,
    VOLUME_SPIKE_MULTIPLIER,
)


@dataclass
class Edge:
    edge_type: str          # spread_arb | orderbook_spread | momentum | volume_spike
    market: dict
    signal_strength: str    # Strong Buy | Buy | Neutral | Sell | Strong Sell
    buy_percent: int        # 0-100 bullish conviction
    key_levels: dict
    indicator_data: dict
    ai_insight: str
    timeframe: str


def check_spread_arb(market: dict) -> Edge | None:
    """YES + NO should sum to ~1.0. Deviation > threshold = mispricing."""
    yes_p, no_p = extract_prices(market)
    if _is_near_resolved(yes_p):
        return None
    total = yes_p + no_p

    if abs(total - 1.0) < SPREAD_ARB_THRESHOLD:
        return None

    deviation = abs(total - 1.0)
    is_cheap = total < 1.0  # buy both sides → guaranteed profit

    strength = "Strong Buy" if deviation > 0.08 else "Buy"
    conviction = min(100, int(50 + deviation * 500))

    if is_cheap:
        insight = (
            f"YES ({yes_p:.0%}) + NO ({no_p:.0%}) = {total:.0%}. "
            f"Both sides are underpriced — buying both locks in a {deviation:.1%} riskless spread before fees."
        )
        label_detail = "Both Sides Underpriced"
    else:
        insight = (
            f"YES ({yes_p:.0%}) + NO ({no_p:.0%}) = {total:.0%}. "
            f"Both sides are overpriced by {deviation:.1%} — shorting or avoiding this market."
        )
        strength = "Sell"
        conviction = max(0, int(50 - deviation * 500))
        label_detail = "Both Sides Overpriced"

    return Edge(
        edge_type="spread_arb",
        market=market,
        signal_strength=strength,
        buy_percent=conviction,
        key_levels={
            "YES Price": f"{yes_p:.2%}",
            "NO Price":  f"{no_p:.2%}",
            "Total":     f"{total:.2%}",
            "Gap":       f"{deviation:.2%}",
        },
        indicator_data={
            "Edge":    label_detail,
            "Vol 24H": f"${float(market.get('volume24hr', 0)):,.0f}",
        },
        ai_insight=insight,
        timeframe="Real-time",
    )


def check_orderbook_spread(market: dict, orderbook: dict | None) -> Edge | None:
    """Wide bid-ask spread = market-making opportunity."""
    if not orderbook:
        return None

    bids = orderbook.get("bids") or []
    asks = orderbook.get("asks") or []
    if not bids or not asks:
        return None

    try:
        best_bid = max(float(b["price"]) for b in bids)
        best_ask = min(float(a["price"]) for a in asks)
    except (KeyError, ValueError, TypeError):
        return None

    spread = best_ask - best_bid
    if spread < ORDERBOOK_SPREAD_THRESHOLD:
        return None

    yes_p, _ = extract_prices(market)
    mid = (best_bid + best_ask) / 2
    conviction = min(100, int(50 + spread * 500))

    return Edge(
        edge_type="orderbook_spread",
        market=market,
        signal_strength="Buy" if spread > 0.07 else "Neutral",
        buy_percent=conviction,
        key_levels={
            "Best Bid":  f"{best_bid:.2%}",
            "Best Ask":  f"{best_ask:.2%}",
            "Mid":       f"{mid:.2%}",
            "Spread":    f"{spread:.2%}",
        },
        indicator_data={
            "Edge":     "Market Making",
            "Vol 24H":  f"${float(market.get('volume24hr', 0)):,.0f}",
        },
        ai_insight=(
            f"Order book shows a {spread:.1%} bid-ask gap (bid {best_bid:.0%} / ask {best_ask:.0%}). "
            f"Placing limit orders near the mid ({mid:.0%}) can capture the spread as a market maker."
        ),
        timeframe="Real-time",
    )


def check_momentum(market: dict, price_history: dict) -> Edge | None:
    """Price moved >threshold in the past hour = momentum signal."""
    yes_p, _ = extract_prices(market)
    if _is_near_resolved(yes_p):
        return None
    mid = market.get("id")
    if not mid or mid not in price_history:
        return None

    now = time.time()
    history = [(t, p) for t, p in price_history[mid] if now - t <= MOMENTUM_WINDOW_SEC]
    if len(history) < 2:
        return None

    oldest_price = history[0][1]
    yes_p, _ = extract_prices(market)
    change = yes_p - oldest_price

    if abs(change) < MOMENTUM_THRESHOLD:
        return None

    direction = "up" if change > 0 else "down"
    strength  = "Strong Buy" if change > 0.10 else ("Buy" if change > 0 else ("Strong Sell" if change < -0.10 else "Sell"))
    conviction = int(50 + change * 500)
    conviction = max(0, min(100, conviction))

    return Edge(
        edge_type="momentum",
        market=market,
        signal_strength=strength,
        buy_percent=conviction,
        key_levels={
            "Current YES":  f"{yes_p:.2%}",
            "1H Ago YES":   f"{oldest_price:.2%}",
            "Change":       f"{change:+.2%}",
        },
        indicator_data={
            "Direction":  direction.capitalize(),
            "Window":     "1 Hour",
            "Vol 24H":    f"${float(market.get('volume24hr', 0)):,.0f}",
        },
        ai_insight=(
            f"YES price moved {change:+.1%} in the past hour ({oldest_price:.0%} → {yes_p:.0%}). "
            f"{'Accelerating buying pressure suggests continued upside.' if change > 0 else 'Accelerating selling pressure suggests continued downside.'}"
        ),
        timeframe="1H",
    )


def _is_near_resolved(yes_p: float) -> bool:
    """Skip markets priced >97% or <3% — essentially settled, no edge."""
    return yes_p > 0.97 or yes_p < 0.03


def check_volume_spike(market: dict, volume_baseline: float) -> Edge | None:
    """Volume significantly above baseline = smart-money activity."""
    yes_p, _ = extract_prices(market)
    if _is_near_resolved(yes_p):
        return None

    try:
        vol = float(market.get("volume24hr") or 0)
    except (TypeError, ValueError):
        return None

    if volume_baseline <= 0 or vol < volume_baseline * VOLUME_SPIKE_MULTIPLIER:
        return None

    multiple = vol / volume_baseline
    strength = "Strong Buy" if yes_p < 0.4 else ("Buy" if yes_p < 0.55 else "Neutral")

    return Edge(
        edge_type="volume_spike",
        market=market,
        signal_strength=strength,
        buy_percent=65,
        key_levels={
            "Vol 24H":   f"${vol:,.0f}",
            "Baseline":  f"${volume_baseline:,.0f}",
            "Multiple":  f"{multiple:.1f}×",
            "YES Price": f"{yes_p:.2%}",
        },
        indicator_data={
            "Edge":   "Volume Anomaly",
            "Signal": "Smart Money",
        },
        ai_insight=(
            f"24h volume is {multiple:.1f}× the peer baseline (${vol:,.0f} vs ${volume_baseline:,.0f}). "
            f"Unusual activity in an open market often precedes a sharp price move — monitor for follow-through."
        ),
        timeframe="24H",
    )


def analyze(
    markets: list[dict],
    orderbooks: dict[str, dict | None],
    price_history: dict,
) -> list[Edge]:
    edges: list[Edge] = []

    # Baseline = median volume of active (non-resolved) markets only
    active_vols = sorted(
        float(m.get("volume24hr") or 0)
        for m in markets
        if m.get("volume24hr") and not _is_near_resolved(extract_prices(m)[0])
    )
    baseline = active_vols[len(active_vols) // 2] if active_vols else 0.0

    for m in markets:
        tokens = m.get("tokens") or []
        yes_token_id = next(
            (t.get("token_id") for t in tokens if str(t.get("outcome", "")).lower() == "yes"),
            None,
        )
        ob = orderbooks.get(yes_token_id) if yes_token_id else None

        for check in [
            check_spread_arb(m),
            check_orderbook_spread(m, ob),
            check_momentum(m, price_history),
            check_volume_spike(m, baseline),
        ]:
            if check is not None:
                edges.append(check)

    return edges
