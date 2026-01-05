# Assumptions and Sanity Checks

## Assumptions Made

1. **Exchange API**: Uses Binance public API by default (no authentication required for data fetching)
2. **Database**: SQLite for local storage (simple, no server required)
3. **Currency**: All calculations in USDT (base currency)
4. **Trading Type**: Spot trading only (no futures/leverage)
5. **Single Symbol**: Trades one symbol at a time (configurable in config.yaml)
6. **Position Management**: Maximum 1 open position at a time (MVP constraint)
7. **Timeframes**: Supports common timeframes (1m, 5m, 15m, 30m, 1h, 4h, 1d)
8. **Python Version**: Requires Python 3.11+ (for type hints and modern features)

## Implementation Details

### Data Layer
- **Caching**: Implements caching to avoid refetching existing candles
- **Database Schema**: Uses SQLite with proper indexes for performance
- **Error Handling**: Includes retry logic for network errors (3 retries with exponential backoff)

### Strategy
- **Mean Reversion**: Entry when price deviates below MA with sufficient volume
- **Exit Conditions**: Multiple exit conditions (SL, TP, timeout, mean reversion)
- **Indicators**: Calculates MA and volume MA on-the-fly (no look-ahead bias)

### Risk Management
- **Position Sizing**: Fixed fractional risk per trade (default 2% of equity)
- **Fees**: Applies trading fees (default 0.1%) and slippage (default 0.05%)
- **No Leverage**: Position size capped at 100% of equity (no margin)

### Backtesting
- **No Look-Ahead**: Processes candles sequentially, only uses past data
- **Deterministic**: Same data produces same results
- **Metrics**: Comprehensive performance metrics (win rate, Sharpe, drawdown, etc.)

### Paper Trading
- **State Persistence**: Bot state saved in database (can resume after restart)
- **Real-Time**: Fetches latest candles from exchange periodically
- **No Real Money**: All trades are simulated (paper trading only)

## Sanity Checks to Run

### 1. Installation Check
```bash
python --version  # Should be 3.11+
pip install -r requirements.txt
```

### 2. Configuration Check
- Verify `config.yaml` exists and is valid YAML
- Check that exchange settings are correct
- Verify strategy parameters are reasonable

### 3. Data Fetching Check
```bash
python main.py fetch-data
```
- Should connect to exchange successfully
- Should fetch candles and store in SQLite
- Check `data/market.sqlite` exists and has data

### 4. Database Check
```python
from src.db import Database
db = Database("data/market.sqlite")
candles = db.get_candles("BTC/USDT", "5m", limit=10)
print(f"Found {len(candles)} candles")
```

### 5. Backtest Check
```bash
python main.py backtest
```
- Should run without errors
- Should generate `outputs/report.json` and `outputs/equity.csv`
- Check metrics are reasonable (not NaN or infinite)

### 6. Strategy Check
- Verify strategy generates signals correctly
- Check that entry/exit conditions are met
- Ensure no look-ahead bias (use only past data)

### 7. Risk Management Check
- Verify position sizing calculations
- Check that fees and slippage are applied correctly
- Ensure position size doesn't exceed equity

### 8. Paper Trading Bot Check
```bash
python main.py run-bot
```
- Should start without errors
- Should fetch data periodically
- Should generate signals and execute paper trades
- Check `logs/bot.log` for activity

### 9. Dashboard Check
```bash
streamlit run app.py
```
- Should launch in browser
- Should display equity curve
- Should show recent trades
- Should display market data

### 10. Test Suite Check
```bash
pytest tests/
```
- All tests should pass
- Verify no look-ahead bias test passes
- Check strategy and risk tests

## Common Issues and Solutions

### Issue: "No module named 'src'"
**Solution**: Run commands from project root directory, or ensure `src` is in Python path

### Issue: "Database is locked"
**Solution**: Ensure only one instance of bot/backtest is running at a time

### Issue: "Network error" or "Rate limit"
**Solution**: 
- Check internet connection
- Increase `update_interval_seconds` in config.yaml
- Wait and retry

### Issue: "No data available"
**Solution**: 
- Run `python main.py fetch-data` first
- Check exchange API status
- Verify symbol/timeframe are correct

### Issue: "Insufficient equity"
**Solution**: 
- Check initial equity in config.yaml
- Reduce `risk_per_trade` if needed
- Verify position sizing calculations

## Performance Considerations

1. **Database Size**: SQLite can handle millions of candles, but consider archiving old data
2. **Memory**: Backtesting loads all candles into memory; for very large datasets, consider chunking
3. **API Rate Limits**: Respect exchange rate limits; adjust `update_interval_seconds` accordingly
4. **Network**: Ensure stable internet connection for paper trading bot

## Security Notes

1. **No Live Trading**: This tool does NOT support live trading by default
2. **API Keys**: If using authenticated endpoints, never commit `.env` file
3. **Database**: SQLite files contain trading history; keep backups if needed
4. **Secrets**: All secrets should be in `.env` (already in `.gitignore`)

## Next Steps for Production

If extending this MVP to production:

1. **Live Trading**: Add authenticated exchange API integration (with extreme caution)
2. **Multi-Symbol**: Support trading multiple symbols simultaneously
3. **Advanced Strategies**: Add more strategy types (momentum, breakout, etc.)
4. **Portfolio Management**: Support multiple concurrent positions
5. **Real-Time Data**: Use WebSocket feeds instead of polling
6. **Monitoring**: Add alerts, notifications, and monitoring dashboards
7. **Backtesting**: Add walk-forward optimization and parameter tuning
8. **Database**: Consider PostgreSQL for production (better concurrency)

## Testing Checklist

- [ ] Install dependencies successfully
- [ ] Fetch data from exchange
- [ ] Run backtest and verify outputs
- [ ] Start paper trading bot (let it run for a few cycles)
- [ ] View dashboard and verify data display
- [ ] Run test suite and verify all tests pass
- [ ] Check logs for errors
- [ ] Verify database contains expected data
- [ ] Test CSV import functionality
- [ ] Verify equity curve updates correctly

## Known Limitations (MVP)

1. Single symbol trading only
2. Maximum 1 open position at a time
3. No order types (market orders only)
4. No advanced risk management (e.g., correlation, portfolio risk)
5. Simple slippage model (fixed percentage)
6. No real-time WebSocket feeds (polling only)
7. Basic metrics (no advanced analytics)
8. No parameter optimization
9. No walk-forward analysis
10. Limited error recovery (basic retry logic only)

