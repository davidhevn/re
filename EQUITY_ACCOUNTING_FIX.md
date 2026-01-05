# Equity Accounting Fix Summary

## Problem

The system was treating equity as **cash-only**, causing equity to drop to near-zero when positions were opened:

- Initial equity: 10000 USDT
- After opening position: Equity dropped to ~5 USDT (impossible!)
- This caused incorrect max drawdown calculations (99.95%)

## Root Cause

The backtest was using a simple `equity` variable that was:
- Decremented when buying: `equity -= cost_with_fees`
- Incremented when selling: `equity += proceeds_with_fees`

This treated equity as **cash-only**, ignoring the value of open positions.

## Solution

Implemented proper **mark-to-market portfolio accounting**:

### 1. Created Portfolio Class (`src/portfolio.py`)

**State Management:**
- `cash_usdt`: Available cash
- `position_qty`: Quantity of open position
- `entry_price`: Entry price of position
- `fees_paid_usdt`: Total fees paid

**Key Methods:**
- `get_equity(current_price)`: Returns `cash_usdt + position_qty * current_price` (mark-to-market)
- `buy()`: Executes buy, updates cash and position
- `sell()`: Executes sell, closes position, updates cash

### 2. Updated Backtest Engine (`src/backtest.py`)

**Before:**
```python
equity = initial_equity
equity -= cost_with_fees  # Wrong: treats as cash-only
```

**After:**
```python
portfolio = Portfolio(initial_cash=initial_equity)
current_equity = portfolio.get_equity(current_price)  # Mark-to-market
execution = portfolio.buy(...)  # Updates cash and position separately
```

**Key Changes:**
- Use `Portfolio` class instead of simple `equity` variable
- Calculate equity as `cash + position_value` at each bar
- Record equity curve using mark-to-market values
- Position value updates with price changes

### 3. Equity Curve Recording

**Every Bar:**
```python
current_price = current_bar['close']
current_equity = portfolio.get_equity(current_price)  # Mark-to-market
equity_curve.append({
    'timestamp': timestamp,
    'equity': current_equity
})
```

This ensures equity curve reflects:
- Cash balance
- Position value (quantity * current_price)
- Real-time mark-to-market valuation

### 4. Buy/Sell Execution

**Buy:**
1. Calculate position size in USDT
2. Apply slippage: `fill_price = price * (1 + slippage_pct)`
3. Calculate fee: `fee = position_usdt * fee_pct`
4. Calculate quantity: `qty = (position_usdt - fee) / fill_price`
5. Update: `cash_usdt -= position_usdt`, `position_qty += qty`
6. Equity = cash + position_qty * current_price (NOT just cash!)

**Sell:**
1. Apply slippage: `fill_price = price * (1 - slippage_pct)`
2. Calculate notional: `notional = position_qty * fill_price`
3. Calculate fee: `fee = notional * fee_pct`
4. Update: `cash_usdt += (notional - fee)`, `position_qty = 0`
5. Calculate P&L: `pnl_usdt = proceeds - entry_cost`

## Expected Results

### Before Fix:
```
Initial equity: 10000.00 USDT
After opening position: ~5 USDT ❌
Max Drawdown: 99.95% ❌
```

### After Fix:
```
Initial equity: 10000.00 USDT
After opening position: ~9995 USDT ✅ (cash reduced, but equity includes position value)
Max Drawdown: ~0.05% ✅ (realistic)
```

## Sanity Checks Added

1. **Equity Validation:**
   - Log: first, last, min, max equity
   - Warn if equity drops below 50% of initial
   - Error if equity drops below 10% of initial (suggests bug)

2. **Portfolio Tests:**
   - Test equity remains stable when position opened
   - Test equity updates with price changes (mark-to-market)
   - Test sell closes position correctly

## Files Modified

1. `src/portfolio.py` - New portfolio state management class
2. `src/backtest.py` - Updated to use Portfolio class and mark-to-market equity
3. `tests/test_portfolio_equity.py` - New tests for portfolio equity accounting

## Key Principles

1. **Equity = Cash + Position Value** (mark-to-market)
2. **Never treat equity as cash-only**
3. **Update equity curve every bar** with current price
4. **Position value changes with price** (mark-to-market)
5. **Cash and position tracked separately**

## Verification

Run backtest and verify:
- ✅ No CRITICAL log about equity dropping to ~5 USDT
- ✅ Equity min should be reasonable (> 50% of initial)
- ✅ Max drawdown should be small percentage (< 5%)
- ✅ Equity curve reflects mark-to-market values

