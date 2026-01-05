"""
Database operations module using SQLite.
"""
import sqlite3
import pandas as pd
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class Database:
    """SQLite database wrapper for market data and trading records."""
    
    def __init__(self, db_path: str = "data/market.sqlite"):
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_tables(self):
        """Initialize database tables."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Candles table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS candles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume REAL NOT NULL,
                UNIQUE(symbol, timeframe, timestamp)
            )
        """)
        
        # Create index for faster queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_candles_symbol_timeframe_timestamp 
            ON candles(symbol, timeframe, timestamp)
        """)
        
        # Trades table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                entry_price REAL NOT NULL,
                exit_price REAL,
                quantity REAL NOT NULL,
                entry_time INTEGER NOT NULL,
                exit_time INTEGER,
                pnl REAL,
                pnl_pct REAL,
                pnl_usdt REAL,
                reason TEXT,
                UNIQUE(id)
            )
        """)
        
        # Add pnl_usdt column if it doesn't exist (for existing databases)
        try:
            cursor.execute("ALTER TABLE trades ADD COLUMN pnl_usdt REAL")
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        # Equity table (for equity curve)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS equity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp INTEGER NOT NULL,
                equity REAL NOT NULL,
                UNIQUE(timestamp)
            )
        """)
        
        # Bot state table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bot_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        
        conn.commit()
        conn.close()
        logger.info(f"Database initialized: {self.db_path}")
    
    def insert_candles(self, candles: pd.DataFrame, symbol: str, timeframe: str):
        """
        Insert candles into database (skip duplicates).
        
        Args:
            candles: DataFrame with columns: timestamp, open, high, low, close, volume
            symbol: Trading symbol
            timeframe: Timeframe string
        """
        if candles.empty:
            return
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        inserted = 0
        skipped = 0
        
        for _, row in candles.iterrows():
            try:
                cursor.execute("""
                    INSERT INTO candles (symbol, timeframe, timestamp, open, high, low, close, volume)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    symbol,
                    timeframe,
                    int(row['timestamp']),
                    float(row['open']),
                    float(row['high']),
                    float(row['low']),
                    float(row['close']),
                    float(row['volume'])
                ))
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
        
        conn.commit()
        conn.close()
        
        if inserted > 0:
            logger.info(f"Inserted {inserted} candles, skipped {skipped} duplicates")
    
    def get_candles(
        self,
        symbol: str,
        timeframe: str,
        start_timestamp: Optional[int] = None,
        end_timestamp: Optional[int] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Get candles from database.
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe string
            start_timestamp: Start timestamp (ms)
            end_timestamp: End timestamp (ms)
            limit: Maximum number of candles
        
        Returns:
            DataFrame with candles
        """
        conn = self._get_connection()
        
        query = """
            SELECT timestamp, open, high, low, close, volume
            FROM candles
            WHERE symbol = ? AND timeframe = ?
        """
        params = [symbol, timeframe]
        
        if start_timestamp:
            query += " AND timestamp >= ?"
            params.append(start_timestamp)
        
        if end_timestamp:
            query += " AND timestamp <= ?"
            params.append(end_timestamp)
        
        query += " ORDER BY timestamp ASC"
        
        if limit:
            query += " LIMIT ?"
            params.append(limit)
        
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
        
        return df
    
    def get_latest_candle_timestamp(self, symbol: str, timeframe: str) -> Optional[int]:
        """
        Get latest candle timestamp for symbol/timeframe.
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe string
        
        Returns:
            Latest timestamp (ms) or None
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT MAX(timestamp) as max_ts
            FROM candles
            WHERE symbol = ? AND timeframe = ?
        """, (symbol, timeframe))
        
        result = cursor.fetchone()
        conn.close()
        
        if result and result['max_ts']:
            return result['max_ts']
        return None
    
    def insert_trade(self, trade: Dict[str, Any]):
        """
        Insert trade record.
        
        Args:
            trade: Trade dictionary with fields:
                trade_type: 'backtest' or 'paper'
                symbol, side, entry_price, quantity, entry_time
                exit_price, exit_time, pnl, pnl_pct, reason (optional)
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO trades (
                trade_type, symbol, side, entry_price, exit_price,
                quantity, entry_time, exit_time, pnl, pnl_pct, pnl_usdt, reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            trade.get('trade_type', 'paper'),
            trade['symbol'],
            trade['side'],
            trade['entry_price'],
            trade.get('exit_price'),
            trade['quantity'],
            trade['entry_time'],
            trade.get('exit_time'),
            trade.get('pnl'),
            trade.get('pnl_pct'),
            trade.get('pnl_usdt'),
            trade.get('reason')
        ))
        
        conn.commit()
        conn.close()
    
    def update_trade(self, trade_id: int, trade_updates: Dict[str, Any]):
        """
        Update trade record.
        
        Args:
            trade_id: Trade ID to update
            trade_updates: Dictionary with fields to update
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Build update query dynamically
        update_fields = []
        values = []
        
        allowed_fields = ['exit_price', 'exit_time', 'pnl', 'pnl_pct', 'pnl_usdt', 'reason']
        for field in allowed_fields:
            if field in trade_updates:
                update_fields.append(f"{field} = ?")
                values.append(trade_updates[field])
        
        if not update_fields:
            conn.close()
            return
        
        values.append(trade_id)
        
        query = f"UPDATE trades SET {', '.join(update_fields)} WHERE id = ?"
        cursor.execute(query, values)
        
        conn.commit()
        conn.close()
    
    def get_trades(
        self,
        trade_type: Optional[str] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Get trades from database.
        
        Args:
            trade_type: Filter by trade type ('backtest' or 'paper')
            limit: Maximum number of trades
        
        Returns:
            DataFrame with trades
        """
        conn = self._get_connection()
        
        query = "SELECT * FROM trades WHERE 1=1"
        params = []
        
        if trade_type:
            query += " AND trade_type = ?"
            params.append(trade_type)
        
        query += " ORDER BY entry_time DESC"
        
        if limit:
            query += " LIMIT ?"
            params.append(limit)
        
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        if not df.empty:
            df['entry_time'] = pd.to_datetime(df['entry_time'], unit='ms')
            if df['exit_time'].notna().any():
                df['exit_time'] = pd.to_datetime(df['exit_time'], unit='ms')
        
        return df
    
    def insert_equity(self, timestamp: int, equity: float):
        """
        Insert equity record.
        
        Args:
            timestamp: Timestamp (ms)
            equity: Equity value
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO equity (timestamp, equity)
            VALUES (?, ?)
        """, (timestamp, equity))
        
        conn.commit()
        conn.close()
    
    def get_equity_curve(self) -> pd.DataFrame:
        """
        Get equity curve from database.
        
        Returns:
            DataFrame with timestamp and equity columns
        """
        conn = self._get_connection()
        
        df = pd.read_sql_query("""
            SELECT timestamp, equity
            FROM equity
            ORDER BY timestamp ASC
        """, conn)
        
        conn.close()
        
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
        
        return df
    
    def get_bot_state(self, key: str) -> Optional[str]:
        """
        Get bot state value.
        
        Args:
            key: State key
        
        Returns:
            State value or None
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT value FROM bot_state WHERE key = ?", (key,))
        result = cursor.fetchone()
        conn.close()
        
        if result:
            return result['value']
        return None
    
    def set_bot_state(self, key: str, value: str):
        """
        Set bot state value.
        
        Args:
            key: State key
            value: State value
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO bot_state (key, value)
            VALUES (?, ?)
        """, (key, value))
        
        conn.commit()
        conn.close()

