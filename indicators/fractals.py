import math
from dataclasses import dataclass

import pandas as pd


@dataclass
class FractalResult:
    last_high: float | None = None
    last_low: float | None = None
    last_high_bar: int | None = None
    last_low_bar: int | None = None
    new_high: bool = False
    new_low: bool = False


class WilliamsFractals:

    def __init__(self):
        self.last_high: float | None = None
        self.last_low: float | None = None
        self.last_high_bar: int | None = None
        self.last_low_bar: int | None = None
        self.new_high = False
        self.new_low = False

    def calculate(self, df: pd.DataFrame):
        self.new_high = False
        self.new_low = False

        if df.empty or len(df) < 5:
            return

        highs = df["high"].values
        lows = df["low"].values
        n = len(df)

        for i in range(2, n - 2):
            h = highs[i]
            if h > highs[i - 1] and h > highs[i - 2] and h > highs[i + 1] and h > highs[i + 2]:
                self.last_high = float(h)
                self.last_high_bar = i
                if i == n - 3:
                    self.new_high = True

            lo = lows[i]
            if lo < lows[i - 1] and lo < lows[i - 2] and lo < lows[i + 1] and lo < lows[i + 2]:
                self.last_low = float(lo)
                self.last_low_bar = i
                if i == n - 3:
                    self.new_low = True

    @property
    def result(self) -> FractalResult:
        return FractalResult(
            last_high=self.last_high,
            last_low=self.last_low,
            last_high_bar=self.last_high_bar,
            last_low_bar=self.last_low_bar,
            new_high=self.new_high,
            new_low=self.new_low,
        )
