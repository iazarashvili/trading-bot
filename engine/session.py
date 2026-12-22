from datetime import datetime, time as dtime

from config import SessionsConfig
from core.enums import SessionCode


def _parse_time(t: str) -> dtime:
    parts = t.split(":")
    return dtime(int(parts[0]), int(parts[1]))


class SessionDetector:

    def __init__(self, cfg: SessionsConfig):
        self.asia_start = _parse_time(cfg.asia_start)
        self.asia_end = _parse_time(cfg.asia_end)
        self.london_start = _parse_time(cfg.london_start)
        self.london_end = _parse_time(cfg.london_end)
        self.ny_start = _parse_time(cfg.ny_start)
        self.ny_end = _parse_time(cfg.ny_end)

        self._prev_asia = False
        self._prev_london = False
        self._prev_ny = False

        self.asia_now = False
        self.london_now = False
        self.ny_now = False

        self.asia_start_flag = False
        self.london_start_flag = False
        self.ny_start_flag = False

        self.new_session = False
        self.current_session_code = SessionCode.NONE

    def _in_range(self, now: dtime, start: dtime, end: dtime) -> bool:
        if start <= end:
            return start <= now < end
        return now >= start or now < end

    def update(self, utc_now: datetime):
        t = utc_now.time()

        self._prev_asia = self.asia_now
        self._prev_london = self.london_now
        self._prev_ny = self.ny_now

        self.asia_now = self._in_range(t, self.asia_start, self.asia_end)
        self.london_now = self._in_range(t, self.london_start, self.london_end)
        self.ny_now = self._in_range(t, self.ny_start, self.ny_end)

        self.asia_start_flag = self.asia_now and not self._prev_asia
        self.london_start_flag = self.london_now and not self._prev_london
        self.ny_start_flag = self.ny_now and not self._prev_ny

        self.new_session = (
            self.asia_start_flag or self.london_start_flag or self.ny_start_flag
        )

        if self.asia_start_flag:
            self.current_session_code = SessionCode.ASIA
        elif self.london_start_flag:
            self.current_session_code = SessionCode.LONDON
        elif self.ny_start_flag:
            self.current_session_code = SessionCode.NEW_YORK
        else:
            self.current_session_code = SessionCode.NONE

    @property
    def session_is_active(self) -> bool:
        return self.asia_now or self.london_now or self.ny_now

    def active_session_code(self) -> SessionCode:
        if self.asia_now:
            return SessionCode.ASIA
        if self.london_now:
            return SessionCode.LONDON
        if self.ny_now:
            return SessionCode.NEW_YORK
        return SessionCode.NONE

    def active_session_name(self) -> str:
        code = self.active_session_code()
        return {
            SessionCode.ASIA: "ASIA",
            SessionCode.LONDON: "LONDON",
            SessionCode.NEW_YORK: "NEW YORK",
        }.get(code, "NONE")

    def is_active_session_live(self, code: SessionCode) -> bool:
        if code == SessionCode.ASIA:
            return self.asia_now
        if code == SessionCode.LONDON:
            return self.london_now
        if code == SessionCode.NEW_YORK:
            return self.ny_now
        return False
