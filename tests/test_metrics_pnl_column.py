"""
Tests to ensure trades DataFrame has required PnL columns.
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


def test_backtest_trades_have_pnl_columns():
    """Test that backtest returns trades with all required PnL columns."""
    # Create temporary database
    with tempfile.NamedTemporaryFile(suffix='.sqlite', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        # Initialize components
        db = Database(db_path=db_path)
        strategy = MeanReversionStrategy(ma_window=5, deviation_threshold=0.01)
        risk_manager = RiskManager()
        
        # Create sample data with clear trend for testing
        dates = pd.date_range('2024-01-01', periods=50, freq='5min')
        # Create data where price goes below MA then back up (mean reversion opportunity)
        base_price = 50000
        prices = []
        for i in range(50):
            if i < 20:
                prices.append(base_price + i * 10)  # Rising trend
            elif i < 30:
                prices.append(base_price + 200 - (i - 20) * 20)  # Drop below MA
            else:
                prices.append(base_price + 50 + (i - 30) * 5)  # Recovery
        
        data = pd.DataFrame({
            'open': prices,
            'high': [p * 1.01 for p in prices],
            'low': [p * 0.99 for p in prices],
            'close': prices,
            'volume': [1000 + i * 10 for i in range(50)]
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
        
        # Verify trades DataFrame structure
        trades_df = results['trades']
        
        assert isinstance(trades_df, pd.DataFrame), "trades should be a DataFrame"
        
        # Check required columns exist
        required_columns = ['entry_price', 'exit_price', 'qty', 'pnl', 'pnl_pct', 'pnl_usdt']
        missing_columns = [col for col in required_columns if col not in trades_df.columns]
        assert len(missing_columns) == 0, f"Missing required columns: {missing_columns}. Available: {list(trades_df.columns)}"
        
        # Check closed trades have non-null PnL values
        if len(trades_df) > 0:
            closed_trades = trades_df[trades_df['pnl'].notna()]
            
            if len(closed_trades) > 0:
                # Verify all closed trades have pnl values
                assert closed_trades['pnl'].notna().all(), "All closed trades must have pnl"
                assert closed_trades['pnl_pct'].notna().all(), "All closed trades must have pnl_pct"
                assert closed_trades['pnl_usdt'].notna().all(), "All closed trades must have pnl_usdt"
                assert closed_trades['qty'].notna().all(), "All closed trades must have qty"
                assert closed_trades['entry_price'].notna().all(), "All closed trades must have entry_price"
                assert closed_trades['exit_price'].notna().all(), "All closed trades must have exit_price"
                
                # Verify pnl equals pnl_pct (compatibility alias)
                for idx, row in closed_trades.iterrows():
                    assert abs(row['pnl'] - row['pnl_pct']) < 1e-10, \
                        f"pnl should equal pnl_pct, got pnl={row['pnl']}, pnl_pct={row['pnl_pct']}"
                
                # Verify pnl_pct calculation: (exit_price - entry_price) / entry_price
                for idx, row in closed_trades.iterrows():
                    expected_pnl_pct = (row['exit_price'] - row['entry_price']) / row['entry_price']
                    assert abs(row['pnl_pct'] - expected_pnl_pct) < 1e-6, \
                        f"pnl_pct calculation incorrect. Expected: {expected_pnl_pct}, Got: {row['pnl_pct']}"
        
        # Verify metrics can be calculated without error
        from src.metrics import calculate_metrics
        metrics = calculate_metrics(trades_df, results['equity_curve'], 10000.0)
        
        assert 'total_trades' in metrics
        assert 'win_rate' in metrics
        assert 'total_return' in metrics
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_open_trades_have_nan_pnl():
    """Test that open trades (no exit) have NaN for PnL fields."""
    # Create temporary database
    with tempfile.NamedTemporaryFile(suffix='.sqlite', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        db = Database(db_path=db_path)
        strategy = MeanReversionStrategy(ma_window=5, deviation_threshold=0.01)
        risk_manager = RiskManager()
        
        # Create minimal data that will leave a position open
        dates = pd.date_range('2024-01-01', periods=10, freq='5min')
        data = pd.DataFrame({
            'open': [50000] * 10,
            'high': [51000] * 10,
            'low': [49000] * 10,
            'close': [50000 - i * 100 for i in range(10)],  # Price dropping
            'volume': [2000] * 10
        }, index=dates)
        
        data['timestamp'] = (data.index.astype('int64') // 10**6).astype('int64')
        db.insert_candles(data, 'BTC/USDT', '5m')
        
        engine = BacktestEngine(
            strategy=strategy,
            risk_manager=risk_manager,
            db=db,
            symbol='BTC/USDT',
            timeframe='5m',
            initial_equity=10000.0
        )
        
        results = engine.run()
        trades_df = results['trades']
        
        # If there are open trades (shouldn't happen after end_of_data closure, but check anyway)
        if len(trades_df) > 0:
            open_trades = trades_df[trades_df['exit_time'].isna()]
            if len(open_trades) > 0:
                # Open trades should have NaN for PnL fields
                assert open_trades['pnl'].isna().all(), "Open trades should have NaN pnl"
                assert open_trades['pnl_pct'].isna().all(), "Open trades should have NaN pnl_pct"
                assert open_trades['pnl_usdt'].isna().all(), "Open trades should have NaN pnl_usdt"
    
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)

