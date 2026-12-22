import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class MonthRecord:
    month_key: int
    hits: int = 0
    count: int = 0
    profit: float = 0.0

    @property
    def accuracy(self) -> float:
        if self.count == 0:
            return 0.0
        return self.hits * 100.0 / self.count


class MonthlyStats:

    def __init__(self):
        self._months: dict[int, MonthRecord] = {}
        self.total_profit: float = 0.0

    def record(self, month_key: int, hit: bool, pnl: float):
        if month_key not in self._months:
            self._months[month_key] = MonthRecord(month_key=month_key)

        rec = self._months[month_key]
        rec.count += 1
        if hit:
            rec.hits += 1
        rec.profit += pnl

        self.total_profit += pnl

    def get_month(self, month_key: int) -> MonthRecord | None:
        return self._months.get(month_key)

    def get_recent(self, count: int = 6) -> list[MonthRecord]:
        sorted_keys = sorted(self._months.keys(), reverse=True)
        return [self._months[k] for k in sorted_keys[:count]]

    def print_summary(self):
        logger.info("=" * 50)
        logger.info("MONTHLY PERFORMANCE SUMMARY")
        logger.info("=" * 50)

        for rec in self.get_recent():
            year = rec.month_key // 100
            month = rec.month_key % 100
            logger.info(
                "%d/%02d — Trades: %d, Accuracy: %.1f%%, P/L: $%.2f",
                year, month, rec.count, rec.accuracy, rec.profit,
            )

        logger.info("-" * 50)
        logger.info("Total Simulated P/L: $%.2f", self.total_profit)
        logger.info("=" * 50)
