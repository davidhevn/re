# Crypto Quant Trading Tool (MVP v1)

A production-structured Python crypto quant trading tool designed for **research, backtesting, and paper trading**. This tool does **NOT** support live trading by default and is intended for learning and strategy development.

## Features

- **Data Layer**: Fetch OHLCV candles using ccxt, store in SQLite with caching
- **Strategy Layer**: Mean Reversion strategy with configurable parameters
- **Risk Management**: Position sizing, stop loss/take profit, trading fees simulation
- **Backtesting Engine**: Historical backtesting with comprehensive metrics
- **Paper Trading Bot**: Live bot that executes paper trades on real-time data
- **Dashboard**: Streamlit-based UI for monitoring equity, positions, and trades

## Project Structure

```
crypto_quant_tool/
├── app.py                 # Streamlit dashboard
├── main.py                # CLI entrypoint
├── config.yaml            # Configuration file
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── .gitignore            # Git ignore rules
├── outputs/              # Backtest reports and equity curves
├── logs/                 # Bot logs
├── data/                 # SQLite database
└── src/
    ├── __init__.py
    ├── config.py         # Config loader
    ├── exchange.py       # Exchange interface (ccxt)
    ├── db.py             # Database operations
    ├── datafeed.py       # Data fetching and caching
    ├── indicators.py     # Technical indicators
    ├── strategy_meanrev.py  # Mean reversion strategy
    ├── risk.py           # Risk management
    ├── execution_paper.py # Paper trading execution
    ├── backtest.py       # Backtesting engine
    ├── metrics.py        # Performance metrics
    ├── logger.py         # Logging setup
    └── utils.py          # Utility functions
└── tests/
    ├── test_strategy.py
    ├── test_risk.py
    └── test_backtest_no_lookahead.py
```

## Setup

### 1. Create Virtual Environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/Mac
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure

Edit `config.yaml` to adjust:
- Exchange and symbol (default: Binance, BTC/USDT)
- Strategy parameters (MA window, deviation threshold, etc.)
- Risk management settings
- Trading fees and slippage

### 4. Optional: API Credentials

Create a `.env` file (optional - public endpoints work without credentials):

```env
EXCHANGE_API_KEY=your_api_key_here
EXCHANGE_API_SECRET=your_api_secret_here
```

**Note**: The tool uses public endpoints by default. API keys are only needed for authenticated endpoints (not required for MVP).

## Usage

### Fetch Historical Data

```bash
python main.py fetch-data
```

This will:
- Connect to the exchange (default: Binance)
- Fetch OHLCV candles for the configured symbol/timeframe
- Store data in SQLite (`data/market.sqlite`)
- Skip already-fetched candles (caching)

### Run Backtest

```bash
python main.py backtest
```

This will:
- Load historical candles from SQLite
- Run the mean reversion strategy
- Calculate performance metrics
- Save results to `outputs/report.json` and `outputs/equity.csv`

### Run Paper Trading Bot

```bash
python main.py run-bot
```

This will:
- Start a bot loop that fetches latest candles every 5 minutes (configurable)
- Generate trading signals based on the strategy
- Execute paper trades (no real money)
- Log all activity to console and `logs/bot.log`
- Persist state in SQLite (can resume after restart)

Press `Ctrl+C` to stop the bot gracefully.

### Import CSV Data

```bash
python main.py import-csv path/to/file.csv
```

CSV format should be: `timestamp,open,high,low,close,volume`

### View Dashboard

```bash
streamlit run app.py
```

The dashboard will open in your browser showing:
- Current equity and open position status
- Recent trades table
- Equity curve chart

## Configuration

Key parameters in `config.yaml`:

- **Strategy**: `ma_window`, `deviation_threshold`, `hold_bars`, `sl_pct`, `tp_pct`
- **Risk**: `risk_per_trade` (fraction of equity to risk per trade)
- **Simulation**: `trading_fee_pct`, `slippage_pct`
- **Bot**: `update_interval_seconds` (how often to check for signals)

## Important Notes

- **No Live Trading**: This tool is designed for research and paper trading only
- **Secrets**: Never commit `.env` file to Git (already in `.gitignore`)
- **Database**: SQLite database files are excluded from Git
- **Deterministic Backtests**: Backtests avoid look-ahead bias and are reproducible

## Testing

Run tests:

```bash
python -m pytest tests/
```

## GitHub Push Notes

Before pushing to GitHub:

1. Ensure `.env` is in `.gitignore` (already included)
2. Ensure `data/*.sqlite` is ignored (already included)
3. Ensure `logs/*.log` is ignored (already included)
4. Do not commit API keys or secrets

## Assumptions

- Uses Binance public API (no authentication required for data fetching)
- SQLite for local data storage
- All calculations in USDT (base currency)
- Spot trading only (no futures/leverage)
- Single symbol trading (configurable in config.yaml)

## Troubleshooting

- **Network errors**: Check internet connection and exchange API status
- **Rate limits**: The tool includes basic rate limit handling; if issues persist, increase `update_interval_seconds`
- **Database locked**: Ensure only one bot instance is running at a time
- **Import errors**: Ensure virtual environment is activated and dependencies are installed

## License

MIT License - Use at your own risk. This tool is for educational purposes only.

