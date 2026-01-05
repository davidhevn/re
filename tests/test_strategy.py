"""
Tests for Mean Reversion Strategy.
"""
import pytest
import pandas as pd
import numpy as np
from src.strategy_meanrev import MeanReversionStrategy


def test_strategy_initialization():
    """Test strategy initialization."""
    strategy = MeanReversionStrategy(
        ma_window=20,
        deviation_threshold=0.02,
        hold_bars=10,
        sl_pct=0.02,
        tp_pct=0.03,
        vol_window=10
    )
    
    assert strategy.ma_window == 20
    assert strategy.deviation_threshold == 0.02
    assert strategy.hold_bars == 10


def test_calculate_indicators():
    """Test indicator calculation."""
    strategy = MeanReversionStrategy(ma_window=5, vol_window=5)
    
    # Create sample data
    dates = pd.date_range('2024-01-01', periods=20, freq='5min')
    data = pd.DataFrame({
        'open': np.random.uniform(100, 110, 20),
        'high': np.random.uniform(110, 120, 20),
        'low': np.random.uniform(90, 100, 20),
        'close': np.random.uniform(100, 110, 20),
        'volume': np.random.uniform(1000, 2000, 20)
    }, index=dates)
    
    result = strategy.calculate_indicators(data)
    
    assert 'ma' in result.columns
    assert 'vol_ma' in result.columns
    assert 'deviation' in result.columns
    
    # MA should be NaN for first (ma_window-1) rows
    assert pd.isna(result['ma'].iloc[0:4]).all()
    assert pd.notna(result['ma'].iloc[4])


def test_generate_signal_no_position():
    """Test signal generation when no position is open."""
    strategy = MeanReversionStrategy(
        ma_window=5,
        deviation_threshold=0.02,
        vol_window=5
    )
    
    # Create data with price below MA and sufficient deviation
    dates = pd.date_range('2024-01-01', periods=20, freq='5min')
    data = pd.DataFrame({
        'open': [100] * 20,
        'high': [105] * 20,
        'low': [95] * 20,
        'close': [95] * 20,  # Below MA
        'volume': [2000] * 20  # Above average
    }, index=dates)
    
    data = strategy.calculate_indicators(data)
    
    # Should return hold for insufficient data
    signal = strategy.generate_signal(data, 3, None)
    assert signal['action'] == 'hold'
    
    # Should potentially return buy if conditions met
    signal = strategy.generate_signal(data, 10, None)
    assert signal['action'] in ['buy', 'hold']


def test_generate_signal_with_position():
    """Test signal generation when position is open."""
    strategy = MeanReversionStrategy(
        ma_window=5,
        hold_bars=3,
        sl_pct=0.02,
        tp_pct=0.03
    )
    
    dates = pd.date_range('2024-01-01', periods=20, freq='5min')
    data = pd.DataFrame({
        'open': [100] * 20,
        'high': [110] * 20,
        'low': [95] * 20,
        'close': [100] * 20,
        'volume': [1000] * 20
    }, index=dates)
    
    data = strategy.calculate_indicators(data)
    
    position = {
        'entry_price': 100.0,
        'quantity': 1.0,
        'entry_index': 10,
        'side': 'buy'
    }
    
    # Test timeout exit
    signal = strategy.generate_signal(data, 13, position)  # 3 bars held
    assert signal['action'] == 'sell'
    assert signal['reason'] == 'timeout'

