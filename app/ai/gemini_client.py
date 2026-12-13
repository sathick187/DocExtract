from google import genai
from google.genai import types
from app.prompts.repair_prompt import REPAIR_PROMPT
from app.core.config import settings
from app.schemas.invoice import Invoice
from PIL import Image
from app.ai.function_declarations import invoice_tools
from app.tools.vendor_tool import match_vendor
from app.tools.currency_tool import convert_currency
from app.prompts.prompt_registry import (
    get_prompt,
    get_active_prompt_version
)
import time
from google.genai import errors
client = genai.Client(
    api_key=settings.GOOGLE_API_KEY
)




def run_invoice_function_calls(
    user_prompt: str,
    exchange_rate: float | None = None
):
    # 1. Prepare user request
    user_content = types.Content(
        role="user",
        parts=[
            types.Part.from_text(text=user_prompt)
        ]
    )

    # 2. Ask Gemini to select the required tools
    response = client.models.generate_content(
        model=settings.PRIMARY_MODEL,
        contents=[user_content],
        config=types.GenerateContentConfig(
            tools=[invoice_tools],
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode="AUTO"
                )
            )
        )
    )

    function_calls = response.function_calls

    # 3. Handle the case where Gemini doesn't request a tool
    if not function_calls:
        return {
            "status": "no_tool_called",
            "function_results": [],
            "gemini_response": response.text
        }

    function_results = []
    function_response_parts = []

    # 4. Execute every requested function
    for function_call in function_calls:

        arguments = dict(function_call.args)

        
        try:
            if function_call.name == "match_vendor":

                tool_result = match_vendor(**arguments)

            elif function_call.name == "convert_currency":

                if exchange_rate is None:
                    tool_result = {
                        "success": False,
                        "message": (
                            "Currency conversion skipped: "
                            "verified exchange rate was not provided."
                        )
                    }
                else:
                    conversion_result = convert_currency(
                        **arguments,
                        exchange_rate=exchange_rate
                    )

                    tool_result = {
                        "success": True,
                        "data": conversion_result
                    }

            else:
                raise ValueError(
                    f"Unknown function requested: {function_call.name}"
                )

        except (ValueError, TypeError) as error:
            tool_result = {
                "success": False,
                "error": str(error)
            }

        print("GEMINI REQUESTED:", function_call.name)
        print("FUNCTION ARGUMENTS:", arguments)
        print("PYTHON TOOL RESULT:", tool_result)

        function_results.append({
            "function_name": function_call.name,
            "arguments": arguments,
            "tool_result": tool_result
        })

        # 5. Prepare function response for Gemini
        function_response_parts.append(
            types.Part.from_function_response(
                name=function_call.name,
                response={
                    "result": tool_result
                }
            )
        )

    # 6. Send all tool results back to Gemini
    function_response_content = types.Content(
        role="user",
        parts=function_response_parts
    )

    # 7. Gemini generates final response
    final_response = client.models.generate_content(
        model=settings.PRIMARY_MODEL,
        contents=[
            user_content,
            response.candidates[0].content,
            function_response_content
        ],
        config=types.GenerateContentConfig(
            tools=[invoice_tools]
        )
    )

    
    # Determine the status of each executed tool
    failed_count = sum(
        1
        for item in function_results
        if (
            item["tool_result"].get("success") is False
            or "error" in item["tool_result"]
        )
    )

    total_tools = len(function_results)

    if failed_count == 0:
        overall_status = "success"

    elif failed_count == total_tools:
        overall_status = "failed"

    else:
        overall_status = "partial_success"

    return {
        "status": overall_status,
        "function_results": function_results,
        "gemini_response": final_response.text
    }


def repair_invoice_with_gemini(
    pdf_text: str,
    invoice: Invoice,
    validation_errors: list[str]
):
    repair_input = f"""
    {REPAIR_PROMPT}

    ORIGINAL DOCUMENT:
    {pdf_text}

    EXTRACTED INVOICE JSON:
    {invoice.model_dump_json()}

    VALIDATION ERRORS:
    {validation_errors}

    Correct the invoice using the original document.
    """

    max_retries = 3

    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model= settings.PRIMARY_MODEL,
                contents=repair_input,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=Invoice
                )
            )

            if not response.text:
                raise ValueError(
                    "Gemini returned an empty repair response"
                )

            return Invoice.model_validate_json(response.text)

        except errors.ServerError as error:
            if attempt == max_retries - 1:
                raise

            wait_time = 2 ** (attempt + 1)

            print(
                f"Gemini temporarily unavailable. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)
def extract_invoice_with_gemini(
    pdf_text: str,
    prompt_version: str | None = None,
    model_name: str | None = None
):
    selected_version = (
        prompt_version or get_active_prompt_version()
    )

    extraction_prompt = get_prompt(selected_version)

    prompt = f"""
    {extraction_prompt}

    INVOICE DOCUMENT CONTENT:

    {pdf_text}
    """

    response = client.models.generate_content(
         model=model_name or settings.PRIMARY_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Invoice
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response")

    invoice = Invoice.model_validate_json(response.text)

    return invoice, selected_version


def extract_invoice_from_image(
    file_path: str,
    prompt_version: str | None = None,
    model_name: str | None = None
):
    selected_version = prompt_version or get_active_prompt_version()
    extraction_prompt = get_prompt(selected_version)

    image = Image.open(file_path)

    response = client.models.generate_content(
        model=model_name or settings.PRIMARY_MODEL,
        contents=[
            extraction_prompt,
            image
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Invoice
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response")

    invoice = Invoice.model_validate_json(response.text)

    return invoice, selected_version

def repair_invoice_from_image(
    file_path: str,
    invoice: Invoice,
    validation_errors: list[str]
):
    image = Image.open(file_path)

    prompt = f"""
    {REPAIR_PROMPT}

    CURRENT EXTRACTED INVOICE:
    {invoice.model_dump_json()}

    VALIDATION ERRORS:
    {validation_errors}

    Correct the invoice using the supplied image as the source of truth.
    Return valid JSON matching the Invoice schema.
    """

    response = client.models.generate_content(
        model=settings.PRIMARY_MODEL,
        contents=[
            prompt,
            image
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Invoice
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty repair response")

    return Invoice.model_validate_json(response.text)