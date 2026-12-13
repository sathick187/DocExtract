import fitz


def extract_pdf_pages(file_path: str):

    document = fitz.open(file_path)

    pages = []

    for page_number, page in enumerate(document):

        text = page.get_text()

        pages.append({
            "page_number": page_number + 1,
            "text": text,
            "has_text": bool(text.strip())
        })

    document.close()

    return pages