import numpy as np
import pandas as pd

from config import ICTConfig


class PremiumDiscount:

    def __init__(self, cfg: ICTConfig):
        self.range_length = cfg.range_length
        self.discount_zone = False
        self.premium_zone = False

    def calculate(self, df_h1: pd.DataFrame):
        self.discount_zone = False
        self.premium_zone = False

        if df_h1.empty or len(df_h1) < self.range_length + 2:
            return

        highs = df_h1["high"].values
        lows = df_h1["low"].values
        closes = df_h1["close"].values

        range_high = np.max(highs[-(self.range_length + 1):-1])
        range_low = np.min(lows[-(self.range_length + 1):-1])
        midpoint = (range_high + range_low) / 2.0

        prev_close = closes[-2]

        if prev_close < midpoint:
            self.discount_zone = True

        if prev_close > midpoint:
            self.premium_zone = True
