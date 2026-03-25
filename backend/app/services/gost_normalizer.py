import re
from dataclasses import dataclass
from typing import Literal, Optional
from app.services.md_cleaner import (
    _parse_md_tables, _cell_is_empty, UNITS,
    _row_has_unit_and_qty, _row_is_section_marker,
)

SECTION_KEYWORDS = {
    "equipment": ["оборудован", "щит", "шкаф", "установк", "прибор"],
    "materials": ["материал", "кабел", "провод", "труб", "лоток", "короб"],
    "products": ["изделия", "крепеж", "метиз"],
}

HEADER_MAP = {
    "name": ["наименование"],
    "type_mark": ["тип", "марка", "обозначение"],
    "article": ["код", "артикул", "каталог"],
    "manufacturer": ["производитель", "поставщик", "завод"],
    "unit": ["ед", "единица"],
    "qty": ["кол", "количество"],
}


@dataclass
class RowData:
    pos: int
    name: str
    type_mark: Optional[str]
    article: Optional[str]
    manufacturer: Optional[str]
    unit: str
    qty: int
    section: Literal["equipment", "products", "materials"]


def _detect_section(text: str) -> Optional[str]:
    text_lower = text.lower()
    for section, keywords in SECTION_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return section
    return None


def _map_columns_by_header(header: list[str]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for i, col in enumerate(header):
        col_lower = col.lower()
        if _cell_is_empty(col) or col.lower().startswith("unnamed"):
            continue
        for field, keywords in HEADER_MAP.items():
            if any(kw in col_lower for kw in keywords) and field not in mapping:
                mapping[field] = i
    return mapping


def _map_columns_positional(n_cols: int) -> dict[str, int]:
    """Fallback: name, type_mark, article, manufacturer, unit, qty by position."""
    order = ["name", "type_mark", "article", "manufacturer", "unit", "qty"]
    return {field: i for i, field in enumerate(order) if i < n_cols}


def _coerce_qty(val: str) -> int:
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return 0


def _clean_cell(val: str) -> Optional[str]:
    if _cell_is_empty(val):
        return None
    return val.strip()


def normalize_md(clean_md: str) -> list[RowData]:
    tables = _parse_md_tables(clean_md)
    rows: list[RowData] = []
    pos_counter = 0
    current_section = "equipment"

    for table in tables:
        header = table["header"]
        col_map = _map_columns_by_header(header)
        # Use positional fallback only when NO column keywords are recognized at all
        header_is_data = not col_map
        if header_is_data:
            col_map = _map_columns_positional(len(header))

        # If the header row itself looks like data (no recognizable column names),
        # treat it as a data row too.
        data_rows = table["rows"]
        if header_is_data and _row_has_unit_and_qty(header):
            data_rows = [header] + data_rows

        for row in data_rows:
            if _row_is_section_marker(row):
                marker_text = " ".join(c for c in row if not _cell_is_empty(c))
                detected = _detect_section(marker_text)
                if detected:
                    current_section = detected
                continue

            if not _row_has_unit_and_qty(row):
                continue

            name_idx = col_map.get("name", 0)
            unit_idx = col_map.get("unit", -1)
            qty_idx = col_map.get("qty", -1)

            name = _clean_cell(row[name_idx]) if name_idx < len(row) else None
            if not name:
                continue

            unit_val = row[unit_idx] if 0 <= unit_idx < len(row) else ""
            qty_val = row[qty_idx] if 0 <= qty_idx < len(row) else "0"

            if not unit_val or _cell_is_empty(unit_val):
                unit_val = next((c for c in row if c in UNITS), "шт.")

            pos_counter += 1
            rows.append(RowData(
                pos=pos_counter,
                name=name,
                type_mark=_clean_cell(row[col_map["type_mark"]]) if "type_mark" in col_map and col_map["type_mark"] < len(row) else None,
                article=_clean_cell(row[col_map["article"]]) if "article" in col_map and col_map["article"] < len(row) else None,
                manufacturer=_clean_cell(row[col_map["manufacturer"]]) if "manufacturer" in col_map and col_map["manufacturer"] < len(row) else None,
                unit=unit_val,
                qty=_coerce_qty(qty_val),
                section=current_section,
            ))

    return rows
