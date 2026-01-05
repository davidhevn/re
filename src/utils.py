"""
Utility functions.
"""
from datetime import datetime
from typing import Optional, Union
import pandas as pd


def timestamp_to_datetime(timestamp: Union[int, float]) -> datetime:
    """
    Convert timestamp (ms) to datetime.
    
    Args:
        timestamp: Timestamp in milliseconds
    
    Returns:
        Datetime object
    """
    return datetime.fromtimestamp(timestamp / 1000.0)


def datetime_to_timestamp(dt: datetime) -> int:
    """
    Convert datetime to timestamp (ms).
    
    Args:
        dt: Datetime object
    
    Returns:
        Timestamp in milliseconds
    """
    return int(dt.timestamp() * 1000)


def parse_timeframe(timeframe: str) -> int:
    """
    Parse timeframe string to minutes.
    
    Args:
        timeframe: Timeframe string (e.g., "5m", "1h", "1d")
    
    Returns:
        Minutes per candle
    """
    timeframe_map = {
        '1m': 1,
        '5m': 5,
        '15m': 15,
        '30m': 30,
        '1h': 60,
        '4h': 240,
        '1d': 1440,
    }
    
    return timeframe_map.get(timeframe.lower(), 5)


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    Safe division with default value for zero denominator.
    
    Args:
        numerator: Numerator
        denominator: Denominator
        default: Default value if denominator is zero
    
    Returns:
        Division result or default
    """
    if denominator == 0:
        return default
    return numerator / denominator


def round_to_precision(value: float, precision: int = 8) -> float:
    """
    Round value to specified decimal precision.
    
    Args:
        value: Value to round
        precision: Number of decimal places
    
    Returns:
        Rounded value
    """
    return round(value, precision)


def calculate_simple_pnl(entry_price: float, exit_price: float) -> float:
    """
    Calculate simple PnL percentage: (exit_price - entry_price) / entry_price
    
    Args:
        entry_price: Entry price
        exit_price: Exit price
    
    Returns:
        PnL as percentage (e.g., 0.02 = 2% profit, -0.01 = 1% loss)
    """
    if entry_price == 0:
        return 0.0
    return (exit_price - entry_price) / entry_price

