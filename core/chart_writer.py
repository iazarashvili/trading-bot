import json
import logging
import os
from collections import defaultdict
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

CHART_DATA_DIR = os.path.join(os.environ.get("APPDATA", ""), "MetaQuotes", "Terminal", "Common", "Files")
MAX_HISTORY = 10


class ChartWriter:

    def __init__(self):
        self._dir = CHART_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._history: dict[str, list[dict]] = defaultdict(list)

    def _file_path(self, symbol: str) -> str:
        return os.path.join(self._dir, f"ICT_{symbol}.json")

    def add_trade(
        self,
        symbol: str,
        direction: str,
        entry: float,
        sl: float,
        tp: float,
        ticket: int,
        score: int,
        session: str,
    ):
        record = {
            "time": datetime.now(timezone.utc).isoformat(),
            "direction": direction,
            "entry": entry,
            "sl": sl,
            "tp": tp,
            "ticket": ticket,
            "score": score,
            "session": session,
            "result": "OPEN",
            "close_price": 0.0,
        }
        self._history[symbol].append(record)
        if len(self._history[symbol]) > MAX_HISTORY:
            self._history[symbol] = self._history[symbol][-MAX_HISTORY:]

    def close_trade(self, symbol: str, ticket: int, result: str, close_price: float = 0.0):
        for rec in reversed(self._history[symbol]):
            if rec["ticket"] == ticket:
                rec["result"] = result
                rec["close_price"] = close_price
                break

    def update(
        self,
        symbol: str,
        htf_direction: str,
        bull_score: int,
        bear_score: int,
        session_name: str,
        forecast_direction: str,
        forecast_entry: float,
        forecast_target: float,
        forecast_sl: float,
        forecast_score: int,
        target_reached: bool,
        fractal_high: float | None,
        fractal_low: float | None,
        pdh: float | None,
        pdl: float | None,
        pwh: float | None,
        pwl: float | None,
    ):
        data = {
            "symbol": symbol,
            "time": datetime.now(timezone.utc).isoformat(),
            "htf_direction": htf_direction,
            "bull_score": bull_score,
            "bear_score": bear_score,
            "session": session_name,
            "forecast": {
                "active": forecast_direction != "",
                "direction": forecast_direction,
                "entry": forecast_entry,
                "target": forecast_target,
                "sl": forecast_sl,
                "score": forecast_score,
                "target_reached": target_reached,
            },
            "levels": {
                "fractal_high": fractal_high,
                "fractal_low": fractal_low,
                "pdh": pdh,
                "pdl": pdl,
                "pwh": pwh,
                "pwl": pwl,
            },
            "history": self._history.get(symbol, []),
        }

        try:
            with open(self._file_path(symbol), "w") as f:
                json.dump(data, f)
        except Exception as e:
            logger.warning("[%s] Chart write failed: %s", symbol, e)

    def clear(self, symbol: str):
        path = self._file_path(symbol)
        if os.path.exists(path):
            os.remove(path)
