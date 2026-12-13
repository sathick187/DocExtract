from pathlib import Path

PROMPT_DIR = Path("app/prompts")

def get_prompt(
    document_type: str,
    version: str
):

    file_path = (
        PROMPT_DIR
        / document_type
        / f"{version}.txt"
    )

    if not file_path.exists():
        raise ValueError("Prompt version not found")

    return file_path.read_text(encoding="utf-8")