# Polybot

A lightweight Polymarket signal bot that monitors prediction markets in real time and flags trading opportunities across four edge types.

## What it does

Every 60 seconds the bot:
1. Fetches the top 100 active Polymarket markets ranked by 24h volume
2. Filters out illiquid markets (< $5k 24h volume / < $2k liquidity) and near-resolved markets (YES > 97% or < 3%)
3. Runs four independent edge detectors on each market
4. Prints signals to the terminal and writes them to `signals_output.json`

## Edge types

| Signal | What it detects | Edge |
|--------|----------------|------|
| `spread_arb` | YES + NO prices deviate > 4% from 1.0 | Buy both sides for a riskless spread |
| `orderbook_spread` | Bid-ask gap > 4% on the CLOB order book | Market-make at the mid |
| `momentum` | YES price moved > 5% in the past hour | Ride directional flow |
| `volume_spike` | 24h volume > 2.5× the peer median | Follow smart-money positioning |

## Output format

Signals are emitted in the `ApiSignal` shape used by the predictive-ai-frontend, making them drop-in compatible with the existing signals UI:

```json
{
  "id": "uuid",
  "signal_type": "spread_arb",
  "emoji": "🟣",
  "label": "Spread Arb",
  "type_label": "YES+NO Mispricing",
  "category": "derivatives",
  "asset": "Will X happen by date?",
  "timeframe": "Real-time",
  "price": 0.45,
  "key_levels": { "YES Price": "45.00%", "NO Price": "51.00%", "Gap": "4.00%" },
  "indicator_data": { "Edge": "Both Sides Underpriced", "Vol 24H": "$250,000" },
  "ai_insight": "YES (45%) + NO (51%) = 96%. Buying both sides locks in a 4.0% spread before fees.",
  "signal_strength": "Buy",
  "buy_percent": 70,
  "sell_percent": 30,
  "cooldown_seconds": 3600,
  "likes": 0,
  "dislikes": 0,
  "user_vote": null
}
```

## Setup

```bash
pip3 install httpx
python3 main.py
```

No API key required — uses public Polymarket endpoints.

## Configuration

All thresholds live in `config.py`:

```python
POLL_INTERVAL              = 60      # seconds between scans
MIN_VOLUME_24H             = 5_000   # minimum market 24h volume
MIN_LIQUIDITY              = 2_000   # minimum market liquidity
SPREAD_ARB_THRESHOLD       = 0.04    # YES+NO deviation from 1.0
ORDERBOOK_SPREAD_THRESHOLD = 0.04    # bid-ask gap
MOMENTUM_THRESHOLD         = 0.05    # 1h price change
VOLUME_SPIKE_MULTIPLIER    = 2.5     # × peer median volume
```

## File structure

```
polybot/
├── main.py          # Polling loop and terminal output
├── fetcher.py       # Polymarket API calls (Gamma + CLOB)
├── analyzer.py      # Edge detection logic
├── formatter.py     # Formats edges into ApiSignal shape
├── config.py        # Thresholds and API URLs
└── requirements.txt
```

## APIs used

- **Gamma API** — `https://gamma-api.polymarket.com/markets` — market metadata, prices, volume
- **CLOB API** — `https://clob.polymarket.com/orderbook/{token_id}` — live order book data
