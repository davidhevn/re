"""
Paper trading execution engine.
"""
import logging
import time
import pandas as pd
from typing import Optional, Dict, Any
from src.risk import RiskManager
from src.db import Database
from src.utils import calculate_simple_pnl

logger = logging.getLogger(__name__)


class PaperExecution:
    """Paper trading execution engine (no real money)."""
    
    def __init__(
        self,
        db: Database,
        risk_manager: RiskManager,
        symbol: str,
        initial_equity: float = 10000.0
    ):
        """
        Initialize paper execution engine.
        
        Args:
            db: Database instance
            risk_manager: Risk manager instance
            symbol: Trading symbol
            initial_equity: Initial equity in USDT
        """
        self.db = db
        self.risk_manager = risk_manager
        self.symbol = symbol
        self.initial_equity = initial_equity
        
        # Load state from database
        self._load_state()
    
    def _load_state(self):
        """Load bot state from database."""
        equity_str = self.db.get_bot_state('equity')
        if equity_str:
            self.equity = float(equity_str)
        else:
            self.equity = self.initial_equity
            self.db.set_bot_state('equity', str(self.equity))
        
        logger.info(f"Loaded state: equity={self.equity:.2f} USDT")
    
    def _save_state(self):
        """Save bot state to database."""
        self.db.set_bot_state('equity', str(self.equity))
    
    def get_equity(self) -> float:
        """Get current equity."""
        return self.equity
    
    def get_open_position(self) -> Optional[Dict[str, Any]]:
        """
        Get current open position.
        
        Returns:
            Position dictionary or None
        """
        trades_df = self.db.get_trades(trade_type='paper', limit=1)
        
        if trades_df.empty:
            return None
        
        latest_trade = trades_df.iloc[0]
        
        # If trade has exit_time, it's closed
        if pd.isna(latest_trade['exit_time']):
            return {
                'id': latest_trade['id'],
                'side': latest_trade['side'],
                'entry_price': latest_trade['entry_price'],
                'quantity': latest_trade['quantity'],
                'entry_time': latest_trade['entry_time']
            }
        
        return None
    
    def execute_buy(
        self,
        price: float,
        timestamp: int,
        stop_loss_pct: float
    ) -> Optional[Dict[str, Any]]:
        """
        Execute buy order (paper trade).
        
        Args:
            price: Entry price
            timestamp: Timestamp (ms)
            stop_loss_pct: Stop loss percentage
        
        Returns:
            Trade dictionary or None if execution failed
        """
        # Check if we already have an open position
        if self.get_open_position():
            logger.warning("Cannot buy: position already open")
            return None
        
        # Calculate position size
        quantity = self.risk_manager.calculate_position_size(
            equity=self.equity,
            entry_price=price,
            stop_loss_pct=stop_loss_pct
        )
        
        if quantity <= 0:
            logger.warning("Cannot buy: position size is zero")
            return None
        
        # Apply slippage and fees
        effective_price = self.risk_manager.apply_slippage(price, 'buy')
        cost = effective_price * quantity
        cost_with_fees = self.risk_manager.apply_fees(cost, is_entry=True)
        
        # Check if we have enough equity
        if cost_with_fees > self.equity:
            logger.warning(f"Cannot buy: insufficient equity (need {cost_with_fees:.2f}, have {self.equity:.2f})")
            return None
        
        # Execute trade
        trade = {
            'trade_type': 'paper',
            'symbol': self.symbol,
            'side': 'buy',
            'entry_price': effective_price,
            'quantity': quantity,
            'qty': quantity,  # Add qty field for consistency
            'entry_time': timestamp,
            'exit_price': None,
            'exit_time': None,
            'pnl': None,
            'pnl_pct': None,
            'reason': None
        }
        
        self.db.insert_trade(trade)
        
        # Update equity (subtract cost)
        self.equity -= cost_with_fees
        self._save_state()
        
        # Record equity
        self.db.insert_equity(timestamp, self.equity)
        
        logger.info(
            f"BUY executed: {quantity:.6f} {self.symbol} @ {effective_price:.2f} "
            f"(cost: {cost_with_fees:.2f} USDT, equity: {self.equity:.2f} USDT)"
        )
        
        return trade
    
    def execute_sell(
        self,
        price: float,
        timestamp: int,
        reason: str,
        position: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Execute sell order (paper trade).
        
        Args:
            price: Exit price
            timestamp: Timestamp (ms)
            reason: Exit reason
            position: Open position dictionary
        
        Returns:
            Updated trade dictionary or None if execution failed
        """
        # Get position details
        entry_price = position['entry_price']
        quantity = position['quantity']
        side = position['side']
        
        if side != 'buy':
            logger.warning(f"Cannot sell: position side is {side}")
            return None
        
        # Apply slippage and fees
        effective_price = self.risk_manager.apply_slippage(price, 'sell')
        proceeds = effective_price * quantity
        proceeds_with_fees = self.risk_manager.apply_fees(proceeds, is_entry=False)
        
        # Calculate P&L (detailed with fees)
        pnl_result = self.risk_manager.calculate_pnl(
            entry_price=entry_price,
            exit_price=effective_price,
            quantity=quantity,
            side='buy'
        )
        
        # Calculate simple PnL: (exit_price - entry_price) / entry_price
        simple_pnl = calculate_simple_pnl(entry_price, effective_price)
        
        # Update equity (add proceeds)
        self.equity += proceeds_with_fees
        self._save_state()
        
        # Update existing trade record
        trade_id = position.get('id')
        if trade_id:
            self.db.update_trade(trade_id, {
                'exit_price': effective_price,
                'exit_time': timestamp,
                'pnl': simple_pnl,  # Simple PnL percentage
                'pnl_pct': pnl_result['pnl_pct'],  # Keep detailed PnL with fees
                'reason': reason
            })
            trade = {
                'id': trade_id,
                'entry_price': entry_price,
                'exit_price': effective_price,
                'quantity': quantity,
                'qty': quantity,  # Add qty field
                'entry_time': position['entry_time'],
                'exit_time': timestamp,
                'pnl': simple_pnl,  # Simple PnL percentage
                'pnl_pct': pnl_result['pnl_pct'],  # Keep detailed PnL with fees
                'reason': reason
            }
        else:
            # Fallback: insert new record if ID not available
            trade = {
                'trade_type': 'paper',
                'symbol': self.symbol,
                'side': 'buy',
                'entry_price': entry_price,
                'exit_price': effective_price,
                'quantity': quantity,
                'qty': quantity,  # Add qty field
                'entry_time': position['entry_time'],
                'exit_time': timestamp,
                'pnl': simple_pnl,  # Simple PnL percentage
                'pnl_pct': pnl_result['pnl_pct'],  # Keep detailed PnL with fees
                'reason': reason
            }
            self.db.insert_trade(trade)
        
        # Record equity
        self.db.insert_equity(timestamp, self.equity)
        
        logger.info(
            f"SELL executed: {quantity:.6f} {self.symbol} @ {effective_price:.2f} "
            f"(proceeds: {proceeds_with_fees:.2f} USDT, P&L: {pnl_result['pnl']:.2f} USDT "
            f"({pnl_result['pnl_pct']*100:.2f}%), equity: {self.equity:.2f} USDT, reason: {reason})"
        )
        
        return trade

