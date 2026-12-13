from app.schemas.invoice import Invoice


def should_escalate(
    invoice: Invoice,
    validation_errors: list[str]
) -> tuple[bool, str]:

    # 1. Validation errors
    if validation_errors:
        return True, "Validation errors detected"

    # 2. Important field checks
    if not invoice.vendor_name:
        return True, "Vendor name is missing"

    if invoice.total is None:
        return True, "Invoice total is missing"

    # 3. Extraction quality is acceptable
    return False, "Primary extraction passed quality checks"