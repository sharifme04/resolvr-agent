"""The limits of the plan's §5, in one place. Money is in poisha."""

from datetime import timedelta
from decimal import Decimal
from typing import Final

SANDBOX_TTL: Final = timedelta(hours=24)

AUTO_REFUND_MAX: Final = 200_000
AUTO_REFUND_30_DAY_MAX: Final = 500_000
AUTO_REFUND_PERIOD: Final = timedelta(days=30)
REFUND_WINDOW: Final = timedelta(days=7)

MESSAGE_MAX_CHARS: Final = 4_000
SANDBOX_MAX_MESSAGES: Final = 30

RUN_MAX_MODEL_CALLS: Final = 12
RUN_MAX_DISCARDED: Final = 1
RUN_MAX_TIME: Final = timedelta(seconds=120)
RUN_MAX_COST_USD: Final = Decimal("0.50")
