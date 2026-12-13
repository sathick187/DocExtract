from app.schemas.invoice import Invoice


def validate_invoice(invoice: Invoice):

    errors = []

    if invoice.subtotal is not None and invoice.subtotal < 0:
        errors.append("Subtotal cannot be negative")

    if invoice.tax is not None and invoice.tax < 0:
        errors.append("Tax cannot be negative")

    if invoice.total is not None and invoice.total < 0:
        errors.append("Total cannot be negative")

    if (
        invoice.subtotal is not None
        and invoice.tax is not None
        and invoice.total is not None
    ):

        expected_total = invoice.subtotal + invoice.tax

        if abs(expected_total - invoice.total) > 0.02:
            errors.append("Invoice total mismatch")

    return errors