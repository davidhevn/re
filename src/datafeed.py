"""
Data feed module with caching.
"""
import logging
from typing import Optional
import pandas as pd
from src.exchange import Exchange
from src.db import Database
from src.utils import parse_timeframe

logger = logging.getLogger(__name__)


class DataFeed:
    """Data feed with caching to avoid refetching existing candles."""
    
    def __init__(
        self,
        exchange: Exchange,
        db: Database,
        symbol: str,
        timeframe: str,
        cache_enabled: bool = True
    ):
        """
        Initialize data feed.
        
        Args:
            exchange: Exchange instance
            db: Database instance
            symbol: Trading symbol
            timeframe: Timeframe string
            cache_enabled: Enable caching (skip already-fetched candles)
        """
        self.exchange = exchange
        self.db = db
        self.symbol = symbol
        self.timeframe = timeframe
        self.cache_enabled = cache_enabled
    
    def fetch_and_store(
        self,
        limit: Optional[int] = None,
        since: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Fetch candles from exchange and store in database.
        
        Args:
            limit: Maximum number of candles to fetch
            since: Start timestamp (ms). If None and cache enabled, starts from latest stored candle
        
        Returns:
            DataFrame with fetched candles
        """
        # If cache enabled, start from latest stored candle
        if self.cache_enabled and since is None:
            latest_ts = self.db.get_latest_candle_timestamp(self.symbol, self.timeframe)
            if latest_ts:
                # Start from next candle after latest
                timeframe_minutes = parse_timeframe(self.timeframe)
                since = latest_ts + (timeframe_minutes * 60 * 1000)
                logger.info(f"Cache enabled: starting from {since} (after latest stored candle)")
        
        # Fetch from exchange
        candles = self.exchange.fetch_ohlcv(
            symbol=self.symbol,
            timeframe=self.timeframe,
            since=since,
            limit=limit
        )
        
        if candles.empty:
            logger.warning("No candles fetched from exchange")
            return candles
        
        # Store in database
        self.db.insert_candles(candles, self.symbol, self.timeframe)
        
        return candles
    
    def get_historical_data(
        self,
        start_timestamp: Optional[int] = None,
        end_timestamp: Optional[int] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Get historical candles from database.
        
        Args:
            start_timestamp: Start timestamp (ms)
            end_timestamp: End timestamp (ms)
            limit: Maximum number of candles
        
        Returns:
            DataFrame with historical candles
        """
        return self.db.get_candles(
            symbol=self.symbol,
            timeframe=self.timeframe,
            start_timestamp=start_timestamp,
            end_timestamp=end_timestamp,
            limit=limit
        )
    
    def get_latest_candle(self) -> Optional[pd.Series]:
        """
        Get latest candle from database.
        
        Returns:
            Latest candle as Series or None
        """
        candles = self.get_historical_data(limit=1)
        if not candles.empty:
            return candles.iloc[-1]
        return None

