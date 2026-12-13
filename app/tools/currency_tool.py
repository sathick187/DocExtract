def convert_currency(
    amount: float,
    source_currency: str,
    target_currency: str,
    exchange_rate: float
):
    if amount < 0:
        raise ValueError("Amount cannot be negative")

    if exchange_rate <= 0:
        raise ValueError("Exchange rate must be greater than zero")

    if not source_currency or not target_currency:
        raise ValueError("Currency codes are required")

    source_currency = source_currency.upper()
    target_currency = target_currency.upper()

    converted_amount = amount * exchange_rate

    return {
        "original_amount": amount,
        "source_currency": source_currency,
        "target_currency": target_currency,
        "exchange_rate": exchange_rate,
        "converted_amount": round(converted_amount, 2)
    }