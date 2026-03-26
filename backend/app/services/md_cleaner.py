import re
from typing import Optional

UNITS = {
    "шт.", "шт", "м.", "м", "м²", "м³", "кг", "т",
    "упак.", "упак", "компл.", "компл", "л", "пм", "п.м.",
}
STAMP_KEYWORDS = {"объект", "шифр", "название чертежа", "стадия"}
SPEC_KEYWORDS = {"наименование", "ед", "кол", "количество"}


def _parse_md_tables(md: str) -> list[dict]:
    """Extract tables from MD text. Returns list of {heading, header, rows}."""
    tables = []
    current_heading = ""
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## ") or line.startswith("# "):
            current_heading = line.lstrip("#").strip()
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"\|\s*-+", lines[i + 1]):
            header_row = [c.strip() for c in line.strip("|").split("|")]
            j = i + 2
            data_rows = []
            while j < len(lines) and lines[j].startswith("|"):
                cells = [c.strip() for c in lines[j].strip("|").split("|")]
                data_rows.append(cells)
                j += 1
            tables.append({
                "heading": current_heading,
                "header": header_row,
                "rows": data_rows,
            })
            i = j
            continue
        i += 1
    return tables


def _is_stamp_table(table: dict) -> bool:
    header_text = " ".join(table["header"]).lower()
    return any(kw in header_text for kw in STAMP_KEYWORDS)


def _is_spec_table(table: dict) -> bool:
    header_text = " ".join(table["header"]).lower()
    if any(kw in header_text for kw in SPEC_KEYWORDS):
        return True
    for row in table["rows"]:
        if any(cell in UNITS for cell in row):
            return True
    # Also check header row itself for unit values
    if any(cell in UNITS for cell in table["header"]):
        return True
    return False


def _cell_is_empty(cell: str) -> bool:
    c = cell.strip()
    if c in ("", "-", "\u2014", "NaN", "nan", "Nan", "None"):
        return True
    if re.match(r"^-+$", c):  # "---", "----" separator artifacts
        return True
    if c.lower().startswith("unnamed"):  # "Unnamed: 3", "Unnamed: 0_level_1"
        return True
    return False


def _row_is_all_empty_except_one(row: list[str]) -> bool:
    """Row where <=1 cells are non-empty — document reference or NaN filler."""
    non_empty = [c for c in row if not _cell_is_empty(c)]
    return len(non_empty) <= 1


def _row_is_numeric_header(row: list[str]) -> bool:
    """Row like ['1','2','3','4','5'] — technical markitdown artifact."""
    non_empty = [c for c in row if not _cell_is_empty(c)]
    return len(non_empty) >= 3 and all(re.match(r"^\d+(\.\d+)?$", c) for c in non_empty)


def _row_has_unit_and_qty(row: list[str]) -> bool:
    has_unit = any(c in UNITS for c in row)
    has_qty = any(re.match(r"^\d+(\.\d+)?$", c) for c in row if not _cell_is_empty(c))
    return has_unit and has_qty


def _row_is_section_marker(row: list[str]) -> bool:
    """Row with section name but no unit/qty. Also imported by gost_normalizer.py."""
    non_empty = [c for c in row if not _cell_is_empty(c)]
    return 1 <= len(non_empty) <= 3 and not _row_has_unit_and_qty(row)


def _sanitize_cells(row: list[str]) -> list[str]:
    """Replace junk cell values with empty string, preserving column count."""
    return ["" if _cell_is_empty(c) else c for c in row]


def _build_clean_md(table: dict) -> str:
    lines = []
    if table["heading"]:
        lines.append(f"## {table['heading']}")
    header = _sanitize_cells(table["header"])
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join(["---"] * len(header)) + " |")
    for row in table["rows"]:
        if _row_is_all_empty_except_one(row):
            continue
        if _row_is_numeric_header(row):
            continue
        # Keep only valid data rows (name+unit+qty) and section markers
        if _row_has_unit_and_qty(row) or _row_is_section_marker(row):
            lines.append("| " + " | ".join(_sanitize_cells(row)) + " |")
    return "\n".join(lines)


def clean_md(raw_md: str) -> Optional[str]:
    """
    Parse raw markitdown output, discard stamp tables, filter junk rows.
    Returns cleaned MD string, or None if no specification table found.
    """
    tables = _parse_md_tables(raw_md)
    spec_tables = [t for t in tables if not _is_stamp_table(t) and _is_spec_table(t)]
    if not spec_tables:
        return None
    return "\n\n".join(_build_clean_md(t) for t in spec_tables)
