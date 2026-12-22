"""Riduzione giornaliera per la sola visualizzazione su periodi lunghi."""

from dataclasses import dataclass
from datetime import datetime, timedelta

DAY = 86400
LONG_VIEW = 60 * DAY


@dataclass(frozen=True)
class Day:
    at: int
    ordinal: int
    t_min: float
    t_max: float
    h_min: int
    h_max: int
    minutes: int


def reduce_day(rows, ordinal):
    if not rows:
        return None
    return Day(
        (rows[0][0] + rows[-1][0]) // 2,
        ordinal,
        min(r[3] for r in rows),
        max(r[4] for r in rows),
        min(r[5] for r in rows),
        max(r[6] for r in rows),
        len(rows),
    )


class DailyView:
    """Cache per giorno locale e catena. Si invalidano solo i giorni interessati."""

    def __init__(self):
        self.days = {}

    def invalidate(self, address, start, end):
        for key in list(self.days):
            periods, first, last = key
            if first <= end and last >= start and any(p.address == address for p in periods):
                del self.days[key]

    def series(self, periods, start, end, read):
        result = []
        midnight = datetime.fromtimestamp(start).replace(hour=0, minute=0, second=0, microsecond=0)
        while midnight.timestamp() <= end:
            tomorrow = midnight + timedelta(days=1)
            first, last = int(midnight.timestamp()), int(tomorrow.timestamp()) - 1
            lo, hi = max(first, start), min(last, end)
            key = (tuple(periods), first, last)
            if first == lo and last == hi and key in self.days:
                item = self.days[key]
            else:
                item = reduce_day(read(lo, hi), midnight.toordinal())
                if first == lo and last == hi:
                    self.days[key] = item
            if item is not None:
                result.append(item)
            midnight = tomorrow
        return result
