"""
Formats Edge objects into the ApiSignal shape used across predictive-ai-frontend.
Matches the ApiSignal interface in signalsSlice.ts exactly.
"""
from __future__ import annotations
import time
import uuid
from analyzer import Edge

_TYPE_MAP = {
    "spread_arb":       ("derivatives", "🟣", "Spread Arb",       "YES+NO Mispricing"),
    "orderbook_spread": ("breakout",    "🟠", "Book Edge",         "Wide Bid-Ask Spread"),
    "momentum":         ("momentum",    "🔵", "Price Momentum",    "Directional Move"),
    "volume_spike":     ("market",      "🟢", "Volume Spike",      "Unusual Activity"),
}


def to_api_signal(edge: Edge) -> dict:
    category, emoji, label, type_label = _TYPE_MAP.get(
        edge.edge_type, ("market", "⚪", "Signal", "Unknown")
    )

    question = edge.market.get("question", "Unknown Market")
    asset    = question[:40] + ("…" if len(question) > 40 else "")

    from fetcher import extract_prices
    yes_p, _ = extract_prices(edge.market)

    return {
        "id":              str(uuid.uuid4()),
        "signal_type":     edge.edge_type,
        "emoji":           emoji,
        "label":           label,
        "type_label":      type_label,
        "category":        category,
        "asset":           asset,
        "asset_icon":      "",
        "timeframe":       edge.timeframe,
        "price":           round(yes_p, 4),
        "timestamp":       int(time.time()),
        "key_levels":      edge.key_levels,
        "indicator_data":  edge.indicator_data,
        "ai_insight":      edge.ai_insight,
        "signal_strength": edge.signal_strength,
        "buy_percent":     edge.buy_percent,
        "sell_percent":    100 - edge.buy_percent,
        "cooldown_seconds": 3600,
        "likes":           0,
        "dislikes":        0,
        "user_vote":       None,
    }
