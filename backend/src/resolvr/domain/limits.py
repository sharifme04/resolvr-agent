"""The limits of the plan's §5, in one place. Money is in poisha."""

from datetime import timedelta
from typing import Final

SANDBOX_TTL: Final = timedelta(hours=24)

AUTO_REFUND_MAX: Final = 200_000
AUTO_REFUND_30_DAY_MAX: Final = 500_000
AUTO_REFUND_PERIOD: Final = timedelta(days=30)
REFUND_WINDOW: Final = timedelta(days=7)
