
import os

from app.ai.gemini_client import (
    extract_invoice_with_gemini,
    extract_invoice_from_image,
    repair_invoice_with_gemini,
    repair_invoice_from_image
)

from app.core.config import settings
from app.services.pdf_processor import extract_pdf_pages
from app.services.model_router import should_escalate
from app.validators.invoice_validator import validate_invoice

from app.tools.vendor_tool import match_vendor
from app.tools.currency_tool import convert_currency


MAX_REPAIR_ATTEMPTS = 2


def process_invoice(
    file_path: str,
    target_currency: str = "INR",
    exchange_rate: float | None = None
):

    extension = os.path.splitext(file_path)[1].lower()

    # 1. Extract using the appropriate input type
    if extension == ".pdf":

        pages = extract_pdf_pages(file_path)

        pdf_text = "\n".join(
            page["text"] for page in pages
        )

        if not pdf_text.strip():
            raise ValueError(
                "PDF contains no readable text. OCR support is needed for scanned PDFs."
            )

        def extract_function(model):
            return extract_invoice_with_gemini(
                pdf_text,
                model_name=model
            )

    elif extension in [".jpg", ".jpeg", ".png", ".webp"]:

        def extract_function(model):
            return extract_invoice_from_image(
                file_path,
                model_name=model
            )

    else:
        raise ValueError(f"Unsupported file format: {extension}")

    # 2. Primary model extraction
    invoice, prompt_version = extract_function(
        settings.PRIMARY_MODEL
    )

    model_used = settings.PRIMARY_MODEL
    routing_reason = "Primary model selected"

    # 3. Validation
    errors = validate_invoice(invoice)

    # 4. Model escalation
    escalate, reason = should_escalate(invoice, errors)

    if escalate:
        print("MODEL ESCALATION:", reason)

        invoice, _ = extract_function(
            settings.FALLBACK_MODEL
        )

        model_used = settings.FALLBACK_MODEL
        routing_reason = reason

        errors = validate_invoice(invoice)

    # 5. Validation and repair
    repair_attempts = 0

    while errors and repair_attempts < MAX_REPAIR_ATTEMPTS:

        repair_attempts += 1

        print("VALIDATION ERRORS:", errors)
        print("REPAIR ATTEMPT:", repair_attempts)

        try:
            if extension == ".pdf":
                invoice = repair_invoice_with_gemini(
                    pdf_text,
                    invoice,
                    errors
                )
            else:
                invoice = repair_invoice_from_image(
                    file_path,
                    invoice,
                    errors
                )

            errors = validate_invoice(invoice)

        except Exception as e:
            print("REPAIR FAILED:", str(e))
            break

    # 6. Vendor matching
    vendor_result = match_vendor(invoice.vendor_name)

    # 7. Currency conversion
    currency_result = {
        "converted": False,
        "message": "Currency conversion skipped"
    }

    source_currency = invoice.currency

    if invoice.total is None:
        currency_result["message"] = (
            "Currency conversion skipped: invoice total is missing"
        )

    elif not source_currency:
        currency_result["message"] = (
            "Currency conversion skipped: source currency is missing"
        )

    elif (
        len(source_currency.strip()) != 3
        or not source_currency.strip().isalpha()
    ):
        currency_result["message"] = (
            "Currency conversion skipped: source currency must be a "
            "three-letter ISO currency code"
        )

    elif exchange_rate is None:
        currency_result["message"] = (
            "Currency conversion skipped: exchange rate was not provided"
        )

    else:
        conversion = convert_currency(
            amount=invoice.total,
            source_currency=source_currency,
            target_currency=target_currency,
            exchange_rate=exchange_rate
        )

        currency_result = {
            "converted": True,
            "message": "Currency converted successfully",
            "details": conversion
        }

    # 8. Final response
    return {
        "status": "success" if not errors else "validation_failed",
        "prompt_version": prompt_version,
        "model_used": model_used,
        "routing_reason": routing_reason,
        "repair_attempts": repair_attempts,
        "vendor_match": vendor_result,
        "currency_conversion": currency_result,
        "data": invoice.model_dump(mode="json"),
        "validation_errors": errors
    }
