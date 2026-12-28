"""Shop rules in one place. Each can be changed with an environment variable."""
import os
from decimal import Decimal

DELIVERY_FEE = Decimal(os.getenv("DELIVERY_FEE", "25"))
FREE_DELIVERY_OVER = Decimal(os.getenv("FREE_DELIVERY_OVER", "199"))
# An estimate shown to shoppers. QuickKart has no riders, so nothing measures it.
DELIVERY_MINUTES = int(os.getenv("DELIVERY_MINUTES", "20"))

PAYMENT_METHODS = {
    "cod": "Cash on delivery",
    "test_online": "Online payment (test mode)",
}


def delivery_fee(subtotal: Decimal) -> Decimal:
    if subtotal <= 0 or subtotal >= FREE_DELIVERY_OVER:
        return Decimal("0")
    return DELIVERY_FEE
