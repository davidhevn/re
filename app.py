"""
Streamlit dashboard for Crypto Quant Trading Tool.
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.config import load_config, get_config_value
from src.db import Database

# Page config
st.set_page_config(
    page_title="Crypto Quant Trading Tool",
    page_icon="📈",
    layout="wide"
)

st.title("📈 Crypto Quant Trading Tool Dashboard")
st.markdown("**Research, Backtesting, and Paper Trading Dashboard**")

# Load config
try:
    config = load_config('config.yaml')
    db_path = get_config_value(config, 'data.db_path', 'data/market.sqlite')
    symbol = get_config_value(config, 'exchange.symbol', 'BTC/USDT')
    timeframe = get_config_value(config, 'exchange.timeframe', '5m')
except Exception as e:
    st.error(f"Error loading config: {e}")
    st.stop()

# Initialize database
try:
    db = Database(db_path=db_path)
except Exception as e:
    st.error(f"Error connecting to database: {e}")
    st.stop()

# Sidebar
st.sidebar.header("Settings")
trade_type_filter = st.sidebar.selectbox(
    "Trade Type",
    ["All", "Paper", "Backtest"],
    index=0
)

# Main content
col1, col2, col3 = st.columns(3)

# Current equity
equity_str = db.get_bot_state('equity')
if equity_str:
    current_equity = float(equity_str)
else:
    current_equity = get_config_value(config, 'bot.initial_equity', 10000.0)

col1.metric("Current Equity", f"{current_equity:.2f} USDT")

# Open position
open_position = None
trades_df = db.get_trades(trade_type='paper', limit=1)
if not trades_df.empty:
    latest_trade = trades_df.iloc[0]
    if pd.isna(latest_trade['exit_time']):
        open_position = latest_trade

if open_position is not None:
    col2.metric(
        "Open Position",
        f"{open_position['side'].upper()} {open_position['quantity']:.6f}",
        f"Entry: {open_position['entry_price']:.2f}"
    )
else:
    col2.metric("Open Position", "None")

# Recent trades count
recent_trades = db.get_trades(limit=10)
col3.metric("Recent Trades", len(recent_trades))

# Equity curve
st.header("Equity Curve")
equity_curve = db.get_equity_curve()

if not equity_curve.empty:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=equity_curve.index,
        y=equity_curve['equity'],
        mode='lines',
        name='Equity',
        line=dict(color='#1f77b4', width=2)
    ))
    fig.update_layout(
        title="Equity Over Time",
        xaxis_title="Time",
        yaxis_title="Equity (USDT)",
        hovermode='x unified',
        height=400
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No equity data available. Run the bot or backtest to generate equity curve.")

# Recent trades table
st.header("Recent Trades")

# Filter trades
if trade_type_filter == "All":
    display_trades = db.get_trades(limit=50)
elif trade_type_filter == "Paper":
    display_trades = db.get_trades(trade_type='paper', limit=50)
else:
    display_trades = db.get_trades(trade_type='backtest', limit=50)

if not display_trades.empty:
    # Format columns for display
    display_df = display_trades.copy()
    
    # Select relevant columns
    columns_to_show = [
        'entry_time', 'trade_type', 'side', 'entry_price', 'exit_price',
        'quantity', 'pnl', 'pnl_pct', 'reason'
    ]
    
    available_columns = [col for col in columns_to_show if col in display_df.columns]
    display_df = display_df[available_columns]
    
    # Format numeric columns
    if 'entry_price' in display_df.columns:
        display_df['entry_price'] = display_df['entry_price'].apply(lambda x: f"{x:.2f}" if pd.notna(x) else "N/A")
    if 'exit_price' in display_df.columns:
        display_df['exit_price'] = display_df['exit_price'].apply(lambda x: f"{x:.2f}" if pd.notna(x) else "N/A")
    if 'quantity' in display_df.columns:
        display_df['quantity'] = display_df['quantity'].apply(lambda x: f"{x:.6f}" if pd.notna(x) else "N/A")
    if 'pnl' in display_df.columns:
        display_df['pnl'] = display_df['pnl'].apply(lambda x: f"{x:.2f}" if pd.notna(x) else "N/A")
    if 'pnl_pct' in display_df.columns:
        display_df['pnl_pct'] = display_df['pnl_pct'].apply(lambda x: f"{x*100:.2f}%" if pd.notna(x) else "N/A")
    
    st.dataframe(display_df, use_container_width=True)
else:
    st.info("No trades found. Run the bot or backtest to generate trades.")

# Market data
st.header("Market Data")
latest_candles = db.get_candles(symbol=symbol, timeframe=timeframe, limit=100)

if not latest_candles.empty:
    st.subheader(f"{symbol} - {timeframe}")
    
    # Display latest price
    latest_price = latest_candles.iloc[-1]['close']
    st.metric("Latest Price", f"{latest_price:.2f} USDT")
    
    # Candlestick chart
    fig = go.Figure(data=[go.Candlestick(
        x=latest_candles.index,
        open=latest_candles['open'],
        high=latest_candles['high'],
        low=latest_candles['low'],
        close=latest_candles['close']
    )])
    fig.update_layout(
        title=f"{symbol} Candlestick Chart",
        xaxis_title="Time",
        yaxis_title="Price (USDT)",
        height=400
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No market data available. Run 'python main.py fetch-data' to fetch candles.")

# Footer
st.markdown("---")
st.markdown(
    """
    <div style='text-align: center; color: gray;'>
        Crypto Quant Trading Tool - MVP v1 | For Research and Paper Trading Only
    </div>
    """,
    unsafe_allow_html=True
)

