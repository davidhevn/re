# Backtest PnL Column Fix Summary

## Problem

The backtest was failing with `KeyError: 'pnl'` when trying to calculate metrics. The error occurred because:

1. **Root Cause**: When converting the `trades` list to a DataFrame, if all trades were open (no exits), or if the DataFrame construction didn't properly handle missing keys, the `'pnl'` column might not exist in the resulting DataFrame.

2. **Error Location**: 
   - `src/metrics.py` line 29: `closed_trades = trades[trades['pnl'].notna()].copy()`
   - Pandas raises `KeyError` when trying to access a non-existent column

## Solution

### 1. **Ensured All Trades Have PnL Columns** (`src/backtest.py`)

- **Added `pnl_usdt` calculation**: P&L in USDT after fees & slippage (using `pnl_result['pnl']` from risk manager)
- **Set `pnl_pct`**: Simple percentage `(exit_price - entry_price) / entry_price`
- **Set `pnl` as compatibility alias**: `pnl = pnl_pct` (for backward compatibility with metrics.py)
- **Defensive DataFrame construction**: Added checks to ensure required columns exist even if trades list is empty

```python
# Calculate PnL metrics
pnl_pct = calculate_simple_pnl(entry_price, effective_exit_price)  # (exit - entry) / entry
pnl_usdt = pnl_result['pnl']  # P&L in USDT after fees & slippage
pnl = pnl_pct  # Compatibility alias

trade['pnl'] = pnl
trade['pnl_pct'] = pnl_pct
trade['pnl_usdt'] = pnl_usdt
```

### 2. **Added Defensive Checks** (`src/metrics.py`)

- **Column existence check**: Before accessing `'pnl'`, verify the column exists
- **Clear error message**: If column is missing, raise `ValueError` with helpful message
- **Updated calculations**: Use `pnl_usdt` for total return (USDT values) and `pnl`/`pnl_pct` for percentage-based metrics

```python
# Defensive check
required_columns = ['pnl']
missing_columns = [col for col in required_columns if col not in trades.columns]
if missing_columns:
    raise ValueError(f"Trades DataFrame is missing required columns: {missing_columns}...")
```

### 3. **Updated Database Schema** (`src/db.py`)

- **Added `pnl_usdt` column** to trades table
- **Migration support**: Added `ALTER TABLE` to support existing databases
- **Updated insert/update methods**: Include `pnl_usdt` in all trade operations

### 4. **Added Comprehensive Tests** (`tests/test_metrics_pnl_column.py`)

- **Test required columns exist**: Verify all trades have `entry_price`, `exit_price`, `qty`, `pnl`, `pnl_pct`, `pnl_usdt`
- **Test PnL calculations**: Verify `pnl_pct = (exit_price - entry_price) / entry_price`
- **Test compatibility alias**: Verify `pnl == pnl_pct`
- **Test open trades**: Verify open trades have `NaN` for PnL fields

## Column Definitions

| Column | Description | Formula |
|--------|-------------|---------|
| `pnl` | Compatibility alias (for metrics.py) | `pnl_pct` |
| `pnl_pct` | Simple percentage return | `(exit_price - entry_price) / entry_price` |
| `pnl_usdt` | P&L in USDT after fees & slippage | From `risk_manager.calculate_pnl()` |

## Testing

Run the following commands to verify the fix:

```bash
# Run backtest
python main.py backtest

# Run tests
python -m pytest tests/test_metrics_pnl_column.py -v

# Run all tests
python -m pytest tests/ -v
```

## Why This Fix is Correct

1. **No Look-Ahead Bias**: All PnL calculations use only data available at entry/exit time
2. **Complete Data**: All trades (open and closed) have consistent column structure
3. **Backward Compatible**: `pnl` column maintained as alias for `pnl_pct` (metrics.py compatibility)
4. **Accurate Calculations**: 
   - `pnl_pct` provides simple percentage return
   - `pnl_usdt` provides actual P&L in USDT after fees & slippage
5. **Defensive Programming**: Added checks prevent similar errors in the future
6. **Database Persistence**: All PnL columns are stored in SQLite for future analysis

## Files Modified

1. `src/backtest.py` - Added PnL calculations and defensive DataFrame checks
2. `src/metrics.py` - Added defensive checks and updated to use `pnl_usdt` for USDT calculations
3. `src/db.py` - Added `pnl_usdt` column to database schema
4. `tests/test_metrics_pnl_column.py` - New comprehensive test file

