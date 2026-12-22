import pandas as pd

from config import SessionsConfig
from core.timeframe_data import TimeframeData
from engine.session import SessionDetector


class LiquidityLevels:

    def __init__(self):
        self.pdh: float | None = None
        self.pdl: float | None = None
        self.pwh: float | None = None
        self.pwl: float | None = None

        self.prev_asia_high: float | None = None
        self.prev_asia_low: float | None = None
        self.prev_london_high: float | None = None
        self.prev_london_low: float | None = None

        self._asia_high_running: float | None = None
        self._asia_low_running: float | None = None
        self._london_high_running: float | None = None
        self._london_low_running: float | None = None

    def update_daily_weekly(self, data: TimeframeData):
        if not data.d1.empty and len(data.d1) >= 2:
            self.pdh = float(data.d1["high"].iloc[-2])
            self.pdl = float(data.d1["low"].iloc[-2])

        if not data.w1.empty and len(data.w1) >= 2:
            self.pwh = float(data.w1["high"].iloc[-2])
            self.pwl = float(data.w1["low"].iloc[-2])

    def update_session_levels(
        self,
        session: SessionDetector,
        current_high: float,
        current_low: float,
    ):
        if session.asia_start_flag:
            self._asia_high_running = current_high
            self._asia_low_running = current_low
        elif session.asia_now:
            if self._asia_high_running is not None:
                self._asia_high_running = max(self._asia_high_running, current_high)
            else:
                self._asia_high_running = current_high
            if self._asia_low_running is not None:
                self._asia_low_running = min(self._asia_low_running, current_low)
            else:
                self._asia_low_running = current_low

        if not session.asia_now and session._prev_asia:
            self.prev_asia_high = self._asia_high_running
            self.prev_asia_low = self._asia_low_running

        if session.london_start_flag:
            self._london_high_running = current_high
            self._london_low_running = current_low
        elif session.london_now:
            if self._london_high_running is not None:
                self._london_high_running = max(self._london_high_running, current_high)
            else:
                self._london_high_running = current_high
            if self._london_low_running is not None:
                self._london_low_running = min(self._london_low_running, current_low)
            else:
                self._london_low_running = current_low

        if not session.london_now and session._prev_london:
            self.prev_london_high = self._london_high_running
            self.prev_london_low = self._london_low_running


class LiquiditySweep:

    def __init__(self):
        self.sweep_bull = False
        self.sweep_bear = False

    def calculate(
        self,
        levels: LiquidityLevels,
        fractal_high: float | None,
        fractal_low: float | None,
        low: float,
        high: float,
        close: float,
    ):
        self.sweep_bull = False
        self.sweep_bear = False

        low_levels = [
            levels.pdl, levels.pwl,
            levels.prev_asia_low, levels.prev_london_low,
            fractal_low,
        ]
        for lvl in low_levels:
            if lvl is not None and low < lvl and close > lvl:
                self.sweep_bull = True
                break

        high_levels = [
            levels.pdh, levels.pwh,
            levels.prev_asia_high, levels.prev_london_high,
            fractal_high,
        ]
        for lvl in high_levels:
            if lvl is not None and high > lvl and close < lvl:
                self.sweep_bear = True
                break
