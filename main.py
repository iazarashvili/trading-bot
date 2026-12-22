import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd

from config import Config
from core.enums import Direction
from core.chart_writer import ChartWriter
from core.mt5_client import MT5Client
from core.telegram import TelegramNotifier
from core.timeframe_data import fetch_all_timeframes
from engine.forecast import ForecastManager
from engine.score import ScoreEngine
from engine.session import SessionDetector
from engine.target import TargetSelector
from indicators.displacement import Displacement
from indicators.ema_bias import EMABias
from indicators.fractals import WilliamsFractals
from indicators.fvg import FairValueGap
from indicators.liquidity import LiquidityLevels, LiquiditySweep
from indicators.premium_discount import PremiumDiscount
from indicators.structure import FractalBreak, MarketStructureShift
from reporting.monthly_stats import MonthlyStats

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("ICT-Bot")


def _atr_from_df(df: pd.DataFrame, length: int) -> float:
    if df.empty or len(df) < length + 2:
        return 0.0
    high = df["high"]
    low = df["low"]
    prev_close = df["close"].shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    atr_series = tr.rolling(window=length).mean()
    return float(atr_series.iloc[-1])


@dataclass
class SymbolState:
    symbol: str
    ema_bias: EMABias = None
    fractals: WilliamsFractals = None
    liquidity: LiquidityLevels = None
    sweep: LiquiditySweep = None
    fractal_break: FractalBreak = None
    mss: MarketStructureShift = None
    displacement: Displacement = None
    fvg: FairValueGap = None
    prem_disc: PremiumDiscount = None
    score_engine: ScoreEngine = None
    target_selector: TargetSelector = None
    forecast_mgr: ForecastManager = None
    stats: MonthlyStats = None


def _create_symbol_state(symbol: str, config: Config) -> SymbolState:
    return SymbolState(
        symbol=symbol,
        ema_bias=EMABias(config.ict),
        fractals=WilliamsFractals(),
        liquidity=LiquidityLevels(),
        sweep=LiquiditySweep(),
        fractal_break=FractalBreak(),
        mss=MarketStructureShift(config.ict),
        displacement=Displacement(config.ict, atr_length=config.risk.atr_length),
        fvg=FairValueGap(),
        prem_disc=PremiumDiscount(config.ict),
        score_engine=ScoreEngine(config.ict.min_score),
        target_selector=TargetSelector(),
        forecast_mgr=ForecastManager(config.risk),
        stats=MonthlyStats(),
    )


def _process_symbol(
    ss: SymbolState,
    client: MT5Client,
    session: SessionDetector,
    config: Config,
    utc_now: datetime,
    tg: TelegramNotifier = None,
    chart: ChartWriter = None,
):
    data = fetch_all_timeframes(client, ss.symbol)

    if data.h1.empty:
        return

    current_bar = data.h1.iloc[-1]
    current_close = float(current_bar["close"])
    current_high = float(current_bar["high"])
    current_low = float(current_bar["low"])
    prev_close = float(data.h1["close"].iloc[-2]) if len(data.h1) >= 2 else current_close

    ss.ema_bias.calculate(data)
    ss.fractals.calculate(data.h1)
    ss.liquidity.update_daily_weekly(data)
    ss.liquidity.update_session_levels(session, current_high, current_low)

    ss.sweep.calculate(
        ss.liquidity,
        ss.fractals.last_high, ss.fractals.last_low,
        current_low, current_high, current_close,
    )

    ss.fractal_break.calculate(
        current_close, prev_close,
        ss.fractals.last_high, ss.fractals.last_low,
    )

    ss.mss.calculate(data.m15)
    ss.displacement.calculate(data.m15)
    ss.fvg.calculate(data.m5)
    ss.prem_disc.calculate(data.h1)

    score = ss.score_engine.calculate(
        ss.ema_bias, ss.sweep, ss.mss, ss.displacement,
        ss.fvg, ss.prem_disc, ss.fractal_break,
    )

    ss.target_selector.calculate(
        ss.liquidity, ss.fractals.last_high, ss.fractals.last_low, current_close,
    )

    atr_value = _atr_from_df(data.h1, config.risk.atr_length)

    prev_active = ss.forecast_mgr.active
    closed = ss.forecast_mgr.try_close(session, ss.stats)
    if closed and prev_active:
        hit = prev_active.target_reached
        if hit and prev_active.stop_distance > 0:
            pnl = config.risk.risk_cash * abs(prev_active.target - prev_active.entry) / prev_active.stop_distance
        else:
            pnl = -config.risk.risk_cash
        if tg:
            tg.forecast_result(ss.symbol, hit, pnl)
        if chart and prev_active.order_ticket:
            result = "WIN" if hit else "LOSS"
            chart.close_trade(ss.symbol, prev_active.order_ticket, result, current_close)

    new_forecast = ss.forecast_mgr.try_create(
        session, score, ss.target_selector,
        current_close, atr_value,
        utc_now.year, utc_now.month,
    )

    if new_forecast is not None:
        direction = new_forecast.direction
        entry = new_forecast.entry

        if direction == Direction.BUY:
            sl = entry - new_forecast.stop_distance
            tp = new_forecast.target
        else:
            sl = entry + new_forecast.stop_distance
            tp = new_forecast.target

        if tg:
            tg.signal(
                ss.symbol, direction.name, new_forecast.score,
                entry, tp, sl, new_forecast.session_name,
            )

        if not client.has_open_position(ss.symbol):
            ticket = client.open_order(ss.symbol, direction, entry, sl, tp)
            if ticket is not None:
                new_forecast.order_ticket = ticket
                logger.info("[%s] MT5 order opened — ticket=%s", ss.symbol, ticket)
                if tg:
                    tg.order_opened(ss.symbol, direction.name, ticket, entry, sl, tp)
                if chart:
                    chart.add_trade(
                        ss.symbol, direction.name, entry, sl, tp,
                        ticket, new_forecast.score, new_forecast.session_name,
                    )

    ss.forecast_mgr.track_target(current_high, current_low)

    if ss.forecast_mgr.active and ss.forecast_mgr.active.target_reached:
        if ss.forecast_mgr.active.order_ticket is not None:
            ticket = ss.forecast_mgr.active.order_ticket
            closed_or_gone = client.close_position(ticket) or not client.has_open_position(ss.symbol)
            if closed_or_gone:
                if tg:
                    tg.order_closed(ss.symbol, ticket, "TARGET HIT")
                if chart:
                    chart.close_trade(ss.symbol, ticket, "TARGET HIT", ss.forecast_mgr.active.target)
                ss.forecast_mgr.active.order_ticket = None

    if session.new_session:
        logger.info(
            "[%s] Session: %s | HTF: %s | Bull=%d Bear=%d",
            ss.symbol,
            session.active_session_name(),
            "BULL" if ss.ema_bias.htf_bull else ("BEAR" if ss.ema_bias.htf_bear else "NEUTRAL"),
            score.bull_score, score.bear_score,
        )

    if chart:
        fc = ss.forecast_mgr.active
        chart.update(
            symbol=ss.symbol,
            htf_direction="BULL" if ss.ema_bias.htf_bull else ("BEAR" if ss.ema_bias.htf_bear else "NEUTRAL"),
            bull_score=score.bull_score,
            bear_score=score.bear_score,
            session_name=session.active_session_name(),
            forecast_direction=fc.direction.name if fc else "",
            forecast_entry=fc.entry if fc else 0.0,
            forecast_target=fc.target if fc else 0.0,
            forecast_sl=(fc.entry - fc.stop_distance if fc and fc.direction == Direction.BUY else fc.entry + fc.stop_distance) if fc else 0.0,
            forecast_score=fc.score if fc else 0,
            target_reached=fc.target_reached if fc else False,
            fractal_high=ss.fractals.last_high,
            fractal_low=ss.fractals.last_low,
            pdh=ss.liquidity.pdh,
            pdl=ss.liquidity.pdl,
            pwh=ss.liquidity.pwh,
            pwl=ss.liquidity.pwl,
        )


def run():
    config = Config()
    client = MT5Client(config)

    if not client.connect():
        logger.error("Cannot connect to MT5. Exiting.")
        return

    session = SessionDetector(config.sessions)
    tg = TelegramNotifier()
    chart = ChartWriter()

    symbol_states: list[SymbolState] = []
    for sym in config.trading.symbols:
        symbol_states.append(_create_symbol_state(sym, config))

    logger.info(
        "ICT Hybrid PRO v3 started — symbols=%s, risk=$%.0f, min_score=%d",
        ", ".join(config.trading.symbols),
        config.risk.risk_cash,
        config.ict.min_score,
    )

    try:
        while True:
            utc_now = datetime.now(timezone.utc)
            session.update(utc_now)

            if session.new_session:
                for ss in symbol_states:
                    ss.forecast_mgr.reset_session()

            for ss in symbol_states:
                _process_symbol(ss, client, session, config, utc_now, tg, chart)

            time.sleep(config.trading.loop_interval_seconds)

    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        for ss in symbol_states:
            logger.info("=== %s ===", ss.symbol)
            ss.stats.print_summary()
        client.shutdown()


if __name__ == "__main__":
    run()
