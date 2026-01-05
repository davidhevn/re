"""
Backtesting engine.
"""
import logging
import json
from pathlib import Path
from typing import Optional, Dict, Any
import pandas as pd
import numpy as np
from src.strategy_meanrev import MeanReversionStrategy
from src.risk import RiskManager
from src.db import Database
from src.metrics import calculate_metrics
from src.utils import datetime_to_timestamp, timestamp_to_datetime, calculate_simple_pnl
from src.strategy_debug import StrategyDebugger
from src.portfolio import Portfolio

logger = logging.getLogger(__name__)


class BacktestEngine:
    """Backtesting engine with no look-ahead bias."""
    
    def __init__(
        self,
        strategy: MeanReversionStrategy,
        risk_manager: RiskManager,
        db: Database,
        symbol: str,
        timeframe: str,
        initial_equity: float = 10000.0
    ):
        """
        Initialize backtest engine.
        
        Args:
            strategy: Strategy instance
            risk_manager: Risk manager instance
            db: Database instance
            symbol: Trading symbol
            timeframe: Timeframe string
            initial_equity: Initial equity
        """
        self.strategy = strategy
        self.risk_manager = risk_manager
        self.db = db
        self.symbol = symbol
        self.timeframe = timeframe
        self.initial_equity = initial_equity
    
    def run(
        self,
        start_timestamp: Optional[int] = None,
        end_timestamp: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Run backtest on historical data.
        
        Args:
            start_timestamp: Start timestamp (ms)
            end_timestamp: End timestamp (ms)
        
        Returns:
            Dictionary with backtest results and metrics
        """
        logger.info("Starting backtest...")
        
        # Load historical data
        data = self.db.get_candles(
            symbol=self.symbol,
            timeframe=self.timeframe,
            start_timestamp=start_timestamp,
            end_timestamp=end_timestamp
        )
        
        if data.empty:
            raise ValueError("No historical data available for backtest")
        
        # Ensure data is sorted by time (ascending) - critical for no look-ahead bias
        if not data.index.is_monotonic_increasing:
            logger.warning("Data not sorted chronologically, sorting now...")
            data = data.sort_index()
        
        logger.info(f"Loaded {len(data)} candles for backtest")
        logger.info(f"Data range: {data.index[0]} to {data.index[-1]}")
        
        # Calculate indicators
        data = self.strategy.calculate_indicators(data)
        
        # Debug: Analyze entry conditions
        debug_stats = StrategyDebugger.analyze_entry_conditions(
            data=data,
            ma_window=self.strategy.ma_window,
            deviation_threshold=self.strategy.deviation_threshold,
            vol_window=self.strategy.vol_window,
            volume_multiplier=self.strategy.volume_multiplier
        )
        StrategyDebugger.print_debug_summary(debug_stats)
        
        # Initialize portfolio state
        portfolio = Portfolio(initial_cash=self.initial_equity)
        position = None  # Strategy position tracking
        trades = []
        equity_curve = []
        
        # Record initial equity (critical for correct metrics)
        first_timestamp = int(data.index[0].timestamp() * 1000)
        initial_price = data.iloc[0]['close']
        initial_equity = portfolio.get_equity(initial_price)
        equity_curve.append({
            'timestamp': first_timestamp,
            'equity': initial_equity
        })
        
        # Debug counters
        opened_trades_count = 0
        closed_trades_count = 0
        signal_buy_count = 0
        signal_sell_count = 0
        
        # Iterate through candles (avoid look-ahead bias)
        for i in range(len(data)):
            current_bar = data.iloc[i]
            timestamp = int(current_bar.name.timestamp() * 1000)
            
            # Generate signal (no future data)
            signal = self.strategy.generate_signal(data, i, position)
            
            # Debug: Count signals
            if signal['action'] == 'buy':
                signal_buy_count += 1
            elif signal['action'] == 'sell':
                signal_sell_count += 1
            
            # Calculate current equity (mark-to-market)
            current_price = current_bar['close']
            current_equity = portfolio.get_equity(current_price)
            
            # Execute trades based on signal
            if signal['action'] == 'buy' and position is None and not portfolio.has_position():
                # Entry
                entry_price = signal['price']
                
                # Calculate position size in USDT based on current equity (mark-to-market)
                # Risk manager returns quantity, convert to USDT
                position_qty = self.risk_manager.calculate_position_size(
                    equity=current_equity,
                    entry_price=entry_price,
                    stop_loss_pct=self.strategy.sl_pct
                )
                position_usdt = position_qty * entry_price  # Convert quantity to USDT
                
                # Get slippage and fee from risk manager
                slippage_pct = getattr(self.risk_manager, 'slippage_pct', 0.0005)
                fee_pct = getattr(self.risk_manager, 'trading_fee_pct', 0.001)
                
                # Execute buy
                execution = portfolio.buy(
                    price=entry_price,
                    position_usdt=position_usdt,
                    slippage_pct=slippage_pct,
                    fee_pct=fee_pct
                )
                
                if execution['success']:
                    quantity = execution['quantity']
                    fill_price = execution['fill_price']
                    
                    position = {
                        'entry_price': fill_price,
                        'quantity': quantity,
                        'entry_index': i,
                        'entry_time': timestamp,
                        'side': 'buy'
                    }
                    
                    # Record trade entry
                    trade = {
                        'trade_type': 'backtest',
                        'symbol': self.symbol,
                        'side': 'buy',
                        'entry_price': fill_price,
                        'quantity': quantity,
                        'qty': quantity,
                        'entry_time': timestamp,
                        'exit_price': None,
                        'exit_time': None,
                        'pnl': None,
                        'pnl_pct': None,
                        'pnl_usdt': None,
                        'reason': None
                    }
                    trades.append(trade)
                    opened_trades_count += 1
                    
                    # Record equity after entry (mark-to-market)
                    equity_after = portfolio.get_equity(current_price)
                    equity_curve.append({
                        'timestamp': timestamp,
                        'equity': float(equity_after)
                    })
                    
                    logger.debug(
                        f"Entry at bar {i}: {quantity:.6f} @ {fill_price:.2f}, "
                        f"cash: {portfolio.cash_usdt:.2f}, equity: {equity_after:.2f}"
                    )
            
            elif signal['action'] == 'sell' and position is not None and portfolio.has_position():
                # Exit
                exit_price = signal.get('price', current_bar['close'])
                exit_reason = signal.get('reason', 'unknown')
                
                # Get slippage and fee from risk manager
                slippage_pct = getattr(self.risk_manager, 'slippage_pct', 0.0005)
                fee_pct = getattr(self.risk_manager, 'trading_fee_pct', 0.001)
                
                # Execute sell
                execution = portfolio.sell(
                    price=exit_price,
                    slippage_pct=slippage_pct,
                    fee_pct=fee_pct
                )
                
                if execution['success']:
                    fill_price = execution['exit_price']
                    quantity = execution['quantity']
                    pnl_usdt = execution['pnl_usdt']
                    entry_price = execution['entry_price']
                    
                    # Calculate PnL metrics
                    # pnl_pct: (exit_price - entry_price) / entry_price (simple percentage)
                    pnl_pct = calculate_simple_pnl(entry_price, fill_price)
                    
                    # pnl: compatibility alias for pnl_pct (for metrics.py)
                    pnl = pnl_pct
                    
                    # Update trade record
                    trade = trades[-1]  # Last trade is the open one
                    trade['exit_price'] = fill_price
                    trade['exit_time'] = timestamp
                    trade['pnl'] = pnl
                    trade['pnl_pct'] = pnl_pct
                    trade['pnl_usdt'] = pnl_usdt
                    trade['qty'] = quantity
                    trade['reason'] = exit_reason
                    
                    # Store trade in database
                    self.db.insert_trade(trade)
                    closed_trades_count += 1
                    
                    # Record equity after closing position (mark-to-market)
                    equity_after = portfolio.get_equity(current_price)
                    equity_curve.append({
                        'timestamp': timestamp,
                        'equity': float(equity_after)
                    })
                    
                    logger.debug(
                        f"Exit at bar {i}: {quantity:.6f} @ {fill_price:.2f}, "
                        f"pnl: {pnl_usdt:.2f} USDT, cash: {portfolio.cash_usdt:.2f}, "
                        f"equity: {equity_after:.2f}, reason: {exit_reason}"
                    )
                    
                    position = None
            else:
                # Record equity curve periodically (mark-to-market)
                # Record every bar to capture equity changes while position is open
                equity_curve.append({
                    'timestamp': timestamp,
                    'equity': float(current_equity)  # Mark-to-market equity
                })
        
        # Close any remaining open position at the end
        if position is not None and portfolio.has_position():
            last_bar = data.iloc[-1]
            exit_price = last_bar['close']
            timestamp = int(last_bar.name.timestamp() * 1000)
            
            # Get slippage and fee from risk manager
            slippage_pct = getattr(self.risk_manager, 'slippage_pct', 0.0005)
            fee_pct = getattr(self.risk_manager, 'trading_fee_pct', 0.001)
            
            # Execute sell
            execution = portfolio.sell(
                price=exit_price,
                slippage_pct=slippage_pct,
                fee_pct=fee_pct
            )
            
            if execution['success']:
                fill_price = execution['exit_price']
                quantity = execution['quantity']
                pnl_usdt = execution['pnl_usdt']
                entry_price = execution['entry_price']
                
                # Calculate PnL metrics
                pnl_pct = calculate_simple_pnl(entry_price, fill_price)
                pnl = pnl_pct
                
                trade = trades[-1]
                trade['exit_price'] = fill_price
                trade['exit_time'] = timestamp
                trade['pnl'] = pnl
                trade['pnl_pct'] = pnl_pct
                trade['pnl_usdt'] = pnl_usdt
                trade['qty'] = quantity
                trade['reason'] = 'end_of_data'
                
                self.db.insert_trade(trade)
                closed_trades_count += 1
                position = None
                
                # Record equity after closing position
                final_price = last_bar['close']
                equity_after = portfolio.get_equity(final_price)
                equity_curve.append({
                    'timestamp': timestamp,
                    'equity': float(equity_after)
                })
        
        # Record final equity (after all trades, mark-to-market)
        if len(data) > 0:
            final_timestamp = int(data.index[-1].timestamp() * 1000)
            final_price = data.iloc[-1]['close']
            total_equity_usdt = portfolio.get_equity(final_price)
            equity_curve.append({
                'timestamp': final_timestamp,
                'equity': float(total_equity_usdt)
            })
        
        # Debug: Print trade execution summary
        print("\n" + "=" * 60)
        print("BACKTEST EXECUTION SUMMARY")
        print("=" * 60)
        print(f"Buy signals generated: {signal_buy_count}")
        print(f"Sell signals generated: {signal_sell_count}")
        print(f"Trades opened: {opened_trades_count}")
        print(f"Trades closed: {closed_trades_count}")
        print("=" * 60 + "\n")
        
        # Convert trades to DataFrame
        trades_df = pd.DataFrame(trades)
        
        # Ensure all required columns exist (defensive check)
        required_columns = ['pnl', 'pnl_pct', 'pnl_usdt', 'qty', 'entry_price', 'exit_price']
        for col in required_columns:
            if col not in trades_df.columns:
                trades_df[col] = None
        
        # Ensure pnl column exists and is numeric (for metrics.py compatibility)
        if 'pnl' not in trades_df.columns:
            trades_df['pnl'] = None
        
        # Convert equity curve to DataFrame
        equity_df = pd.DataFrame(equity_curve)
        if not equity_df.empty:
            # Ensure equity column is float
            equity_df['equity'] = equity_df['equity'].astype(float)
            
            # Remove duplicates (keep last value for each timestamp)
            equity_df = equity_df.drop_duplicates(subset=['timestamp'], keep='last')
            
            # Sort by timestamp
            equity_df = equity_df.sort_values('timestamp')
            
            equity_df['timestamp'] = pd.to_datetime(equity_df['timestamp'], unit='ms')
            equity_df.set_index('timestamp', inplace=True)
            
            # Verify equity starts at initial_equity (within tolerance)
            first_equity = equity_df['equity'].iloc[0]
            last_equity = equity_df['equity'].iloc[-1]
            min_equity = equity_df['equity'].min()
            max_equity = equity_df['equity'].max()
            
            # Sanity checks: Print equity statistics
            logger.info("=" * 60)
            logger.info("EQUITY CURVE SANITY CHECKS")
            logger.info("=" * 60)
            logger.info(f"  First equity: {first_equity:.2f} USDT (expected: {self.initial_equity:.2f} USDT)")
            logger.info(f"  Last equity: {last_equity:.2f} USDT")
            logger.info(f"  Min equity: {min_equity:.2f} USDT ({min_equity/self.initial_equity*100:.2f}% of initial)")
            logger.info(f"  Max equity: {max_equity:.2f} USDT ({max_equity/self.initial_equity*100:.2f}% of initial)")
            logger.info(f"  Equity range: {max_equity - min_equity:.2f} USDT")
            
            # Verify equity_min is not near 0 just because cash is invested
            if min_equity > self.initial_equity * 0.9:
                logger.info(f"  ✓ Equity remains stable (min > 90% of initial) - mark-to-market working correctly")
            elif min_equity > self.initial_equity * 0.5:
                logger.info(f"  ⚠ Equity dropped but still reasonable (min > 50% of initial)")
            logger.info("=" * 60)
            
            if abs(first_equity - self.initial_equity) > 0.01:
                logger.warning(
                    f"Equity curve first value ({first_equity:.2f}) doesn't match initial equity "
                    f"({self.initial_equity:.2f})"
                )
            
            # Sanity check: equity should never drop below 50% unless prices crash significantly
            # (we have no leverage, so equity should stay relatively stable)
            if min_equity < self.initial_equity * 0.5:
                logger.warning(
                    f"WARNING: Equity dropped to {min_equity:.2f} USDT ({min_equity/self.initial_equity*100:.1f}% of initial). "
                    f"This may indicate a significant price drop or accounting issue."
                )
            
            # Critical check: equity should never be near zero with only a few trades
            if min_equity < self.initial_equity * 0.1:
                logger.error(
                    f"CRITICAL: Equity dropped to {min_equity:.2f} USDT - this suggests a bug! "
                    f"Initial equity was {self.initial_equity:.2f} USDT. "
                    f"Check if equity accounting is using mark-to-market correctly."
                )
            
            # Check if equity values look like prices (suspicious if they're in the thousands)
            if min_equity > 10000 and max_equity > 50000:
                logger.warning(
                    f"WARNING: Equity values ({min_equity:.2f} - {max_equity:.2f}) look like prices, "
                    f"not account equity! Expected range: ~{self.initial_equity:.2f} USDT"
                )
        
        # Calculate metrics
        metrics = calculate_metrics(trades_df, equity_df, self.initial_equity)
        
        logger.info(f"Backtest completed: {metrics['total_trades']} trades, "
                   f"Win rate: {metrics['win_rate']*100:.2f}%, "
                   f"Total return: {metrics['total_return_pct']*100:.2f}%")
        
        return {
            'metrics': metrics,
            'trades': trades_df,
            'equity_curve': equity_df
        }
    
    def save_results(self, results: Dict[str, Any], output_dir: str = "outputs"):
        """
        Save backtest results to files.
        
        Args:
            results: Backtest results dictionary
            output_dir: Output directory
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Save metrics as JSON
        metrics = results['metrics'].copy()
        
        # Convert numpy types to native Python types for JSON serialization
        for key, value in metrics.items():
            if isinstance(value, (np.integer, np.floating)):
                metrics[key] = float(value)
            elif isinstance(value, np.ndarray):
                metrics[key] = value.tolist()
        
        report_path = output_path / "report.json"
        with open(report_path, 'w') as f:
            json.dump(metrics, f, indent=2, default=str)
        
        logger.info(f"Saved backtest report to {report_path}")
        
        # Save equity curve as CSV
        equity_df = results['equity_curve']
        if not equity_df.empty:
            equity_path = output_path / "equity.csv"
            equity_df.to_csv(equity_path)
            logger.info(f"Saved equity curve to {equity_path}")

