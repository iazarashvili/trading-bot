import numpy as np
import pandas as pd

from config import ICTConfig


class FractalBreak:

    def __init__(self):
        self.bull = False
        self.bear = False

    def calculate(
        self,
        close: float,
        prev_close: float,
        fractal_high: float | None,
        fractal_low: float | None,
    ):
        self.bull = False
        self.bear = False

        if fractal_high is not None:
            if close > fractal_high and prev_close <= fractal_high:
                self.bull = True

        if fractal_low is not None:
            if close < fractal_low and prev_close >= fractal_low:
                self.bear = True


class MarketStructureShift:

    def __init__(self, cfg: ICTConfig):
        self.length = cfg.structure_length
        self.bull = False
        self.bear = False

    def calculate(self, df_m15: pd.DataFrame):
        self.bull = False
        self.bear = False

        if df_m15.empty or len(df_m15) < self.length + 3:
            return

        highs = df_m15["high"].values
        lows = df_m15["low"].values
        closes = df_m15["close"].values

        prev_close = closes[-2]
        highest_before = np.max(highs[-(self.length + 2):-2])
        lowest_before = np.min(lows[-(self.length + 2):-2])

        if prev_close > highest_before:
            self.bull = True

        if prev_close < lowest_before:
            self.bear = True
