from dataclasses import dataclass, field

import MetaTrader5 as mt5
import pandas as pd

from core.mt5_client import MT5Client


TIMEFRAMES = {
    "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "H1": mt5.TIMEFRAME_H1,
    "H4": mt5.TIMEFRAME_H4,
    "D1": mt5.TIMEFRAME_D1,
    "W1": mt5.TIMEFRAME_W1,
}


@dataclass
class TimeframeData:
    m5: pd.DataFrame = field(default_factory=pd.DataFrame)
    m15: pd.DataFrame = field(default_factory=pd.DataFrame)
    h1: pd.DataFrame = field(default_factory=pd.DataFrame)
    h4: pd.DataFrame = field(default_factory=pd.DataFrame)
    d1: pd.DataFrame = field(default_factory=pd.DataFrame)
    w1: pd.DataFrame = field(default_factory=pd.DataFrame)


def fetch_all_timeframes(client: MT5Client, symbol: str, bar_count: int = 500) -> TimeframeData:
    return TimeframeData(
        m5=client.get_bars(symbol, mt5.TIMEFRAME_M5, bar_count),
        m15=client.get_bars(symbol, mt5.TIMEFRAME_M15, bar_count),
        h1=client.get_bars(symbol, mt5.TIMEFRAME_H1, bar_count),
        h4=client.get_bars(symbol, mt5.TIMEFRAME_H4, bar_count),
        d1=client.get_bars(symbol, mt5.TIMEFRAME_D1, bar_count),
        w1=client.get_bars(symbol, mt5.TIMEFRAME_W1, bar_count),
    )
