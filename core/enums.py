from enum import IntEnum


class Direction(IntEnum):
    NONE = 0
    BUY = 1
    SELL = -1


class SessionCode(IntEnum):
    NONE = 0
    ASIA = 1
    LONDON = 2
    NEW_YORK = 3
