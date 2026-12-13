from app.prompts.invoice_prompt import (
    INVOICE_EXTRACTION_PROMPT_V1,
    INVOICE_EXTRACTION_PROMPT_V2
)

PROMPT_REGISTRY = {
    "v1": INVOICE_EXTRACTION_PROMPT_V1,
    "v2": INVOICE_EXTRACTION_PROMPT_V2
}

ACTIVE_PROMPT_VERSION = "v1"


def get_prompt(version: str | None = None):
    selected_version = version or ACTIVE_PROMPT_VERSION

    if selected_version not in PROMPT_REGISTRY:
        raise ValueError(
            f"Prompt version '{selected_version}' not found"
        )

    return PROMPT_REGISTRY[selected_version]


def get_active_prompt_version():
    return ACTIVE_PROMPT_VERSION