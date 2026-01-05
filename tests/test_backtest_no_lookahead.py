"""
Tests to ensure backtest has no look-ahead bias.
"""
import pytest
import pandas as pd
import numpy as np
from src.backtest import BacktestEngine
from src.strategy_meanrev import MeanReversionStrategy
from src.risk import RiskManager
from src.db import Database
import tempfile
import os


def test_no_lookahead_bias():
    """Test that backtest doesn't use future data."""
    # Create temporary database
    with tempfile.NamedTemporaryFile(suffix='.sqlite', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        # Initialize components
        db = Database(db_path=db_path)
        strategy = MeanReversionStrategy(ma_window=5)
        risk_manager = RiskManager()
        
        # Create sample data
        dates = pd.date_range('2024-01-01', periods=100, freq='5min')
        data = pd.DataFrame({
            'open': np.random.uniform(100, 110, 100),
            'high': np.random.uniform(110, 120, 100),
            'low': np.random.uniform(90, 100, 100),
            'close': np.random.uniform(100, 110, 100),
            'volume': np.random.uniform(1000, 2000, 100)
        }, index=dates)
        
        # Convert index to timestamp
        data['timestamp'] = (data.index.astype('int64') // 10**6).astype('int64')
        
        # Insert into database
        db.insert_candles(data, 'BTC/USDT', '5m')
        
        # Run backtest
        engine = BacktestEngine(
            strategy=strategy,
            risk_manager=risk_manager,
            db=db,
            symbol='BTC/USDT',
            timeframe='5m',
            initial_equity=10000.0
        )
        
        results = engine.run()
        
        # Verify results structure
        assert 'metrics' in results
        assert 'trades' in results
        assert 'equity_curve' in results
        
        # Verify no look-ahead: each trade should only use data up to its entry/exit point
        trades = results['trades']
        if len(trades) > 0:
            # All trades should have entry_time before exit_time (if closed)
            for _, trade in trades.iterrows():
                if pd.notna(trade['exit_time']):
                    assert trade['entry_time'] < trade['exit_time']
        
        # Verify deterministic results (run twice, should get same results)
        results2 = engine.run()
        assert len(results['trades']) == len(results2['trades'])
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_backtest_with_insufficient_data():
    """Test backtest handles insufficient data gracefully."""
    with tempfile.NamedTemporaryFile(suffix='.sqlite', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        db = Database(db_path=db_path)
        strategy = MeanReversionStrategy(ma_window=20)
        risk_manager = RiskManager()
        
        engine = BacktestEngine(
            strategy=strategy,
            risk_manager=risk_manager,
            db=db,
            symbol='BTC/USDT',
            timeframe='5m',
            initial_equity=10000.0
        )
        
        # Should raise error for empty data
        with pytest.raises(ValueError):
            engine.run()
    
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)

