from indicators.liquidity import LiquidityLevels


class TargetSelector:

    def __init__(self):
        self.bullish_target: float | None = None
        self.bearish_target: float | None = None

    def calculate(
        self,
        levels: LiquidityLevels,
        fractal_high: float | None,
        fractal_low: float | None,
        close: float,
    ):
        self.bullish_target = None
        self.bearish_target = None

        bull_candidates = [
            levels.pdh, levels.pwh,
            levels.prev_asia_high, levels.prev_london_high,
            fractal_high,
        ]
        for lvl in bull_candidates:
            if lvl is not None and lvl > close:
                if self.bullish_target is None:
                    self.bullish_target = lvl
                else:
                    self.bullish_target = min(self.bullish_target, lvl)

        bear_candidates = [
            levels.pdl, levels.pwl,
            levels.prev_asia_low, levels.prev_london_low,
            fractal_low,
        ]
        for lvl in bear_candidates:
            if lvl is not None and lvl < close:
                if self.bearish_target is None:
                    self.bearish_target = lvl
                else:
                    self.bearish_target = max(self.bearish_target, lvl)
