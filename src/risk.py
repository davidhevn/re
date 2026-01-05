"""
Risk management module.
"""
import logging
from typing import Dict, Any
from src.utils import safe_divide

logger = logging.getLogger(__name__)


class RiskManager:
    """Risk management for position sizing and limits."""
    
    def __init__(
        self,
        risk_per_trade: float = 0.02,
        max_position_size: float = 1.0,
        max_open_positions: int = 1,
        trading_fee_pct: float = 0.001,
        slippage_pct: float = 0.0005
    ):
        """
        Initialize risk manager.
        
        Args:
            risk_per_trade: Fraction of equity to risk per trade (e.g., 0.02 = 2%)
            max_position_size: Maximum position size as fraction of equity (1.0 = 100%)
            max_open_positions: Maximum concurrent open positions
            trading_fee_pct: Trading fee percentage (e.g., 0.001 = 0.1%)
            slippage_pct: Slippage percentage (e.g., 0.0005 = 0.05%)
        """
        self.risk_per_trade = risk_per_trade
        self.max_position_size = max_position_size
        self.max_open_positions = max_open_positions
        self.trading_fee_pct = trading_fee_pct
        self.slippage_pct = slippage_pct
    
    def calculate_position_size(
        self,
        equity: float,
        entry_price: float,
        stop_loss_pct: float
    ) -> float:
        """
        Calculate position size based on fixed fractional risk.
        
        Formula:
            risk_amount = equity * risk_per_trade
            position_usdt = risk_amount / stop_loss_pct
            position_size = position_usdt / entry_price
        
        Args:
            equity: Current equity
            entry_price: Entry price
            stop_loss_pct: Stop loss percentage (e.g., 0.02 = 2%)
        
        Returns:
            Position size (quantity)
        """
        if equity <= 0 or entry_price <= 0 or stop_loss_pct <= 0:
            return 0.0
        
        # Risk amount in USDT
        risk_amount = equity * self.risk_per_trade
        
        # Position size in USDT (based on stop loss)
        position_usdt = risk_amount / stop_loss_pct
        
        # Cap position size to max_position_size of equity
        max_position_usdt = equity * self.max_position_size
        position_usdt = min(position_usdt, max_position_usdt)
        
        # Convert to quantity
        position_size = position_usdt / entry_price
        
        logger.debug(
            f"Position sizing: equity={equity:.2f}, risk_amount={risk_amount:.2f}, "
            f"position_usdt={position_usdt:.2f}, position_size={position_size:.6f}"
        )
        
        return position_size
    
    def apply_fees(self, amount: float, is_entry: bool = True) -> float:
        """
        Apply trading fees to amount.
        
        Args:
            amount: Amount in USDT
            is_entry: True for entry, False for exit
        
        Returns:
            Amount after fees
        """
        fee = amount * self.trading_fee_pct
        return amount - fee
    
    def apply_slippage(self, price: float, side: str) -> float:
        """
        Apply slippage to price.
        
        Args:
            price: Original price
            side: 'buy' or 'sell'
        
        Returns:
            Price with slippage
        """
        if side.lower() == 'buy':
            # Buy: pay more (add slippage)
            return price * (1 + self.slippage_pct)
        else:
            # Sell: receive less (subtract slippage)
            return price * (1 - self.slippage_pct)
    
    def calculate_pnl(
        self,
        entry_price: float,
        exit_price: float,
        quantity: float,
        side: str
    ) -> Dict[str, float]:
        """
        Calculate P&L including fees and slippage.
        
        Args:
            entry_price: Entry price
            exit_price: Exit price
            quantity: Position quantity
            side: 'buy' or 'sell'
        
        Returns:
            Dictionary with 'pnl', 'pnl_pct', 'gross_pnl', 'fees'
        """
        # Apply slippage
        effective_entry = self.apply_slippage(entry_price, side)
        effective_exit = self.apply_slippage(exit_price, 'sell' if side == 'buy' else 'buy')
        
        # Calculate gross P&L
        if side.lower() == 'buy':
            gross_pnl = (effective_exit - effective_entry) * quantity
        else:
            gross_pnl = (effective_entry - effective_exit) * quantity
        
        # Apply fees
        entry_cost = effective_entry * quantity
        exit_cost = effective_exit * quantity
        
        entry_fee = entry_cost * self.trading_fee_pct
        exit_fee = exit_cost * self.trading_fee_pct
        
        total_fees = entry_fee + exit_fee
        net_pnl = gross_pnl - total_fees
        
        # Calculate percentage return
        cost_basis = entry_cost + entry_fee
        pnl_pct = safe_divide(net_pnl, cost_basis, 0.0)
        
        return {
            'pnl': net_pnl,
            'pnl_pct': pnl_pct,
            'gross_pnl': gross_pnl,
            'fees': total_fees
        }

