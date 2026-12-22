import logging
from dataclasses import dataclass

from config import RiskConfig
from core.enums import Direction, SessionCode
from engine.score import ScoreResult
from engine.session import SessionDetector
from engine.target import TargetSelector
from reporting.monthly_stats import MonthlyStats

logger = logging.getLogger(__name__)


@dataclass
class ActiveForecast:
    direction: Direction = Direction.NONE
    session_code: SessionCode = SessionCode.NONE
    session_name: str = ""
    entry: float = 0.0
    target: float = 0.0
    stop_distance: float = 0.0
    score: int = 0
    month_key: int = 0
    target_reached: bool = False
    order_ticket: int | None = None


class ForecastManager:

    def __init__(self, risk_cfg: RiskConfig):
        self.risk_cash = risk_cfg.risk_cash
        self.stop_atr_mult = risk_cfg.stop_atr

        self.active: ActiveForecast | None = None
        self.session_forecast_made = False
        self.total_forecasts = 0
        self.total_hits = 0
        self.total_misses = 0

    def reset_session(self):
        self.session_forecast_made = False

    @property
    def forecast_active(self) -> bool:
        return self.active is not None

    def try_create(
        self,
        session: SessionDetector,
        score: ScoreResult,
        targets: TargetSelector,
        close: float,
        atr_value: float,
        year: int,
        month: int,
    ) -> ActiveForecast | None:
        if not session.session_is_active:
            return None
        if self.session_forecast_made:
            return None
        if self.forecast_active:
            return None

        direction_bull = score.bull_signal
        direction_bear = score.bear_signal

        if direction_bull:
            selected_target = targets.bullish_target
        elif direction_bear:
            selected_target = targets.bearish_target
        else:
            return None

        if selected_target is None:
            return None
        if atr_value <= 0:
            return None

        self.active = ActiveForecast(
            direction=Direction.BUY if direction_bull else Direction.SELL,
            session_code=session.active_session_code(),
            session_name=session.active_session_name(),
            entry=close,
            target=selected_target,
            stop_distance=atr_value * self.stop_atr_mult,
            score=score.bull_score if direction_bull else score.bear_score,
            month_key=year * 100 + month,
        )

        self.session_forecast_made = True
        self.total_forecasts += 1

        logger.info(
            "FORECAST: %s %s | Score=%d/10 | Entry=%.5f | Target=%.5f",
            self.active.session_name,
            self.active.direction.name,
            self.active.score,
            self.active.entry,
            self.active.target,
        )

        return self.active

    def track_target(self, high: float, low: float):
        if self.active is None or self.active.target_reached:
            return

        if self.active.direction == Direction.BUY and high >= self.active.target:
            self.active.target_reached = True
            logger.info("TARGET HIT (BUY) — high=%.5f >= target=%.5f", high, self.active.target)

        if self.active.direction == Direction.SELL and low <= self.active.target:
            self.active.target_reached = True
            logger.info("TARGET HIT (SELL) — low=%.5f <= target=%.5f", low, self.active.target)

    def try_close(
        self,
        session: SessionDetector,
        stats: MonthlyStats,
    ) -> bool:
        if self.active is None:
            return False

        active_session_live = session.is_active_session_live(self.active.session_code)

        if active_session_live and not session.new_session:
            return False

        hit = self.active.target_reached

        if hit and self.active.stop_distance > 0:
            pnl = self.risk_cash * abs(self.active.target - self.active.entry) / self.active.stop_distance
        else:
            pnl = -self.risk_cash

        stats.record(self.active.month_key, hit, pnl)

        if hit:
            self.total_hits += 1
            logger.info("FORECAST CLOSED — HIT, P/L=$%.2f", pnl)
        else:
            self.total_misses += 1
            logger.info("FORECAST CLOSED — MISS, P/L=$%.2f", pnl)

        self.active = None
        return True

    @property
    def completed(self) -> int:
        return self.total_hits + self.total_misses

    @property
    def accuracy(self) -> float:
        if self.completed == 0:
            return 0.0
        return self.total_hits * 100.0 / self.completed
