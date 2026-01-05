"""
Tests for Risk Management.
"""
import pytest
from src.risk import RiskManager


def test_risk_manager_initialization():
    """Test risk manager initialization."""
    rm = RiskManager(
        risk_per_trade=0.02,
        max_position_size=1.0,
        trading_fee_pct=0.001,
        slippage_pct=0.0005
    )
    
    assert rm.risk_per_trade == 0.02
    assert rm.trading_fee_pct == 0.001


def test_calculate_position_size():
    """Test position size calculation."""
    rm = RiskManager(risk_per_trade=0.02)
    
    equity = 10000.0
    entry_price = 50000.0
    sl_pct = 0.02
    
    position_size = rm.calculate_position_size(equity, entry_price, sl_pct)
    
    # Risk amount = 10000 * 0.02 = 200
    # Position USDT = 200 / 0.02 = 10000
    # Position size = 10000 / 50000 = 0.2
    expected_size = (equity * 0.02) / sl_pct / entry_price
    assert abs(position_size - expected_size) < 0.0001


def test_apply_fees():
    """Test fee application."""
    rm = RiskManager(trading_fee_pct=0.001)
    
    amount = 1000.0
    result = rm.apply_fees(amount, is_entry=True)
    
    # Should subtract 0.1% fee
    expected = 1000.0 * (1 - 0.001)
    assert abs(result - expected) < 0.01


def test_apply_slippage():
    """Test slippage application."""
    rm = RiskManager(slippage_pct=0.0005)
    
    price = 100.0
    
    # Buy: should increase price
    buy_price = rm.apply_slippage(price, 'buy')
    assert buy_price > price
    
    # Sell: should decrease price
    sell_price = rm.apply_slippage(price, 'sell')
    assert sell_price < price


def test_calculate_pnl():
    """Test P&L calculation."""
    rm = RiskManager(trading_fee_pct=0.001, slippage_pct=0.0005)
    
    entry_price = 100.0
    exit_price = 110.0
    quantity = 1.0
    
    result = rm.calculate_pnl(entry_price, exit_price, quantity, 'buy')
    
    assert 'pnl' in result
    assert 'pnl_pct' in result
    assert 'gross_pnl' in result
    assert 'fees' in result
    
    # Should be profitable
    assert result['pnl'] > 0
    assert result['pnl_pct'] > 0

