"""
Mean Reversion Strategy implementation.
"""
import pandas as pd
import numpy as np
import logging
from typing import Optional, Dict, Any
from src.indicators import calculate_ma, calculate_volume_ma, calculate_deviation

logger = logging.getLogger(__name__)


class MeanReversionStrategy:
    """Mean Reversion trading strategy."""
    
    def __init__(
        self,
        ma_window: int = 20,
        deviation_threshold: float = 0.02,
        hold_bars: int = 10,
        sl_pct: float = 0.02,
        tp_pct: float = 0.03,
        vol_window: int = 10,
        volume_multiplier: float = 1.0
    ):
        """
        Initialize mean reversion strategy.
        
        Args:
            ma_window: Moving average window
            deviation_threshold: Minimum deviation from MA to enter (e.g., 0.02 = 2%)
            hold_bars: Maximum bars to hold position
            sl_pct: Stop loss percentage
            tp_pct: Take profit percentage
            vol_window: Volume moving average window
            volume_multiplier: Volume threshold multiplier (volume >= vol_ma * volume_multiplier)
        """
        self.ma_window = ma_window
        self.deviation_threshold = deviation_threshold
        self.hold_bars = hold_bars
        self.sl_pct = sl_pct
        self.tp_pct = tp_pct
        self.vol_window = vol_window
        self.volume_multiplier = volume_multiplier
    
    def calculate_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate technical indicators for strategy.
        
        Args:
            data: DataFrame with OHLCV data
        
        Returns:
            DataFrame with added indicator columns
        """
        df = data.copy()
        
        # Moving average
        df['ma'] = calculate_ma(df, self.ma_window)
        
        # Volume moving average
        df['vol_ma'] = calculate_volume_ma(df, self.vol_window)
        
        # Deviation from MA
        df['deviation'] = df.apply(
            lambda row: calculate_deviation(row['close'], row['ma']) if pd.notna(row['ma']) else 0.0,
            axis=1
        )
        
        return df
    
    def generate_signal(
        self,
        data: pd.DataFrame,
        current_index: int,
        position: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generate trading signal.
        
        Entry conditions:
            - close < MA (price below moving average)
            - deviation >= threshold (sufficient deviation)
            - volume > vol_MA (above average volume)
        
        Exit conditions:
            - Price reaches MA (mean reversion complete)
            - Timeout (hold_bars reached)
            - Stop loss hit
            - Take profit hit
        
        Args:
            data: DataFrame with OHLCV and indicators
            current_index: Current bar index
            position: Current open position (None if no position)
        
        Returns:
            Signal dictionary with 'action' ('buy', 'sell', 'hold') and other fields
        """
        if current_index < self.ma_window:
            return {'action': 'hold', 'reason': 'insufficient_data'}
        
        current_bar = data.iloc[current_index]
        
        # Check if we have valid indicators
        if pd.isna(current_bar['ma']) or pd.isna(current_bar['vol_ma']):
            return {'action': 'hold', 'reason': 'indicators_not_ready'}
        
        # Exit logic (if we have an open position)
        if position:
            entry_price = position['entry_price']
            entry_index = position['entry_index']
            bars_held = current_index - entry_index
            
            current_price = current_bar['close']
            ma_value = current_bar['ma']
            
            # Check stop loss
            if position['side'] == 'buy':
                sl_price = entry_price * (1 - self.sl_pct)
                if current_bar['low'] <= sl_price:
                    return {
                        'action': 'sell',
                        'reason': 'stop_loss',
                        'price': sl_price
                    }
                
                # Check take profit
                tp_price = entry_price * (1 + self.tp_pct)
                if current_bar['high'] >= tp_price:
                    return {
                        'action': 'sell',
                        'reason': 'take_profit',
                        'price': tp_price
                    }
                
                # Check timeout
                if bars_held >= self.hold_bars:
                    return {
                        'action': 'sell',
                        'reason': 'timeout',
                        'price': current_price
                    }
                
                # Check mean reversion (price reached MA)
                if current_bar['high'] >= ma_value:
                    return {
                        'action': 'sell',
                        'reason': 'mean_reversion',
                        'price': ma_value
                    }
            
            return {'action': 'hold', 'reason': 'position_open'}
        
        # Entry logic (no open position)
        close_price = current_bar['close']
        ma_value = current_bar['ma']
        deviation = current_bar['deviation']
        volume = current_bar['volume']
        vol_ma = current_bar['vol_ma']
        
        # Entry conditions with configurable volume threshold
        condition_A = close_price < ma_value  # Price below MA
        condition_B = deviation >= self.deviation_threshold  # Sufficient deviation
        condition_C = volume >= vol_ma * self.volume_multiplier  # Volume threshold (configurable)
        
        # Entry conditions
        if (condition_A and condition_B and condition_C):
            
            return {
                'action': 'buy',
                'reason': 'mean_reversion_entry',
                'price': close_price,
                'ma': ma_value,
                'deviation': deviation,
                'condition_A': condition_A,
                'condition_B': condition_B,
                'condition_C': condition_C
            }
        
        return {
            'action': 'hold',
            'reason': 'no_entry_signal',
            'condition_A': condition_A,
            'condition_B': condition_B,
            'condition_C': condition_C
        }

