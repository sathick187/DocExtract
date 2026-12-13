# DocExtract

DocExtract is a FastAPI service for extracting structured invoice and receipt data from uploaded PDF and image files. It sends document content to Google Gemini, validates the returned data against a Pydantic schema, can retry extraction with a fallback model, and attempts a limited repair when validation finds errors. The response can also include a best-effort vendor match and optional currency conversion.

> **Current startup caveats:** The checked-in `app/main.py` imports `app.models.document.Document`, but there is no `app/models/` module in the current project tree. This prevents the application from starting until that import is removed or the missing module is supplied. In addition, `app/api/document.py` imports `sse_starlette`, but `sse-starlette` is not listed in `requirement.txt`; install and declare that dependency to use the API. These are existing code/dependency gaps, not setup steps that the commands below resolve.

## Contents

- [Features](#features)
- [Architecture and request flow](#architecture-and-request-flow)
- [Folder structure](#folder-structure)
- [Modules and imports](#modules-and-imports)
- [Requirements and configuration](#requirements-and-configuration)
- [Run locally](#run-locally)
- [HTTP API](#http-api)
- [Extraction behavior and limitations](#extraction-behavior-and-limitations)
- [Database and stored files](#database-and-stored-files)
- [Tests](#tests)

## Features

- Upload PDF, JPEG, or PNG documents (maximum 10 MB per upload).
- Extract invoice/receipt fields and line items using Gemini's structured JSON output.
- Use a primary model, optionally escalate to a configured fallback model, and attempt up to two validation repairs.
- Validate non-negative totals and check that subtotal plus tax agrees with total within 0.02.
- Match vendor names against a small in-code demonstration registry.
- Convert currency when the caller provides an exchange rate to the processing function.
- Return extraction results as a regular HTTP response or as server-sent events (SSE).

## Architecture and request flow

```text
HTTP client
    |
    v
FastAPI app (app/main.py)
    |
    v
Document endpoints (app/api/document.py)
    |-- POST /documents/upload: validate MIME type/size, save under uploads/
    |-- POST /documents/extract/{document_id}: process synchronously
    `-- GET  /documents/extract/{document_id}/stream: process in a worker thread,
                                                       stream status/result events
    |
    v
Extraction service (app/services/extraction_service.py)
    |-- PDF text extraction (PyMuPDF) or image input (Pillow/Gemini)
    |-- Gemini extraction using the active prompt and Invoice schema
    |-- validation -> optional fallback-model extraction -> repair attempts
    |-- vendor matching and optional currency conversion
    `-- JSON-compatible result
```

### Typical extraction sequence

1. The client uploads a PDF, JPEG, or PNG to `POST /documents/upload`.
2. The API checks the declared MIME type, rejects empty files and files over 10 MB, assigns a UUID, and writes the file to `uploads/`.
3. The client sends that `document_id` to either the regular or streaming extraction endpoint.
4. The extraction service reads PDF text with PyMuPDF, or passes an image to Gemini. A PDF with no extractable text is rejected; OCR is not implemented.
5. Gemini returns structured data validated as an `Invoice` Pydantic model.
6. The service validates invoice values. If the primary result requires escalation, it retries extraction with the fallback model; it can then make up to two repair attempts.
7. The service checks the vendor against its in-memory registry and conditionally converts the total.
8. The API returns the result. The streaming route sends `status`, `completed`, or `failed` SSE events.

## Folder structure

```text
DocExtract/
├── app/
│   ├── main.py                    # FastAPI app creation and router registration
│   ├── ai/
│   │   ├── gemini_client.py       # Gemini client; extraction and repair functions
│   │   └── function_declarations.py # Gemini function-calling tool declarations
│   ├── api/
│   │   └── document.py            # Upload, extraction, and SSE endpoints
│   ├── core/
│   │   ├── config.py              # Environment-backed application settings
│   │   └── database.py            # Synchronous SQLite engine/session setup
│   ├── prompts/
│   │   ├── invoice_prompt.py      # In-code extraction prompt versions v1 and v2
│   │   ├── prompt_registry.py     # Selects active in-code extraction prompt
│   │   ├── registry.py            # Separate filesystem prompt lookup helper
│   │   └── repair_prompt.py       # Invoice repair instructions
│   ├── schemas/
│   │   ├── invoice.py             # Invoice/receipt response schema
│   │   └── line_item.py           # Line-item schema
│   ├── services/
│   │   ├── extraction_service.py  # Orchestrates extraction and post-processing
│   │   ├── image_processor.py     # Image-to-RGB resize helper
│   │   ├── model_router.py        # Decides whether extraction should escalate
│   │   └── pdf_processor.py       # Extracts text from PDF pages
│   ├── tools/
│   │   ├── currency_tool.py       # Validates inputs and computes conversion
│   │   └── vendor_tool.py         # Fuzzy matching against the demo vendor list
│   └── validators/
│       └── invoice_validator.py   # Invoice amount and total consistency checks
├── uploads/                       # Uploaded documents; created by the API if absent
├── .env                           # Local secrets/settings; do not commit
├── .gitignore
├── requirement.txt                # Python dependencies (singular filename)
└── README.md
```

`__pycache__/`, `.pyc`, and local database files may also appear when the application runs; they are generated artifacts and are excluded by `.gitignore`.

## Modules and imports

| Module/file | Main imports | Why they are used / what the module does |
|---|---|---|
| `app/main.py` | `FastAPI`; app settings; document router; SQLAlchemy `Base` and `engine`; `Document` | Creates the FastAPI application, registers the document router, and calls `Base.metadata.create_all`. The `Document` import currently points to a file that is absent from the project tree and is not otherwise used in this module. |
| `app/api/document.py` | FastAPI routing/upload/error types; `Path`, `uuid`, `asyncio`, `json`; `EventSourceResponse`; `process_invoice` | Defines upload, extraction, and SSE endpoints; stores uploads and translates processing errors into HTTP or SSE responses. `sse-starlette` supplies the SSE response class. |
| `app/core/config.py` | `pydantic-settings` | Loads settings, including the required `GOOGLE_API_KEY`, from environment variables and `.env`; supplies model names and app defaults. |
| `app/core/database.py` | SQLAlchemy `create_engine`, `declarative_base`, `sessionmaker` | Creates a synchronous SQLite engine, ORM base, session factory, and `get_db` dependency. The current document endpoints do not use this database dependency. |
| `app/ai/gemini_client.py` | Google GenAI SDK; Pillow; `time`; app settings, prompts, schemas, tool declarations and tool functions | Creates the Gemini client, requests schema-constrained extraction/repair, handles image input, retries certain Gemini server errors during PDF repair, and implements a separate Gemini function-calling flow. |
| `app/ai/function_declarations.py` | `google.genai.types` | Declares the `match_vendor` and `convert_currency` functions in the format Gemini's function-calling API expects. |
| `app/services/extraction_service.py` | `os`; Gemini extraction/repair functions; settings; PDF processor; model router; validator; vendor and currency tools | Coordinates the active extraction pipeline and builds the final result object. |
| `app/services/pdf_processor.py` | `fitz` (PyMuPDF) | Opens a PDF and returns text and page metadata for each page. It does not OCR scanned pages. |
| `app/services/image_processor.py` | Pillow `Image` | Converts an image to RGB and thumbnails it to fit within 2000 by 2000 pixels. This helper is not called by the current extraction service. |
| `app/services/model_router.py` | `Invoice` schema | Requests fallback-model escalation when validation fails or important vendor/total fields are missing. |
| `app/schemas/invoice.py` | Pydantic; `date`, `Literal`; `LineItem` | Defines the supported invoice/receipt fields, date and status types, and line-item collection. |
| `app/schemas/line_item.py` | Pydantic `BaseModel` and `Field` | Defines description, quantity, unit price, and amount for each line item. |
| `app/validators/invoice_validator.py` | `Invoice` schema | Checks for negative subtotal/tax/total and subtotal-plus-tax mismatch. |
| `app/tools/vendor_tool.py` | Python `difflib.SequenceMatcher` | Compares extracted vendor names with a hard-coded demonstration list and reports a match at similarity 0.85 or higher. |
| `app/tools/currency_tool.py` | No external imports | Checks amount/exchange-rate inputs and calculates a rounded converted amount using the supplied rate. |
| `app/prompts/invoice_prompt.py` | No external imports | Stores extraction prompt text versions `v1` and `v2`. |
| `app/prompts/prompt_registry.py` | Prompts from `invoice_prompt.py` | Selects the active prompt version; `v1` is currently active. |
| `app/prompts/repair_prompt.py` | No external imports | Stores instructions for correcting extracted data using the source document. |
| `app/prompts/registry.py` | `pathlib.Path` | Provides an alternate filesystem-based prompt lookup. The current Gemini extraction flow uses `prompt_registry.py` instead. |

### Dependency reference

| Package | Use in this project |
|---|---|
| `fastapi` | API application, routing, file uploads, and HTTP errors. |
| `uvicorn[standard]` | ASGI server used to run FastAPI. |
| `google-genai` | Gemini model requests and structured extraction. |
| `pydantic>=2` | Invoice/line-item schemas and JSON validation. |
| `pydantic-settings` | Settings loaded from environment and `.env`. |
| `python-dotenv` | Listed as a dependency for `.env` support; settings are accessed through Pydantic Settings. |
| `python-multipart` | Multipart form upload parsing for FastAPI `UploadFile`. |
| `pymupdf` | PDF text extraction (`import fitz`). |
| `pillow` | Opening and preprocessing image files. |
| `sqlalchemy` | SQLite engine, declarative base, and session factory. |
| `aiosqlite` | Listed, but the current database engine is synchronous and does not use it. |
| `pytest` | Test runner dependency; no test files are present in the current project tree. |
| `httpx` | HTTP client dependency, commonly used by FastAPI tests; no current source module imports it. |
| `pandas` | Listed, but not imported by the current application source. |
| `sse-starlette` | Required by the current SSE endpoint import, but missing from `requirement.txt`; add it to the dependency file before relying on the streaming endpoint. |

## Requirements and configuration

- Python 3.10 or newer (the source uses modern union type syntax such as `str | None`).
- A Google Gemini API key with access to the configured model names.
- Dependencies from `requirement.txt`.

Create a `.env` file in the project root (next to `requirement.txt`) with:

```dotenv
GOOGLE_API_KEY=your_google_genai_api_key
APP_NAME=DocExtract
DEBUG=true
PRIMARY_MODEL=gemini-2.5-flash
FALLBACK_MODEL=gemini-2.5-pro
DATABASE_URL=sqlite:///./docextract.db
```

`GOOGLE_API_KEY` has no default and is required when the settings module loads. Do not commit `.env` or paste a real API key into source code. The current `database.py` hard-codes `sqlite:///./docextract.db`; as a result, changing `DATABASE_URL` in `.env` does not currently change the engine URL.

## Run locally

Run commands from the `DocExtract` project root (the directory containing `requirement.txt`):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirement.txt
python -m pip install sse-starlette
uvicorn app.main:app --reload
```

The `sse-starlette` install line is a workaround for the undeclared import; it should also be added to `requirement.txt` for a reproducible installation. The app will still fail to start until the missing `app.models.document` import in `app/main.py` is resolved. Once startup succeeds, the interactive API documentation is at `http://127.0.0.1:8000/docs`, and the root health route is `http://127.0.0.1:8000/`.

## HTTP API

| Method | Path | Purpose | Important behavior |
|---|---|---|---|
| `GET` | `/` | Basic health response. | Returns `{"message": "DocExtract is running"}`. |
| `POST` | `/documents/upload` | Upload a document. | Multipart field name is `file`; accepted content types are PDF, JPEG, and PNG; maximum size is 10 MB. Returns a UUID `document_id`. |
| `POST` | `/documents/extract/{document_id}` | Extract invoice data. | Processes the previously uploaded file synchronously and returns extraction data and metadata. |
| `GET` | `/documents/extract/{document_id}/stream` | Extract with SSE progress. | Emits `status` events for started/extracting and then `completed` or `failed`. Requires `sse-starlette`. |

Example upload using `curl`:

```bash
curl -X POST "http://127.0.0.1:8000/documents/upload" \
  -F "file=@invoice.pdf"
```

Use the returned ID for extraction:

```bash
curl -X POST "http://127.0.0.1:8000/documents/extract/REPLACE_WITH_DOCUMENT_ID"
```

## Extraction behavior and limitations

- The upload API accepts PDF, JPEG, and PNG content types. The processing service also recognizes `.webp` files internally, but the upload endpoint does not accept WebP.
- PDFs are processed by extracting embedded text. Scanned/image-only PDFs fail with a message that OCR support is needed; OCR is not currently implemented.
- `PRIMARY_MODEL` defaults to `gemini-2.5-flash`; `FALLBACK_MODEL` defaults to `gemini-2.5-pro`. The router requests escalation for validation errors, a missing vendor, or a missing total.
- The prompt registry currently selects `v1`. `v2` is present but is not active by default.
- Repair is attempted at most twice by the extraction service. PDF repair also retries Gemini server errors up to three times with increasing waits.
- Vendor matching is only against the sample in-memory registry (`DEMO - Sliced Invoices`, Amazon Web Services, and Microsoft Corporation); it is not backed by a database.
- Currency conversion requires an exchange rate. The current HTTP extraction routes call `process_invoice` without an exchange rate, so the API extraction result normally reports conversion as skipped. The processing function can be called with a rate by application code.
- The Gemini function-calling helper in `gemini_client.py` is separate from the current `process_invoice` route; the route does not invoke that tool-calling workflow.
- Uploads are stored with generated UUID filenames, not original filenames. There is no current endpoint for listing or deleting uploads.

## Database and stored files

The project creates a synchronous SQLite engine pointing to `./docextract.db` and defines a SQLAlchemy base/session helper. The current extraction endpoints do not read or write document records in that database. The application startup imports a `Document` model that is not present in the current tree, so database table creation cannot currently complete through the normal app startup.

Uploaded files are written to `uploads/` relative to the process working directory. The folder is created automatically if it does not exist. `.gitignore` excludes `uploads/`, `.env`, Python cache files, pytest cache, and `*.db`; treat uploaded documents and the API key as private data.

## Tests

`pytest` and `httpx` are listed in the dependency file, but no test files or test directory are present in the current project tree. After adding tests, run them from the project root with:

```powershell
python -m pytest
```
