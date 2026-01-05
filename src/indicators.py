"""
Technical indicators module.
"""
import pandas as pd
import numpy as np
from typing import Optional


def moving_average(series: pd.Series, window: int) -> pd.Series:
    """
    Calculate simple moving average.
    
    Args:
        series: Price series
        window: Window size
    
    Returns:
        Moving average series
    """
    return series.rolling(window=window).mean()


def calculate_ma(data: pd.DataFrame, window: int, column: str = 'close') -> pd.Series:
    """
    Calculate moving average for DataFrame column.
    
    Args:
        data: DataFrame with OHLCV data
        window: Window size
        column: Column name (default: 'close')
    
    Returns:
        Moving average series
    """
    return moving_average(data[column], window)


def calculate_volume_ma(data: pd.DataFrame, window: int) -> pd.Series:
    """
    Calculate volume moving average.
    
    Args:
        data: DataFrame with OHLCV data
        window: Window size
    
    Returns:
        Volume moving average series
    """
    return moving_average(data['volume'], window)


def calculate_deviation(price: float, ma: float) -> float:
    """
    Calculate percentage deviation from moving average.
    
    Args:
        price: Current price
        ma: Moving average value
    
    Returns:
        Deviation percentage (positive = above MA, negative = below MA)
    """
    if ma == 0:
        return 0.0
    return (ma - price) / ma


def calculate_rsi(series: pd.Series, window: int = 14) -> pd.Series:
    """
    Calculate Relative Strength Index (RSI).
    
    Args:
        series: Price series
        window: Window size (default: 14)
    
    Returns:
        RSI series (0-100)
    """
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    
    return rsi


def calculate_atr(data: pd.DataFrame, window: int = 14) -> pd.Series:
    """
    Calculate Average True Range (ATR).
    
    Args:
        data: DataFrame with OHLCV data
        window: Window size (default: 14)
    
    Returns:
        ATR series
    """
    high_low = data['high'] - data['low']
    high_close = np.abs(data['high'] - data['close'].shift())
    low_close = np.abs(data['low'] - data['close'].shift())
    
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = ranges.max(axis=1)
    
    atr = true_range.rolling(window=window).mean()
    
    return atr

