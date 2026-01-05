"""
Tests for metrics calculation correctness.
"""
import pytest
import pandas as pd
import numpy as np
from src.metrics import calculate_metrics


def test_total_return_from_equity_curve():
    """Test that total_return equals final_equity - initial_equity."""
    initial_equity = 10000.0
    final_equity = 10200.0
    expected_return = final_equity - initial_equity  # 200.0
    expected_return_pct = (final_equity / initial_equity) - 1.0  # 0.02 = 2%
    
    # Create synthetic equity curve
    timestamps = pd.date_range('2024-01-01', periods=100, freq='5min')
    equity_values = np.linspace(initial_equity, final_equity, 100)
    equity_curve = pd.DataFrame({
        'equity': equity_values
    }, index=timestamps)
    
    # Create synthetic trades
    trades = pd.DataFrame({
        'pnl': [0.01, 0.01],  # 1% each
        'pnl_pct': [0.01, 0.01],
        'pnl_usdt': [100.0, 100.0],
        'entry_price': [50000.0, 50000.0],
        'qty': [0.1, 0.1]
    })
    
    metrics = calculate_metrics(trades, equity_curve, initial_equity)
    
    # Verify total return matches equity curve
    assert abs(metrics['total_return'] - expected_return) < 1e-6, \
        f"Total return {metrics['total_return']} should equal {expected_return}"
    
    assert abs(metrics['total_return_pct'] - expected_return_pct) < 1e-6, \
        f"Total return % {metrics['total_return_pct']} should equal {expected_return_pct}"
    
    assert abs(metrics['final_equity'] - final_equity) < 1e-6, \
        f"Final equity {metrics['final_equity']} should equal {final_equity}"


def test_max_drawdown_calculation():
    """Test max drawdown calculation on a synthetic equity curve."""
    initial_equity = 10000.0
    
    # Create equity curve with a drawdown
    # Start at 10000, peak at 11000, drop to 10500, recover to 10800
    timestamps = pd.date_range('2024-01-01', periods=100, freq='5min')
    equity_values = np.array([
        10000.0,  # Start
        10500.0,  # Rise
        11000.0,  # Peak
        10800.0,  # Small drop
        10500.0,  # Drawdown (500 from peak)
        10600.0,  # Recovery
        10800.0   # End
    ] + [10800.0] * 93)  # Fill rest
    
    equity_curve = pd.DataFrame({
        'equity': equity_values
    }, index=timestamps[:len(equity_values)])
    
    trades = pd.DataFrame({
        'pnl': [0.08],
        'pnl_pct': [0.08],
        'pnl_usdt': [800.0],
        'entry_price': [50000.0],
        'qty': [0.1]
    })
    
    metrics = calculate_metrics(trades, equity_curve, initial_equity)
    
    # Expected max drawdown: 11000 - 10500 = 500 USDT
    # Max drawdown %: 500 / 11000 = 0.04545... = 4.55%
    expected_dd_usdt = 500.0
    expected_dd_pct = 500.0 / 11000.0  # ~0.04545
    
    assert abs(metrics['max_drawdown'] - expected_dd_usdt) < 1.0, \
        f"Max drawdown {metrics['max_drawdown']} should be close to {expected_dd_usdt}"
    
    assert abs(metrics['max_drawdown_pct'] - expected_dd_pct) < 0.01, \
        f"Max drawdown % {metrics['max_drawdown_pct']} should be close to {expected_dd_pct}"
    
    # Max drawdown should be between 0% and 50% for this example
    assert 0.0 <= metrics['max_drawdown_pct'] <= 0.50, \
        f"Max drawdown % {metrics['max_drawdown_pct']} should be between 0% and 50%"


def test_drawdown_known_example():
    """Test drawdown on a known equity curve example."""
    initial_equity = 100.0
    
    # Known example: equity = [100, 110, 105, 120, 115]
    # peak = [100, 110, 110, 120, 120]
    # dd_pct = [(100-100)/100, (110-110)/110, (105-110)/110, (120-120)/120, (115-120)/120]
    #         = [0, 0, -0.04545..., 0, -0.04167...]
    # min dd_pct = -0.04545... = -4.5454%
    equity_values = np.array([100.0, 110.0, 105.0, 120.0, 115.0])
    
    timestamps = pd.date_range('2024-01-01', periods=len(equity_values), freq='5min')
    equity_curve = pd.DataFrame({
        'equity': equity_values
    }, index=timestamps)
    
    trades = pd.DataFrame({
        'pnl': [0.15],
        'pnl_pct': [0.15],
        'pnl_usdt': [15.0],
        'entry_price': [50000.0],
        'qty': [0.1]
    })
    
    metrics = calculate_metrics(trades, equity_curve, initial_equity)
    
    # Expected: peak at 110, trough at 105
    # dd_pct = (105 - 110) / 110 = -5/110 = -0.0454545... = -4.5454%
    expected_dd_pct = abs((105.0 - 110.0) / 110.0)  # 0.0454545...
    expected_dd_usdt = abs(105.0 - 110.0)  # 5.0
    
    assert abs(metrics['max_drawdown_pct'] - expected_dd_pct) < 1e-6, \
        f"Max drawdown % {metrics['max_drawdown_pct']} should equal {expected_dd_pct} (4.5454%)"
    
    assert abs(metrics['max_drawdown'] - expected_dd_usdt) < 1e-6, \
        f"Max drawdown USDT {metrics['max_drawdown']} should equal {expected_dd_usdt}"


def test_equity_curve_no_nan():
    """Test that equity curve has no NaN values after warmup."""
    initial_equity = 10000.0
    
    timestamps = pd.date_range('2024-01-01', periods=100, freq='5min')
    equity_values = np.linspace(10000.0, 10200.0, 100)
    
    # Add some NaN values (should be handled)
    equity_values[10] = np.nan
    equity_values[20] = np.nan
    
    equity_curve = pd.DataFrame({
        'equity': equity_values
    }, index=timestamps)
    
    trades = pd.DataFrame({
        'pnl': [0.02],
        'pnl_pct': [0.02],
        'pnl_usdt': [200.0],
        'entry_price': [50000.0],
        'qty': [0.1]
    })
    
    metrics = calculate_metrics(trades, equity_curve, initial_equity)
    
    # Should handle NaN gracefully
    assert not np.isnan(metrics['final_equity']), "Final equity should not be NaN"
    assert not np.isnan(metrics['total_return']), "Total return should not be NaN"
    assert not np.isnan(metrics['max_drawdown']), "Max drawdown should not be NaN"


def test_winning_losing_trades_using_pnl_usdt():
    """Test that winning/losing trades are determined using pnl_usdt."""
    initial_equity = 10000.0
    
    timestamps = pd.date_range('2024-01-01', periods=10, freq='5min')
    equity_curve = pd.DataFrame({
        'equity': [10000.0] * 10
    }, index=timestamps)
    
    # Create trades: 2 winners, 1 loser
    trades = pd.DataFrame({
        'pnl': [0.01, -0.005, 0.02],  # percentages
        'pnl_pct': [0.01, -0.005, 0.02],
        'pnl_usdt': [100.0, -50.0, 200.0],  # USDT values
        'entry_price': [50000.0, 50000.0, 50000.0],
        'qty': [0.1, 0.1, 0.1]
    })
    
    metrics = calculate_metrics(trades, equity_curve, initial_equity)
    
    assert metrics['winning_trades'] == 2, "Should have 2 winning trades"
    assert metrics['losing_trades'] == 1, "Should have 1 losing trade"
    assert metrics['total_trades'] == 3, "Should have 3 total trades"
    assert abs(metrics['win_rate'] - 2/3) < 1e-6, "Win rate should be 2/3"

