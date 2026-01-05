"""
Exchange interface using ccxt.
"""

import ccxt
import time
import logging
from typing import Optional, Dict, Any
import pandas as pd

logger = logging.getLogger(__name__)


class Exchange:
    """Exchange wrapper using ccxt library."""

    def __init__(
        self,
        exchange_name: str = "binance",
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        market_type: str = "spot",
        timeout_ms: int = 10000,
    ):
        """
        Initialize exchange.

        Args:
            exchange_name: Exchange name (e.g., 'binance')
            api_key: API key (optional for public endpoints)
            api_secret: API secret (optional for public endpoints)
            market_type: Market type ('spot' or 'futures')
            timeout_ms: HTTP timeout in milliseconds
        """
        self.exchange_name = exchange_name
        self.market_type = market_type

        exchange_class = getattr(ccxt, exchange_name)

        exchange_params = {
            "enableRateLimit": True,
            "timeout": timeout_ms,  # API call timeout
            "options": {"defaultType": market_type},
        }

        if api_key and api_secret:
            exchange_params["apiKey"] = api_key
            exchange_params["secret"] = api_secret

        self.exchange = exchange_class(exchange_params)
        logger.info(f"Initialized {exchange_name} ({market_type})")

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "5m",
        since: Optional[int] = None,
        limit: Optional[int] = None,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ) -> pd.DataFrame:
        """
        Fetch OHLCV candles with retry.

        Args:
            symbol: Trading symbol (e.g., 'BTC/USDT')
            timeframe: Timeframe (e.g., '5m', '1h')
            since: Start timestamp (ms)
            limit: Maximum number of candles
            max_retries: Number of retries for network errors
            retry_delay: Base retry delay in seconds (increases with attempt)

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
        """
        for attempt in range(max_retries):
            try:
                ohlcv = self.exchange.fetch_ohlcv(
                    symbol=symbol,
                    timeframe=timeframe,
                    since=since,
                    limit=limit,
                )

                if not ohlcv:
                    logger.warning(f"No data returned for {symbol} {timeframe}")
                    return pd.DataFrame()

                df = pd.DataFrame(
                    ohlcv,
                    columns=["timestamp", "open", "high", "low", "close", "volume"],
                )

                logger.info(f"Fetched {len(df)} candles for {symbol} {timeframe}")
                return df

            except KeyboardInterrupt:
                # Stop immediately on Ctrl+C
                raise

            except ccxt.NetworkError as e:
                logger.warning(
                    f"Network error (attempt {attempt + 1}/{max_retries}): {e}"
                )
                if attempt < max_retries - 1:
                    delay = retry_delay * (attempt + 1)
                    # Ctrl+C can interrupt this sleep
                    time.sleep(delay)
                    continue
                raise

            except ccxt.ExchangeError as e:
                logger.error(f"Exchange error fetching OHLCV: {e}")
                raise

            except Exception as e:
                logger.error(f"Unexpected error fetching OHLCV: {e}")
                raise

        return pd.DataFrame()

    def get_ticker(self, symbol: str) -> Dict[str, Any]:
        """
        Get current ticker info.

        Args:
            symbol: Trading symbol

        Returns:
            Ticker dictionary (ccxt format), includes 'last'
        """
        try:
            return self.exchange.fetch_ticker(symbol)
        except KeyboardInterrupt:
            raise
        except Exception as e:
            logger.error(f"Error fetching ticker for {symbol}: {e}")
            raise

    def get_current_price(self, symbol: str) -> float:
        """
        Get current last price.

        Args:
            symbol: Trading symbol

        Returns:
            Current price (float)
        """
        ticker = self.get_ticker(symbol)
        return float(ticker["last"])
