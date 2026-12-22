import pandas as pd

from config import ICTConfig
from core.timeframe_data import TimeframeData


def _ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def _bull_bias(df: pd.DataFrame, fast: int, slow: int) -> bool:
    if df.empty or len(df) < slow + 2:
        return False
    ema_fast = _ema(df["close"], fast)
    ema_slow = _ema(df["close"], slow)
    return float(ema_fast.iloc[-2]) > float(ema_slow.iloc[-2])


def _bear_bias(df: pd.DataFrame, fast: int, slow: int) -> bool:
    if df.empty or len(df) < slow + 2:
        return False
    ema_fast = _ema(df["close"], fast)
    ema_slow = _ema(df["close"], slow)
    return float(ema_fast.iloc[-2]) < float(ema_slow.iloc[-2])


class EMABias:

    def __init__(self, cfg: ICTConfig):
        self.fast = cfg.ema_fast
        self.slow = cfg.ema_slow

        self.d_bull = False
        self.h4_bull = False
        self.h1_bull = False

        self.d_bear = False
        self.h4_bear = False
        self.h1_bear = False

        self.bull_htf = 0
        self.bear_htf = 0

        self.htf_bull = False
        self.htf_bear = False

    def calculate(self, data: TimeframeData):
        self.d_bull = _bull_bias(data.d1, self.fast, self.slow)
        self.h4_bull = _bull_bias(data.h4, self.fast, self.slow)
        self.h1_bull = _bull_bias(data.h1, self.fast, self.slow)

        self.d_bear = _bear_bias(data.d1, self.fast, self.slow)
        self.h4_bear = _bear_bias(data.h4, self.fast, self.slow)
        self.h1_bear = _bear_bias(data.h1, self.fast, self.slow)

        self.bull_htf = (
            (1 if self.d_bull else 0)
            + (1 if self.h4_bull else 0)
            + (1 if self.h1_bull else 0)
        )
        self.bear_htf = (
            (1 if self.d_bear else 0)
            + (1 if self.h4_bear else 0)
            + (1 if self.h1_bear else 0)
        )

        self.htf_bull = self.bull_htf >= 2 and self.bull_htf > self.bear_htf
        self.htf_bear = self.bear_htf >= 2 and self.bear_htf > self.bull_htf
