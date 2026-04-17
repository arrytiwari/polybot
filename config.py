GAMMA_API = "https://gamma-api.polymarket.com"
CLOB_API  = "https://clob.polymarket.com"

MARKETS_LIMIT        = 100
POLL_INTERVAL        = 60      # seconds between scans

# Filters — ignore thin / inactive markets
MIN_VOLUME_24H  = 5_000        # $5k minimum 24h volume
MIN_LIQUIDITY   = 2_000        # $2k minimum liquidity

# Edge thresholds
SPREAD_ARB_THRESHOLD      = 0.04   # YES+NO deviates >4% from 1.0 → arb
ORDERBOOK_SPREAD_THRESHOLD = 0.04  # bid-ask gap >4% → market-making edge
MOMENTUM_THRESHOLD         = 0.05  # >5% price move in 1h → momentum signal
MOMENTUM_WINDOW_SEC        = 3_600 # look-back window for momentum (1 hour)
VOLUME_SPIKE_MULTIPLIER    = 2.5   # volume > 2.5× baseline → spike signal
