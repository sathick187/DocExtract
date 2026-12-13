
from difflib import SequenceMatcher


VENDOR_REGISTRY = [
    {
        "vendor_id": "VEN001",
        "vendor_name": "DEMO - Sliced Invoices",
        "tax_id": None
    },
    {
        "vendor_id": "VEN002",
        "vendor_name": "Amazon Web Services",
        "tax_id": None
    },
    {
        "vendor_id": "VEN003",
        "vendor_name": "Microsoft Corporation",
        "tax_id": None
    }
]


def match_vendor(extracted_vendor_name: str | None):

    if not extracted_vendor_name or not extracted_vendor_name.strip():
        return {
            "matched": False,
            "vendor": None,
            "similarity": 0,
            "message": "Vendor name is missing"
        }

    extracted_name = extracted_vendor_name.strip().lower()

    best_match = None
    highest_similarity = 0

    for vendor in VENDOR_REGISTRY:

        registered_name = vendor["vendor_name"].strip().lower()

        similarity = SequenceMatcher(
            None,
            extracted_name,
            registered_name
        ).ratio()

        if similarity > highest_similarity:
            highest_similarity = similarity
            best_match = vendor

    if highest_similarity >= 0.85:
        return {
            "matched": True,
            "vendor": best_match,
            "similarity": round(highest_similarity, 2),
            "message": "Vendor matched successfully"
        }

    return {
        "matched": False,
        "vendor": None,
        "similarity": round(highest_similarity, 2),
        "message": "No matching vendor found"
    }
