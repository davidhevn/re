"""
Performance metrics calculation module.
"""
import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List
from src.utils import safe_divide

logger = logging.getLogger(__name__)


def calculate_metrics(
    trades: pd.DataFrame,
    equity_curve: pd.DataFrame,
    initial_equity: float
) -> Dict[str, Any]:
    """
    Calculate comprehensive performance metrics.
    
    Args:
        trades: DataFrame with trade records (must have 'pnl', 'pnl_pct' columns)
        equity_curve: DataFrame with equity over time (must have 'equity' column)
        initial_equity: Initial equity
    
    Returns:
        Dictionary with performance metrics
    """
    metrics = {}
    
    # Defensive check: ensure required columns exist
    required_columns = ['pnl']
    missing_columns = [col for col in required_columns if col not in trades.columns]
    if missing_columns:
        raise ValueError(
            f"Trades DataFrame is missing required columns: {missing_columns}. "
            f"Available columns: {list(trades.columns)}. "
            f"Ensure backtest properly calculates and includes 'pnl' column for all trades."
        )
    
    # Trade statistics
    # Filter closed trades (those with non-null pnl)
    closed_trades = trades[trades['pnl'].notna()].copy()
    
    if len(closed_trades) == 0:
        return {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'win_rate': 0.0,
            'total_return': 0.0,
            'total_return_pct': 0.0,
            'avg_return': 0.0,
            'avg_win': 0.0,
            'avg_loss': 0.0,
            'max_drawdown': 0.0,
            'max_drawdown_pct': 0.0,
            'sharpe_ratio': 0.0,
            'initial_equity': initial_equity,
            'final_equity': initial_equity
        }
    
    # Basic trade counts
    metrics['total_trades'] = len(closed_trades)
    
    # Determine winning/losing trades using pnl_usdt (USDT) if available, else pnl (percentage)
    if 'pnl_usdt' in closed_trades.columns and closed_trades['pnl_usdt'].notna().any():
        winning_trades = closed_trades[closed_trades['pnl_usdt'] > 0]
        losing_trades = closed_trades[closed_trades['pnl_usdt'] <= 0]
    else:
        # Fallback to pnl (percentage)
        winning_trades = closed_trades[closed_trades['pnl'] > 0]
        losing_trades = closed_trades[closed_trades['pnl'] <= 0]
    
    metrics['winning_trades'] = len(winning_trades)
    metrics['losing_trades'] = len(losing_trades)
    metrics['win_rate'] = safe_divide(len(winning_trades), len(closed_trades), 0.0)
    
    # Returns - Calculate from equity curve (most accurate)
    # Total return must equal (final_equity - initial_equity)
    if not equity_curve.empty and 'equity' in equity_curve.columns:
        equity_values = equity_curve['equity'].values
        final_equity = float(equity_values[-1])
        
        # Total return in USDT: final_equity - initial_equity
        total_return_usdt = final_equity - initial_equity
        
        # Total return percentage: (final_equity / initial_equity - 1)
        total_return_pct = safe_divide(final_equity, initial_equity, 0.0) - 1.0
        
        metrics['total_return'] = total_return_usdt
        metrics['total_return_pct'] = total_return_pct
        
        # Average return per trade (use pnl_usdt if available)
        if 'pnl_usdt' in closed_trades.columns and closed_trades['pnl_usdt'].notna().any():
            metrics['avg_return'] = closed_trades['pnl_usdt'].mean()
        else:
            # Fallback: calculate from total return divided by number of trades
            metrics['avg_return'] = safe_divide(total_return_usdt, len(closed_trades), 0.0)
    else:
        # Fallback: calculate from trades if equity curve not available
        if 'pnl_usdt' in closed_trades.columns and closed_trades['pnl_usdt'].notna().any():
            total_pnl_usdt = closed_trades['pnl_usdt'].sum()
            metrics['total_return'] = total_pnl_usdt
            metrics['total_return_pct'] = safe_divide(total_pnl_usdt, initial_equity, 0.0)
            metrics['avg_return'] = closed_trades['pnl_usdt'].mean()
        else:
            # Last resort: estimate from pnl percentage
            if 'entry_price' in closed_trades.columns and 'qty' in closed_trades.columns:
                # Estimate notional and calculate
                avg_notional = (closed_trades['entry_price'] * closed_trades['qty']).mean()
                total_pnl_pct = closed_trades['pnl'].sum()
                total_pnl_usdt = total_pnl_pct * avg_notional * len(closed_trades)
                metrics['total_return'] = total_pnl_usdt
                metrics['total_return_pct'] = safe_divide(total_pnl_usdt, initial_equity, 0.0)
                metrics['avg_return'] = safe_divide(total_pnl_usdt, len(closed_trades), 0.0)
            else:
                metrics['total_return'] = 0.0
                metrics['total_return_pct'] = 0.0
                metrics['avg_return'] = 0.0
    
    # Win/Loss statistics (use pnl_usdt for USDT values, pnl for percentage-based)
    if 'pnl_usdt' in closed_trades.columns and closed_trades['pnl_usdt'].notna().any():
        # Use pnl_usdt for win/loss in USDT
        winning_trades_usdt = winning_trades[winning_trades['pnl_usdt'].notna()] if len(winning_trades) > 0 else pd.DataFrame()
        losing_trades_usdt = losing_trades[losing_trades['pnl_usdt'].notna()] if len(losing_trades) > 0 else pd.DataFrame()
        
        if len(winning_trades_usdt) > 0:
            metrics['avg_win'] = winning_trades_usdt['pnl_usdt'].mean()
            metrics['max_win'] = winning_trades_usdt['pnl_usdt'].max()
        else:
            metrics['avg_win'] = 0.0
            metrics['max_win'] = 0.0
        
        if len(losing_trades_usdt) > 0:
            metrics['avg_loss'] = losing_trades_usdt['pnl_usdt'].mean()
            metrics['max_loss'] = losing_trades_usdt['pnl_usdt'].min()
        else:
            metrics['avg_loss'] = 0.0
            metrics['max_loss'] = 0.0
        
        # Profit factor using pnl_usdt
        gross_profit = winning_trades_usdt['pnl_usdt'].sum() if len(winning_trades_usdt) > 0 else 0.0
        gross_loss = abs(losing_trades_usdt['pnl_usdt'].sum()) if len(losing_trades_usdt) > 0 else 0.0
        metrics['profit_factor'] = safe_divide(gross_profit, gross_loss, 0.0)
    else:
        # Fallback: use pnl (percentage) for win/loss
        if len(winning_trades) > 0:
            metrics['avg_win'] = winning_trades['pnl'].mean()
            metrics['max_win'] = winning_trades['pnl'].max()
        else:
            metrics['avg_win'] = 0.0
            metrics['max_win'] = 0.0
        
        if len(losing_trades) > 0:
            metrics['avg_loss'] = losing_trades['pnl'].mean()
            metrics['max_loss'] = losing_trades['pnl'].min()
        else:
            metrics['avg_loss'] = 0.0
            metrics['max_loss'] = 0.0
        
        # Profit factor using pnl
        gross_profit = winning_trades['pnl'].sum() if len(winning_trades) > 0 else 0.0
        gross_loss = abs(losing_trades['pnl'].sum()) if len(losing_trades) > 0 else 0.0
        metrics['profit_factor'] = safe_divide(gross_profit, gross_loss, 0.0)
    
    # Equity curve metrics
    if not equity_curve.empty and 'equity' in equity_curve.columns:
        # Ensure equity values are float and handle NaNs
        equity_series = equity_curve['equity'].astype(float)
        
        # Remove any NaN values (shouldn't exist, but defensive)
        equity_series = equity_series.dropna()
        
        if len(equity_series) == 0:
            metrics['final_equity'] = initial_equity
            metrics['max_drawdown'] = 0.0
            metrics['max_drawdown_pct'] = 0.0
            metrics['sharpe_ratio'] = 0.0
        else:
            # Sanity checks: Log equity series statistics
            equity_min = float(equity_series.min())
            equity_max = float(equity_series.max())
            equity_first = float(equity_series.iloc[0])
            equity_last = float(equity_series.iloc[-1])
            
            logger.info(f"Equity series sanity check:")
            logger.info(f"  First equity: {equity_first:.2f} USDT")
            logger.info(f"  Last equity: {equity_last:.2f} USDT")
            logger.info(f"  Min equity: {equity_min:.2f} USDT")
            logger.info(f"  Max equity: {equity_max:.2f} USDT")
            logger.info(f"  Equity range: {equity_max - equity_min:.2f} USDT")
            
            # Validate equity series
            if equity_first < initial_equity * 0.5 or equity_first > initial_equity * 1.5:
                logger.warning(f"First equity ({equity_first:.2f}) doesn't match initial equity ({initial_equity:.2f})")
            
            if equity_min < initial_equity * 0.1:
                logger.warning(f"Equity dropped to {equity_min:.2f} USDT - suspiciously low!")
            
            # Final equity
            final_equity = equity_last
            metrics['final_equity'] = final_equity
            
            # Maximum drawdown using STANDARD peak-to-trough method
            # Convert to numpy array for calculation
            equity_values = equity_series.values
            
            # peak = cumulative maximum (running peak)
            peak = np.maximum.accumulate(equity_values)
            
            # drawdown in USDT: equity - peak (negative when below peak)
            dd_usdt_series = equity_values - peak
            
            # drawdown in percentage: (equity - peak) / peak (negative when below peak)
            # Avoid division by zero
            dd_pct_series = np.where(peak > 0, dd_usdt_series / peak, 0.0)
            
            # Maximum drawdown (most negative value)
            max_dd_usdt = float(dd_usdt_series.min())  # Negative value
            max_dd_pct = float(dd_pct_series.min())     # Negative value (e.g., -0.05 = -5%)
            
            # Report drawdown as positive magnitude (standard convention)
            metrics['max_drawdown'] = abs(max_dd_usdt)  # Report as positive USDT
            metrics['max_drawdown_pct'] = abs(max_dd_pct)  # Report as positive percentage
            
            logger.info(f"Drawdown calculation:")
            logger.info(f"  Max drawdown USDT: {metrics['max_drawdown']:.2f} USDT")
            logger.info(f"  Max drawdown %: {metrics['max_drawdown_pct']*100:.2f}%")
        
        # Sharpe ratio (simplified, annualized)
        if len(equity_values) > 1:
            returns = np.diff(equity_values) / equity_values[:-1]
            if len(returns) > 0 and returns.std() > 0:
                # Annualized Sharpe (assuming daily returns, adjust multiplier as needed)
                sharpe = (returns.mean() / returns.std()) * np.sqrt(252)  # Annualized
                metrics['sharpe_ratio'] = sharpe
            else:
                metrics['sharpe_ratio'] = 0.0
        else:
            metrics['sharpe_ratio'] = 0.0
    else:
        # No equity curve available - estimate from trades
        if 'pnl_usdt' in closed_trades.columns and closed_trades['pnl_usdt'].notna().any():
            total_pnl_usdt = closed_trades['pnl_usdt'].sum()
            metrics['final_equity'] = initial_equity + total_pnl_usdt
        else:
            metrics['final_equity'] = initial_equity
        metrics['max_drawdown'] = 0.0
        metrics['max_drawdown_pct'] = 0.0
        metrics['sharpe_ratio'] = 0.0
    
    metrics['initial_equity'] = initial_equity
    
    return metrics

