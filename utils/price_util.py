from decimal import ROUND_HALF_UP, Decimal

DISCOUNT_TYPES = ("price", "percentage")
CENTS = Decimal("0.01")


def final_price(base, discount_type, discount_amount) -> Decimal:
    base = Decimal(base)
    if discount_type == "price" and discount_amount is not None:
        value = base - Decimal(discount_amount)
    elif discount_type == "percentage" and discount_amount is not None:
        value = base - base * Decimal(discount_amount) / Decimal(100)
    else:
        value = base
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)


def final_price_sql(base: str, product: str = "p") -> str:
    return (f"CAST(CASE {product}.discount_type "
            f"WHEN N'price' THEN {base} - {product}.discount_amount "
            f"WHEN N'percentage' THEN ROUND({base} - {base} * {product}.discount_amount / 100.0, 2) "
            f"ELSE {base} END AS DECIMAL(10,2))")


def check_discount(f, discount_type, discount_amount, lowest_price) -> None:
    if discount_type is None:
        if discount_amount is not None:
            f.fail("discount_type", "Pick price or percentage, or clear the amount.")
        return
    if discount_type not in DISCOUNT_TYPES:
        f.fail("discount_type", "Use price or percentage.")
        return
    if discount_amount is None or discount_amount <= 0:
        f.fail("discount_amount", "Enter an amount above 0.")
    elif discount_type == "percentage" and discount_amount >= 100:
        f.fail("discount_amount", "Use a percentage below 100.")
    elif discount_type == "price" and lowest_price is not None and discount_amount >= lowest_price:
        f.fail("discount_amount", "The discount must be lower than the price.")
