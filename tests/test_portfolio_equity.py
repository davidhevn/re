"""
Tests for portfolio equity accounting (mark-to-market).
"""
import pytest
from src.portfolio import Portfolio


def test_portfolio_equity_with_position():
    """Test that equity remains stable when position is opened (mark-to-market)."""
    initial_cash = 10000.0
    portfolio = Portfolio(initial_cash=initial_cash)
    
    # Initial equity should equal cash (no position)
    assert portfolio.get_equity(50000.0) == initial_cash
    
    # Open position using 50% of cash
    position_usdt = 5000.0
    price = 50000.0
    
    execution = portfolio.buy(
        price=price,
        position_usdt=position_usdt,
        slippage_pct=0.0005,
        fee_pct=0.001
    )
    
    assert execution['success'], "Buy should succeed"
    
    # After buy:
    # - Cash should be reduced by position_usdt
    # - Position quantity should be > 0
    # - Equity should remain ~initial_cash (minus small fees)
    
    assert portfolio.cash_usdt < initial_cash, "Cash should be reduced"
    assert portfolio.position_qty > 0, "Should have position"
    
    # Equity should be approximately initial_cash (mark-to-market)
    # Small difference due to fees
    equity_after_buy = portfolio.get_equity(price)
    assert abs(equity_after_buy - initial_cash) < 10.0, \
        f"Equity ({equity_after_buy:.2f}) should be close to initial ({initial_cash:.2f}) minus fees"
    
    # Equity should NOT be near zero
    assert equity_after_buy > initial_cash * 0.9, \
        f"Equity ({equity_after_buy:.2f}) should not drop below 90% of initial"


def test_portfolio_equity_mark_to_market():
    """Test that equity updates with price changes (mark-to-market)."""
    initial_cash = 10000.0
    portfolio = Portfolio(initial_cash=initial_cash)
    
    price = 50000.0
    
    # Open position
    execution = portfolio.buy(
        price=price,
        position_usdt=5000.0,
        slippage_pct=0.0005,
        fee_pct=0.001
    )
    
    assert execution['success']
    quantity = execution['quantity']
    cash_after_buy = portfolio.cash_usdt
    
    # Equity at entry price should be ~initial_cash (minus fees)
    equity_at_entry = portfolio.get_equity(price)
    
    # If price increases by 2%, equity should increase
    higher_price = price * 1.02
    equity_at_higher = portfolio.get_equity(higher_price)
    
    assert equity_at_higher > equity_at_entry, \
        "Equity should increase when price increases"
    
    # If price decreases by 2%, equity should decrease
    lower_price = price * 0.98
    equity_at_lower = portfolio.get_equity(lower_price)
    
    assert equity_at_lower < equity_at_entry, \
        "Equity should decrease when price decreases"
    
    # Calculate expected equity change
    price_change_pct = (higher_price - price) / price
    expected_equity_change = quantity * price * price_change_pct
    actual_equity_change = equity_at_higher - equity_at_entry
    
    assert abs(actual_equity_change - expected_equity_change) < 1.0, \
        f"Equity change should match position value change"


def test_portfolio_sell_closes_position():
    """Test that selling closes position and updates cash correctly."""
    initial_cash = 10000.0
    portfolio = Portfolio(initial_cash=initial_cash)
    
    entry_price = 50000.0
    
    # Open position
    buy_execution = portfolio.buy(
        price=entry_price,
        position_usdt=5000.0,
        slippage_pct=0.0005,
        fee_pct=0.001
    )
    
    assert buy_execution['success']
    quantity = buy_execution['quantity']
    cash_after_buy = portfolio.cash_usdt
    
    # Sell at higher price
    exit_price = entry_price * 1.02  # 2% profit
    sell_execution = portfolio.sell(
        price=exit_price,
        slippage_pct=0.0005,
        fee_pct=0.001
    )
    
    assert sell_execution['success'], "Sell should succeed"
    assert portfolio.position_qty == 0.0, "Position should be closed"
    assert portfolio.cash_usdt > cash_after_buy, "Cash should increase after profitable sell"
    
    # Final equity should equal cash (no position)
    final_equity = portfolio.get_equity(exit_price)
    assert abs(final_equity - portfolio.cash_usdt) < 0.01, \
        "Equity should equal cash when no position"
    
    # P&L should be positive (price increased)
    assert sell_execution['pnl_usdt'] > 0, "P&L should be positive"

