"""
Main CLI entrypoint for Crypto Quant Trading Tool.
"""
import click
import sys
from pathlib import Path
import pandas as pd
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.config import load_config, get_config_value
from src.logger import setup_logger
from src.exchange import Exchange
from src.db import Database
from src.datafeed import DataFeed
from src.strategy_meanrev import MeanReversionStrategy
from src.risk import RiskManager
from src.execution_paper import PaperExecution
from src.backtest import BacktestEngine
from src.utils import datetime_to_timestamp


@click.group()
@click.option('--config', default='config.yaml', help='Path to config file')
@click.pass_context
def cli(ctx, config):
    """Crypto Quant Trading Tool - Research, Backtesting, and Paper Trading"""
    ctx.ensure_object(dict)
    ctx.obj['config'] = load_config(config)
    ctx.obj['logger'] = setup_logger(
        level=get_config_value(ctx.obj['config'], 'logging.level', 'INFO'),
        console=get_config_value(ctx.obj['config'], 'logging.console', True),
        file=get_config_value(ctx.obj['config'], 'logging.file', True),
        file_path=get_config_value(ctx.obj['config'], 'logging.file_path', 'logs/bot.log')
    )


@cli.command()
@click.pass_context
def fetch_data(ctx):
    """Fetch OHLCV candles from exchange and store in database."""
    config = ctx.obj['config']
    logger = ctx.obj['logger']
    
    logger.info("Starting data fetch...")
    
    # Initialize components
    exchange_name = get_config_value(config, 'exchange.name', 'binance')
    market_type = get_config_value(config, 'exchange.market_type', 'spot')
    symbol = get_config_value(config, 'exchange.symbol', 'BTC/USDT')
    timeframe = get_config_value(config, 'exchange.timeframe', '5m')
    
    api_key = get_config_value(config, 'exchange.api_key')
    api_secret = get_config_value(config, 'exchange.api_secret')
    
    db_path = get_config_value(config, 'data.db_path', 'data/market.sqlite')
    cache_enabled = get_config_value(config, 'data.cache_enabled', True)
    fetch_limit = get_config_value(config, 'data.fetch_limit', 1000)
    
    exchange = Exchange(
        exchange_name=exchange_name,
        api_key=api_key,
        api_secret=api_secret,
        market_type=market_type
    )
    
    db = Database(db_path=db_path)
    datafeed = DataFeed(
        exchange=exchange,
        db=db,
        symbol=symbol,
        timeframe=timeframe,
        cache_enabled=cache_enabled
    )
    
    # Fetch data
    try:
        candles = datafeed.fetch_and_store(limit=fetch_limit)
        logger.info(f"Data fetch completed: {len(candles)} candles")
        
        if candles.empty:
            logger.warning("No new candles fetched (may already be up to date)")
        else:
            logger.info(f"Fetched candles from {candles.iloc[0]['timestamp']} to {candles.iloc[-1]['timestamp']}")
    
    except Exception as e:
        logger.error(f"Error fetching data: {e}", exc_info=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def backtest(ctx):
    """Run backtest on historical data."""
    config = ctx.obj['config']
    logger = ctx.obj['logger']
    
    logger.info("Starting backtest...")
    
    # Initialize components
    symbol = get_config_value(config, 'exchange.symbol', 'BTC/USDT')
    timeframe = get_config_value(config, 'exchange.timeframe', '5m')
    db_path = get_config_value(config, 'data.db_path', 'data/market.sqlite')
    initial_equity = get_config_value(config, 'backtest.initial_equity', 10000.0)
    
    # Strategy parameters
    ma_window = get_config_value(config, 'strategy.ma_window', 20)
    deviation_threshold = get_config_value(config, 'strategy.deviation_threshold', 0.005)
    hold_bars = get_config_value(config, 'strategy.hold_bars', 10)
    sl_pct = get_config_value(config, 'strategy.sl_pct', 0.02)
    tp_pct = get_config_value(config, 'strategy.tp_pct', 0.03)
    vol_window = get_config_value(config, 'strategy.vol_window', 10)
    volume_multiplier = get_config_value(config, 'strategy.volume_multiplier', 0.8)
    
    # Risk parameters
    risk_per_trade = get_config_value(config, 'risk.risk_per_trade', 0.02)
    trading_fee_pct = get_config_value(config, 'simulation.trading_fee_pct', 0.001)
    slippage_pct = get_config_value(config, 'simulation.slippage_pct', 0.0005)
    
    strategy = MeanReversionStrategy(
        ma_window=ma_window,
        deviation_threshold=deviation_threshold,
        hold_bars=hold_bars,
        sl_pct=sl_pct,
        tp_pct=tp_pct,
        vol_window=vol_window,
        volume_multiplier=volume_multiplier
    )
    
    risk_manager = RiskManager(
        risk_per_trade=risk_per_trade,
        trading_fee_pct=trading_fee_pct,
        slippage_pct=slippage_pct
    )
    
    db = Database(db_path=db_path)
    
    backtest_engine = BacktestEngine(
        strategy=strategy,
        risk_manager=risk_manager,
        db=db,
        symbol=symbol,
        timeframe=timeframe,
        initial_equity=initial_equity
    )
    
    # Run backtest
    try:
        results = backtest_engine.run()
        
        # Save results
        backtest_engine.save_results(results)
        
        # Print summary
        metrics = results['metrics']
        logger.info("=" * 60)
        logger.info("BACKTEST RESULTS")
        logger.info("=" * 60)
        logger.info(f"Total Trades: {metrics['total_trades']}")
        logger.info(f"Winning Trades: {metrics['winning_trades']}")
        logger.info(f"Losing Trades: {metrics['losing_trades']}")
        logger.info(f"Win Rate: {metrics['win_rate']*100:.2f}%")
        logger.info(f"Total Return: {metrics['total_return']:.2f} USDT ({metrics['total_return_pct']*100:.2f}%)")
        logger.info(f"Average Return: {metrics['avg_return']:.2f} USDT")
        logger.info(f"Max Drawdown: {metrics['max_drawdown']:.2f} USDT ({metrics['max_drawdown_pct']*100:.2f}%)")
        logger.info(f"Sharpe Ratio: {metrics['sharpe_ratio']:.2f}")
        logger.info(f"Initial Equity: {metrics['initial_equity']:.2f} USDT")
        logger.info(f"Final Equity: {metrics['final_equity']:.2f} USDT")
        logger.info("=" * 60)
    
    except Exception as e:
        logger.error(f"Error running backtest: {e}", exc_info=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def run_bot(ctx):
    """Run paper trading bot."""
    config = ctx.obj['config']
    logger = ctx.obj['logger']
    
    logger.info("Starting paper trading bot...")
    
    # Initialize components
    exchange_name = get_config_value(config, 'exchange.name', 'binance')
    market_type = get_config_value(config, 'exchange.market_type', 'spot')
    symbol = get_config_value(config, 'exchange.symbol', 'BTC/USDT')
    timeframe = get_config_value(config, 'exchange.timeframe', '5m')
    
    api_key = get_config_value(config, 'exchange.api_key')
    api_secret = get_config_value(config, 'exchange.api_secret')
    
    db_path = get_config_value(config, 'data.db_path', 'data/market.sqlite')
    update_interval = get_config_value(config, 'bot.update_interval_seconds', 300)
    initial_equity = get_config_value(config, 'bot.initial_equity', 10000.0)
    
    # Strategy parameters
    ma_window = get_config_value(config, 'strategy.ma_window', 20)
    deviation_threshold = get_config_value(config, 'strategy.deviation_threshold', 0.005)
    hold_bars = get_config_value(config, 'strategy.hold_bars', 10)
    sl_pct = get_config_value(config, 'strategy.sl_pct', 0.02)
    tp_pct = get_config_value(config, 'strategy.tp_pct', 0.03)
    vol_window = get_config_value(config, 'strategy.vol_window', 10)
    volume_multiplier = get_config_value(config, 'strategy.volume_multiplier', 0.8)
    
    # Risk parameters
    risk_per_trade = get_config_value(config, 'risk.risk_per_trade', 0.02)
    trading_fee_pct = get_config_value(config, 'simulation.trading_fee_pct', 0.001)
    slippage_pct = get_config_value(config, 'simulation.slippage_pct', 0.0005)
    
    exchange = Exchange(
        exchange_name=exchange_name,
        api_key=api_key,
        api_secret=api_secret,
        market_type=market_type
    )
    
    db = Database(db_path=db_path)
    datafeed = DataFeed(
        exchange=exchange,
        db=db,
        symbol=symbol,
        timeframe=timeframe,
        cache_enabled=True
    )
    
    strategy = MeanReversionStrategy(
        ma_window=ma_window,
        deviation_threshold=deviation_threshold,
        hold_bars=hold_bars,
        sl_pct=sl_pct,
        tp_pct=tp_pct,
        vol_window=vol_window,
        volume_multiplier=volume_multiplier
    )
    
    risk_manager = RiskManager(
        risk_per_trade=risk_per_trade,
        trading_fee_pct=trading_fee_pct,
        slippage_pct=slippage_pct
    )
    
    execution = PaperExecution(
        db=db,
        risk_manager=risk_manager,
        symbol=symbol,
        initial_equity=initial_equity
    )
    
    logger.info(f"Bot initialized: {symbol} {timeframe}, update interval: {update_interval}s")
    logger.info("Press Ctrl+C to stop")
    
    import threading
    
    # Use Event for interruptible stop flag
    stop_event = threading.Event()
    
    try:
        while not stop_event.is_set():
            try:
                # Fetch latest data
                logger.info("Fetching latest candles...")
                candles = datafeed.fetch_and_store(limit=100)
                
                if stop_event.is_set():
                    break
                
                if candles.empty:
                    logger.warning("No new candles")
                    # Interruptible wait - returns True if stop_event was set
                    if stop_event.wait(timeout=update_interval):
                        break
                    continue
                
                # Get historical data for strategy
                historical_data = datafeed.get_historical_data(limit=500)
                
                if stop_event.is_set():
                    break
                
                if len(historical_data) < ma_window:
                    logger.warning(f"Insufficient data (need at least {ma_window} candles)")
                    # Interruptible wait
                    if stop_event.wait(timeout=update_interval):
                        break
                    continue
                
                # Calculate indicators
                historical_data = strategy.calculate_indicators(historical_data)
                
                if stop_event.is_set():
                    break
                
                # Get current position
                position = execution.get_open_position()
                
                # Generate signal
                current_index = len(historical_data) - 1
                signal = strategy.generate_signal(historical_data, current_index, position)
                
                if stop_event.is_set():
                    break
                
                current_bar = historical_data.iloc[-1]
                timestamp = int(current_bar.name.timestamp() * 1000)
                current_price = current_bar['close']
                
                logger.info(f"Current price: {current_price:.2f}, Signal: {signal['action']} ({signal.get('reason', 'N/A')})")
                
                # Execute trades
                if signal['action'] == 'buy' and position is None:
                    execution.execute_buy(
                        price=current_price,
                        timestamp=timestamp,
                        stop_loss_pct=sl_pct
                    )
                
                elif signal['action'] == 'sell' and position is not None:
                    execution.execute_sell(
                        price=signal.get('price', current_price),
                        timestamp=timestamp,
                        reason=signal.get('reason', 'unknown'),
                        position=position
                    )
                
                if stop_event.is_set():
                    break
                
                # Log current equity
                equity = execution.get_equity()
                logger.info(f"Current equity: {equity:.2f} USDT")
                
                # Wait for next update (interruptible)
                # stop_event.wait() returns True if event was set, False if timeout
                if stop_event.wait(timeout=update_interval):
                    break  # stop_event was set, exit immediately
            
            except (KeyboardInterrupt, SystemExit):
                # Re-raise to outer handler (don't catch here)
                raise
            except Exception as e:
                # Re-raise KeyboardInterrupt and SystemExit immediately
                if isinstance(e, (KeyboardInterrupt, SystemExit)):
                    raise
                # Handle other exceptions
                if stop_event.is_set():
                    break
                logger.error(f"Error in bot loop: {e}", exc_info=True)
                # Short wait on error, but still interruptible
                if stop_event.wait(timeout=min(update_interval, 10)):
                    break
    
    except (KeyboardInterrupt, SystemExit):
        # Handle Ctrl+C exactly once - set stop flag and log
        stop_event.set()
        logger.info("Stopping bot...")
    except Exception as e:
        # Re-raise KeyboardInterrupt and SystemExit
        if isinstance(e, (KeyboardInterrupt, SystemExit)):
            raise
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
    finally:
        # Clean exit - log once
        logger.info("Bot stopped.")


@cli.command()
@click.argument('csv_path', type=click.Path(exists=True))
@click.pass_context
def import_csv(ctx, csv_path):
    """Import candles from CSV file.
    
    CSV format: timestamp,open,high,low,close,volume
    Timestamp can be in milliseconds or datetime format.
    """
    config = ctx.obj['config']
    logger = ctx.obj['logger']
    
    logger.info(f"Importing CSV: {csv_path}")
    
    symbol = get_config_value(config, 'exchange.symbol', 'BTC/USDT')
    timeframe = get_config_value(config, 'exchange.timeframe', '5m')
    db_path = get_config_value(config, 'data.db_path', 'data/market.sqlite')
    
    try:
        # Read CSV
        df = pd.read_csv(csv_path)
        
        # Validate columns
        required_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        if not all(col in df.columns for col in required_cols):
            raise ValueError(f"CSV must contain columns: {required_cols}")
        
        # Convert timestamp if needed
        if df['timestamp'].dtype == 'object':
            # Try to parse as datetime
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df['timestamp'] = df['timestamp'].astype('int64') // 10**6  # Convert to ms
        else:
            # Assume already in milliseconds
            df['timestamp'] = df['timestamp'].astype('int64')
        
        # Sort by timestamp
        df = df.sort_values('timestamp')
        
        # Insert into database
        db = Database(db_path=db_path)
        db.insert_candles(df, symbol, timeframe)
        
        logger.info(f"Imported {len(df)} candles from CSV")
    
    except Exception as e:
        logger.error(f"Error importing CSV: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    cli()

