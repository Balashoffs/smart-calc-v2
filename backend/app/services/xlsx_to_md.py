from pathlib import Path
from markitdown import MarkItDown


def run_markitdown(file_path: Path) -> str:
    """Convert xlsx file to Markdown using markitdown."""
    md = MarkItDown()
    result = md.convert(str(file_path))
    return result.text_content
