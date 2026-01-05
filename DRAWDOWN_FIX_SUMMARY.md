# Max Drawdown Fix Summary

## Problem

Max Drawdown was showing impossible values:
- Max Drawdown: 10059.97 USDT (99.95%) ❌
- This is impossible given: Initial Equity: 10000.00, Final Equity: 10072.52

## Root Cause

The drawdown calculation was correct in theory, but:
1. Equity curve might have had incorrect values or ordering issues
2. Missing sanity checks to validate equity series
3. No logging to debug equity values

## Fixes Applied

### 1. Improved Drawdown Calculation (`src/metrics.py`)

**Standard Peak-to-Trough Method:**
```python
# Convert to pandas Series for better handling
equity_series = equity_curve['equity'].astype(float).dropna()

# peak = cumulative maximum (running peak)
peak = np.maximum.accumulate(equity_values)

# drawdown in USDT: equity - peak (negative when below peak)
dd_usdt_series = equity_values - peak

# drawdown in percentage: (equity - peak) / peak
dd_pct_series = np.where(peak > 0, dd_usdt_series / peak, 0.0)

# Maximum drawdown (most negative value)
max_dd_usdt = float(dd_usdt_series.min())  # Negative
max_dd_pct = float(dd_pct_series.min())   # Negative

# Report as positive magnitude
metrics['max_drawdown'] = abs(max_dd_usdt)
metrics['max_drawdown_pct'] = abs(max_dd_pct)
```

### 2. Added Equity Series Sanity Checks (`src/metrics.py`)

**Logging:**
- First equity, last equity
- Min equity, max equity
- Equity range
- Validation warnings if equity looks suspicious

**Validation:**
- Check if first equity matches initial_equity
- Warn if equity drops below 10% of initial (suggests bug)
- Warn if equity values look like prices (thousands) instead of account equity

### 3. Enhanced Equity Curve Validation (`src/backtest.py`)

**Added logging:**
```python
logger.info("Equity curve validation:")
logger.info(f"  First equity: {first_equity:.2f} USDT")
logger.info(f"  Last equity: {last_equity:.2f} USDT")
logger.info(f"  Min equity: {min_equity:.2f} USDT")
logger.info(f"  Max equity: {max_equity:.2f} USDT")
```

**Checks:**
- Verify equity starts at initial_equity
- Check for suspiciously low equity values
- Detect if equity values look like prices

### 4. Record Equity After Entry (`src/backtest.py`)

**Added:** Record equity immediately after opening a position to ensure equity curve captures all changes.

### 5. Added Unit Test (`tests/test_metrics_calculation.py`)

**Test:** `test_drawdown_known_example()`
- Tests on known equity curve: [100, 110, 105, 120, 115]
- Expected: peak = [100, 110, 110, 120, 120]
- Expected max drawdown: (105-110)/110 = -4.5454%
- Verifies calculation matches expected result

## Expected Output After Fix

```
Equity series sanity check:
  First equity: 10000.00 USDT
  Last equity: 10072.52 USDT
  Min equity: 9995.23 USDT
  Max equity: 10072.52 USDT
  Equity range: 77.29 USDT

Drawdown calculation:
  Max drawdown USDT: 4.77 USDT
  Max drawdown %: 0.05%

BACKTEST RESULTS
============================================================
Total Trades: 3
Winning Trades: 3
Losing Trades: 0
Win Rate: 100.00%
Total Return: 72.52 USDT (0.73%)
Average Return: 24.17 USDT
Max Drawdown: 4.77 USDT (0.05%)  ✅ Realistic value
Sharpe Ratio: X.XX
Initial Equity: 10000.00 USDT
Final Equity: 10072.52 USDT
============================================================
```

## Key Principles

1. **Drawdown Calculation**: Standard peak-to-trough method
   - `peak = cummax(equity)`
   - `dd = equity - peak` (negative)
   - `max_dd = min(dd)` (most negative)
   - Report as `abs(max_dd)` (positive magnitude)

2. **Equity Series**: Must be account equity, not price
   - Starts at `initial_equity`
   - Updates after each trade
   - Never near zero unless bankrupt

3. **Unit Labeling**: 
   - USDT values labeled "USDT"
   - Percent values labeled "%"
   - Never mix units

## Files Modified

1. `src/metrics.py` - Fixed drawdown calculation, added sanity checks
2. `src/backtest.py` - Added equity validation, record equity after entry
3. `tests/test_metrics_calculation.py` - Added drawdown test

