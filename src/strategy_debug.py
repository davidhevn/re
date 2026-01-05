"""
Debug utilities for strategy signal analysis.
"""
import pandas as pd
import numpy as np
from typing import Dict, Any


class StrategyDebugger:
    """Debug helper to analyze why signals don't trigger."""
    
    @staticmethod
    def analyze_entry_conditions(
        data: pd.DataFrame,
        ma_window: int,
        deviation_threshold: float,
        vol_window: int,
        volume_multiplier: float = 1.0
    ) -> Dict[str, Any]:
        """
        Analyze entry conditions across the dataset.
        
        Args:
            data: DataFrame with OHLCV data
            ma_window: Moving average window
            deviation_threshold: Deviation threshold
            vol_window: Volume MA window
            volume_multiplier: Volume multiplier
        
        Returns:
            Dictionary with debug statistics
        """
        df = data.copy()
        
        # Calculate indicators
        from src.indicators import calculate_ma, calculate_volume_ma, calculate_deviation
        
        df['ma'] = calculate_ma(df, ma_window)
        df['vol_ma'] = calculate_volume_ma(df, vol_window)
        df['deviation'] = df.apply(
            lambda row: calculate_deviation(row['close'], row['ma']) if pd.notna(row['ma']) else np.nan,
            axis=1
        )
        
        # Count rows
        total_rows = len(df)
        
        # Filter rows with valid indicators (after warm-up period)
        valid_start_idx = max(ma_window, vol_window)
        valid_df = df.iloc[valid_start_idx:].copy()
        valid_rows = len(valid_df)
        
        # Count NaN indicators
        nan_ma_count = valid_df['ma'].isna().sum()
        nan_vol_ma_count = valid_df['vol_ma'].isna().sum()
        
        # Evaluate conditions
        condition_A = valid_df['close'] < valid_df['ma']  # Price below MA
        condition_B = valid_df['deviation'] >= deviation_threshold  # Sufficient deviation
        condition_C = valid_df['volume'] >= valid_df['vol_ma'] * volume_multiplier  # Volume threshold
        
        A_count = condition_A.sum()
        B_count = condition_B.sum()
        C_count = condition_C.sum()
        
        # Combined condition
        all_conditions = condition_A & condition_B & condition_C
        signal_count = all_conditions.sum()
        
        # Calculate percentages
        A_pct = (A_count / valid_rows * 100) if valid_rows > 0 else 0.0
        B_pct = (B_count / valid_rows * 100) if valid_rows > 0 else 0.0
        C_pct = (C_count / valid_rows * 100) if valid_rows > 0 else 0.0
        signal_pct = (signal_count / valid_rows * 100) if valid_rows > 0 else 0.0
        
        return {
            'total_rows': total_rows,
            'valid_rows': valid_rows,
            'warmup_rows': valid_start_idx,
            'nan_ma_count': nan_ma_count,
            'nan_vol_ma_count': nan_vol_ma_count,
            'A_count': A_count,
            'B_count': B_count,
            'C_count': C_count,
            'signal_count': signal_count,
            'A_pct': A_pct,
            'B_pct': B_pct,
            'C_pct': C_pct,
            'signal_pct': signal_pct,
            'condition_A_name': 'close < ma',
            'condition_B_name': f'deviation >= {deviation_threshold}',
            'condition_C_name': f'volume >= vol_ma * {volume_multiplier}'
        }
    
    @staticmethod
    def print_debug_summary(stats: Dict[str, Any]):
        """Print formatted debug summary."""
        print("\n" + "=" * 60)
        print("STRATEGY DEBUG SUMMARY")
        print("=" * 60)
        print(f"Total rows: {stats['total_rows']}")
        print(f"Valid rows (after warm-up): {stats['valid_rows']}")
        print(f"Warm-up rows: {stats['warmup_rows']}")
        print(f"\nIndicator NaN counts:")
        print(f"  NaN MA: {stats['nan_ma_count']}")
        print(f"  NaN Vol MA: {stats['nan_vol_ma_count']}")
        print(f"\nEntry condition counts:")
        print(f"  A ({stats['condition_A_name']}): {stats['A_count']} ({stats['A_pct']:.1f}%)")
        print(f"  B ({stats['condition_B_name']}): {stats['B_count']} ({stats['B_pct']:.1f}%)")
        print(f"  C ({stats['condition_C_name']}): {stats['C_count']} ({stats['C_pct']:.1f}%)")
        print(f"\nCombined signal count: {stats['signal_count']} ({stats['signal_pct']:.1f}%)")
        print("=" * 60 + "\n")

