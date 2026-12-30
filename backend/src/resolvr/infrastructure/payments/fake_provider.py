"""An invented payment company. It keeps its own records and moves no real money."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.payment_provider import PaymentResult

_PAY_ONCE = text("""
    INSERT INTO fake_provider_payments (idempotency_key, amount_minor, currency)
    VALUES (:key, :amount_minor, :currency)
    ON CONFLICT (idempotency_key) DO NOTHING
""")

_FIND = text("""
    SELECT amount_minor, currency FROM fake_provider_payments WHERE idempotency_key = :key
""")


class FakePaymentProvider:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def send_refund(
        self, idempotency_key: str, amount_minor: int, currency: str
    ) -> PaymentResult:
        payment = {"key": idempotency_key, "amount_minor": amount_minor, "currency": currency}
        async with self._engine.begin() as connection:
            await connection.execute(_PAY_ONCE, payment)
            paid = (await connection.execute(_FIND, {"key": idempotency_key})).one()
        # Like real providers: a known key with another amount is an error, not a payment.
        is_same = (paid.amount_minor, paid.currency) == (amount_minor, currency)
        return PaymentResult.PAID if is_same else PaymentResult.REFUSED
