
from google.genai import types


# Tool 1: Vendor matching
vendor_tool = types.FunctionDeclaration(
    name="match_vendor",
    description=(
        "Match an extracted invoice vendor name "
        "against the registered vendor database."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "extracted_vendor_name": {
                "type": "string",
                "description": "Vendor name extracted from the invoice"
            }
        },
        "required": ["extracted_vendor_name"]
    }
)


# Tool 2: Currency conversion
currency_tool = types.FunctionDeclaration(
    name="convert_currency",
    description=(
        "Convert an invoice amount from one currency "
        "to another using an exchange rate supplied "
        "and verified by the application."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "amount": {
                "type": "number",
                "description": "Original invoice amount"
            },
            "source_currency": {
                "type": "string",
                "description": "Original currency code, such as USD"
            },
            "target_currency": {
                "type": "string",
                "description": "Target currency code, such as INR"
            }
        },
        "required": [
            "amount",
            "source_currency",
            "target_currency"
        ]
    }
)


# Register both tools with Gemini
invoice_tools = types.Tool(
    function_declarations=[
        vendor_tool,
        currency_tool
    ]
)
