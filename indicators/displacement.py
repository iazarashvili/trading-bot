import numpy as np
import pandas as pd

from config import ICTConfig


def _atr(df: pd.DataFrame, length: int) -> pd.Series:
    high = df["high"]
    low = df["low"]
    prev_close = df["close"].shift(1)

    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)

    return tr.rolling(window=length).mean()


class Displacement:

    def __init__(self, cfg: ICTConfig, atr_length: int = 14):
        self.atr_length = atr_length
        self.displacement_ratio = cfg.displacement_atr
        self.bull = False
        self.bear = False

    def calculate(self, df_m15: pd.DataFrame):
        self.bull = False
        self.bear = False

        if df_m15.empty or len(df_m15) < self.atr_length + 3:
            return

        opens = df_m15["open"].values
        closes = df_m15["close"].values

        atr_series = _atr(df_m15, self.atr_length)
        atr_prev = float(atr_series.iloc[-2])

        prev_open = opens[-2]
        prev_close = closes[-2]
        body = abs(prev_close - prev_open)

        if prev_close > prev_open and body >= atr_prev * self.displacement_ratio:
            self.bull = True

        if prev_close < prev_open and body >= atr_prev * self.displacement_ratio:
            self.bear = True
