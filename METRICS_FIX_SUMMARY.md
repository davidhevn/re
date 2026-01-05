# Metrics Calculation Fix Summary

## Problems Identified

1. **Total Return Calculation**: Was summing `pnl_usdt` from trades, which doesn't account for compounding and might not match actual equity change
2. **Max Drawdown Calculation**: Used incorrect formula and might have issues with equity curve data
3. **Equity Curve**: Not properly initialized, might have missing initial value
4. **Win/Loss Determination**: Used `pnl` (percentage) instead of `pnl_usdt` (USDT) for determining winners/losers

## Fixes Applied

### 1. Total Return Calculation (`src/metrics.py`)

**Before**: Summed `pnl_usdt` from trades
```python
total_pnl_usdt = closed_trades['pnl_usdt'].sum()
metrics['total_return'] = total_pnl_usdt
```

**After**: Calculate from equity curve (most accurate)
```python
final_equity = float(equity_values[-1])
total_return_usdt = final_equity - initial_equity
total_return_pct = (final_equity / initial_equity) - 1.0
```

**Why**: Equity curve accounts for all compounding effects and is the source of truth.

### 2. Max Drawdown Calculation (`src/metrics.py`)

**Before**: Used `peak[np.argmin(drawdown)]` which might be incorrect
```python
peak = np.maximum.accumulate(equity_values)
drawdown = equity_values - peak
metrics['max_drawdown'] = abs(drawdown.min())
metrics['max_drawdown_pct'] = safe_divide(abs(drawdown.min()), peak[np.argmin(drawdown)], 0.0)
```

**After**: Standard peak-to-trough method
```python
peak = np.maximum.accumulate(equity_values)  # Running peak
drawdown = equity_values - peak  # Negative when below peak
min_drawdown_idx = np.argmin(drawdown)
peak_at_trough = peak[min_drawdown_idx]
max_drawdown_pct = drawdown[min_drawdown_idx] / peak_at_trough
metrics['max_drawdown'] = abs(max_drawdown_usdt)  # Report as positive
metrics['max_drawdown_pct'] = abs(max_drawdown_pct)  # Report as positive
```

**Why**: Correctly calculates drawdown percentage at the trough point.

### 3. Equity Curve Initialization (`src/backtest.py`)

**Before**: Equity curve started recording after first bar

**After**: Record initial equity at start
```python
# Record initial equity (critical for correct metrics)
first_timestamp = int(data.index[0].timestamp() * 1000)
equity_curve.append({
    'timestamp': first_timestamp,
    'equity': equity
})
```

**Why**: Ensures equity curve starts at `initial_equity`.

### 4. Equity Curve Data Quality (`src/backtest.py`)

**Added**:
- Ensure equity values are float type
- Remove duplicate timestamps (keep last)
- Sort by timestamp
- Verify first equity equals initial_equity

```python
equity_df['equity'] = equity_df['equity'].astype(float)
equity_df = equity_df.drop_duplicates(subset=['timestamp'], keep='last')
equity_df = equity_df.sort_values('timestamp')
```

### 5. Win/Loss Determination (`src/metrics.py`)

**Before**: Used `pnl` (percentage) to determine winners/losers
```python
winning_trades = closed_trades[closed_trades['pnl'] > 0]
```

**After**: Use `pnl_usdt` (USDT) if available
```python
if 'pnl_usdt' in closed_trades.columns and closed_trades['pnl_usdt'].notna().any():
    winning_trades = closed_trades[closed_trades['pnl_usdt'] > 0]
else:
    winning_trades = closed_trades[closed_trades['pnl'] > 0]
```

**Why**: More accurate - a trade can be profitable in USDT even if percentage is small.

### 6. Equity Curve NaN Handling (`src/metrics.py`)

**Added**: Defensive handling of NaN values
```python
valid_mask = ~np.isnan(equity_values)
if not valid_mask.all():
    logger.warning(f"Found {np.sum(~valid_mask)} NaN values in equity curve, removing them")
    equity_values = equity_values[valid_mask]
```

## Unit Tests Added (`tests/test_metrics_calculation.py`)

1. **test_total_return_from_equity_curve**: Verifies `total_return = final_equity - initial_equity`
2. **test_max_drawdown_calculation**: Tests drawdown calculation on synthetic data
3. **test_equity_curve_no_nan**: Ensures NaN values are handled
4. **test_winning_losing_trades_using_pnl_usdt**: Verifies win/loss uses pnl_usdt

## Expected Output After Fix

```
BACKTEST RESULTS
============================================================
Total Trades: 3
Winning Trades: 3
Losing Trades: 0
Win Rate: 100.00%
Total Return: 72.52 USDT (0.73%)  # Should match: 10072.52 - 10000.00
Average Return: 24.17 USDT
Max Drawdown: 5.23 USDT (0.05%)  # Realistic value, not 99.95%
Sharpe Ratio: X.XX
Initial Equity: 10000.00 USDT
Final Equity: 10072.52 USDT
============================================================
```

## Key Principles

1. **Total Return**: Always calculated from equity curve: `final_equity - initial_equity`
2. **Total Return %**: Always calculated as: `(final_equity / initial_equity) - 1`
3. **Max Drawdown**: Standard peak-to-trough method, reported as positive magnitude
4. **Equity Curve**: Must start at `initial_equity`, no NaN values, sorted by time
5. **Units**: Always explicit - USDT for dollar values, percentage for ratios

## Files Modified

1. `src/metrics.py` - Fixed total return, max drawdown, win/loss determination
2. `src/backtest.py` - Fixed equity curve initialization and data quality
3. `tests/test_metrics_calculation.py` - New comprehensive tests

