from dataclasses import dataclass

from indicators.ema_bias import EMABias
from indicators.liquidity import LiquiditySweep
from indicators.structure import MarketStructureShift, FractalBreak
from indicators.displacement import Displacement
from indicators.fvg import FairValueGap
from indicators.premium_discount import PremiumDiscount


@dataclass
class ScoreResult:
    bull_score: int = 0
    bear_score: int = 0
    bull_signal: bool = False
    bear_signal: bool = False


class ScoreEngine:

    def __init__(self, min_score: int):
        self.min_score = min_score

    def calculate(
        self,
        ema_bias: EMABias,
        sweep: LiquiditySweep,
        mss: MarketStructureShift,
        displacement: Displacement,
        fvg: FairValueGap,
        premium_discount: PremiumDiscount,
        fractal_break: FractalBreak,
    ) -> ScoreResult:
        bull = (
            (2 if ema_bias.htf_bull else 0)
            + (2 if sweep.sweep_bull else 0)
            + (2 if mss.bull else 0)
            + (1 if displacement.bull else 0)
            + (1 if fvg.bull else 0)
            + (1 if premium_discount.discount_zone else 0)
            + (1 if fractal_break.bull else 0)
        )

        bear = (
            (2 if ema_bias.htf_bear else 0)
            + (2 if sweep.sweep_bear else 0)
            + (2 if mss.bear else 0)
            + (1 if displacement.bear else 0)
            + (1 if fvg.bear else 0)
            + (1 if premium_discount.premium_zone else 0)
            + (1 if fractal_break.bear else 0)
        )

        return ScoreResult(
            bull_score=bull,
            bear_score=bear,
            bull_signal=bull >= self.min_score and bull > bear,
            bear_signal=bear >= self.min_score and bear > bull,
        )
