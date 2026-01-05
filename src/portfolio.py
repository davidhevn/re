"""
Portfolio state management for backtesting and paper trading.
"""
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class Portfolio:
    """Portfolio state with cash and position tracking."""
    
    def __init__(self, initial_cash: float = 10000.0):
        """
        Initialize portfolio.
        
        Args:
            initial_cash: Initial cash in USDT
        """
        self.cash_usdt = float(initial_cash)
        self.position_qty = 0.0
        self.entry_price = 0.0
        self.fees_paid_usdt = 0.0
    
    def get_equity(self, current_price: float) -> float:
        """
        Calculate current equity (mark-to-market).
        
        Args:
            current_price: Current market price
        
        Returns:
            Total equity = cash + position_value
        """
        position_value = self.position_qty * current_price
        return self.cash_usdt + position_value
    
    def has_position(self) -> bool:
        """Check if portfolio has an open position."""
        return self.position_qty > 0
    
    def get_position_info(self) -> Optional[Dict[str, Any]]:
        """
        Get current position information.
        
        Returns:
            Position dictionary or None if no position
        """
        if not self.has_position():
            return None
        
        return {
            'quantity': self.position_qty,
            'entry_price': self.entry_price,
            'side': 'buy'  # Only long positions for now
        }
    
    def buy(
        self,
        price: float,
        position_usdt: float,
        slippage_pct: float,
        fee_pct: float
    ) -> Dict[str, Any]:
        """
        Execute buy order.
        
        Args:
            price: Entry price
            position_usdt: Position size in USDT (before fees)
            slippage_pct: Slippage percentage
            fee_pct: Trading fee percentage
        
        Returns:
            Dictionary with execution details
        """
        # Cap position size to available cash
        position_usdt = min(position_usdt, self.cash_usdt)
        
        if position_usdt <= 0:
            return {
                'success': False,
                'reason': 'insufficient_cash',
                'quantity': 0.0
            }
        
        # Apply slippage: buy at higher price
        fill_price = price * (1 + slippage_pct)
        
        # Calculate fee
        fee = position_usdt * fee_pct
        
        # Calculate quantity: (position_usdt - fee) / fill_price
        quantity = (position_usdt - fee) / fill_price
        
        # Update portfolio
        self.cash_usdt -= position_usdt
        self.position_qty += quantity
        self.entry_price = fill_price
        self.fees_paid_usdt += fee
        
        logger.debug(
            f"BUY executed: {quantity:.6f} @ {fill_price:.2f}, "
            f"position_usdt: {position_usdt:.2f}, fee: {fee:.2f}, "
            f"cash_after: {self.cash_usdt:.2f}"
        )
        
        return {
            'success': True,
            'quantity': quantity,
            'fill_price': fill_price,
            'fee': fee,
            'position_usdt': position_usdt
        }
    
    def sell(
        self,
        price: float,
        slippage_pct: float,
        fee_pct: float
    ) -> Dict[str, Any]:
        """
        Execute sell order (close position).
        
        Args:
            price: Exit price
            slippage_pct: Slippage percentage
            fee_pct: Trading fee percentage
        
        Returns:
            Dictionary with execution details
        """
        if not self.has_position():
            return {
                'success': False,
                'reason': 'no_position',
                'proceeds': 0.0
            }
        
        # Apply slippage: sell at lower price
        fill_price = price * (1 - slippage_pct)
        
        # Calculate notional and fee
        notional = self.position_qty * fill_price
        fee = notional * fee_pct
        
        # Calculate proceeds after fee
        proceeds = notional - fee
        
        # Calculate P&L
        entry_cost = self.position_qty * self.entry_price
        pnl_usdt = proceeds - entry_cost
        
        # Update portfolio
        self.cash_usdt += proceeds
        self.fees_paid_usdt += fee
        
        # Store position info before clearing
        position_info = {
            'quantity': self.position_qty,
            'entry_price': self.entry_price,
            'exit_price': fill_price,
            'pnl_usdt': pnl_usdt
        }
        
        # Clear position
        self.position_qty = 0.0
        self.entry_price = 0.0
        
        logger.debug(
            f"SELL executed: {position_info['quantity']:.6f} @ {fill_price:.2f}, "
            f"proceeds: {proceeds:.2f}, fee: {fee:.2f}, pnl: {pnl_usdt:.2f}, "
            f"cash_after: {self.cash_usdt:.2f}"
        )
        
        return {
            'success': True,
            'proceeds': proceeds,
            'fee': fee,
            'pnl_usdt': pnl_usdt,
            **position_info
        }

