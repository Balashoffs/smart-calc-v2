from app.services.md_cleaner import clean_md

STAMP_TABLE = """## О проекте
| Объект | Unnamed: 1 | Название чертежа | Шифр |
| --- | --- | --- | --- |
| Стадион "Газпром Арена" | NaN | Спецификация оборудования | 15/137/12 |
"""

SPEC_TABLE = """## Спецификация
| Поз. | Наименование | Тип, марка | Код продукции | Поставщик | Ед. измерения | Кол. |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2 | 3 | 4 | 5 | 6 | 7.0 |
| NaN | NaN | NaN | NaN | NaN | NaN | NaN |
| KL | Реле миниатюрное | IR-230AC-4CO-D | IR-230AC-4CO-D | DKC | шт. | 21.0 |
| NaN | Колодка 3-х уровневая | IR-B4-SC-2 | IR-B4-SC-2 | DKC | шт. | 21.0 |
"""

SECTION_ROW_TABLE = """## Лист1
| 1 | Unnamed: 1 | Оборудование щитов УСО | NaN | NaN | NaN | NaN |
| --- | --- | --- | --- | --- | --- | --- |
| KL | NaN | Реле миниатюрное | IR-230AC | DKC | шт. | 5 |
"""


def test_removes_stamp_table():
    result = clean_md(STAMP_TABLE + SPEC_TABLE)
    assert result is not None
    assert "Газпром Арена" not in result
    assert "Реле миниатюрное" in result


def test_removes_nan_only_rows():
    result = clean_md(SPEC_TABLE)
    assert "| NaN | NaN | NaN | NaN | NaN | NaN | NaN |" not in result


def test_removes_numeric_header_row():
    result = clean_md(SPEC_TABLE)
    assert "| 1 | 2 | 3 | 4 | 5 | 6 | 7.0 |" not in result


def test_keeps_valid_rows():
    result = clean_md(SPEC_TABLE)
    assert "Реле миниатюрное" in result
    assert "Колодка 3-х уровневая" in result


def test_keeps_section_markers():
    result = clean_md(SECTION_ROW_TABLE)
    assert "Оборудование щитов УСО" in result


def test_returns_none_when_no_spec_table():
    result = clean_md(STAMP_TABLE)
    assert result is None


def test_simple_6col_spec_no_header():
    md = """## Лист1
| Автоматический выключатель трёхплюсный, 32А | Unnamed: 1 | 2CDS253001R0324 | ABB | шт. | 1 |
| --- | --- | --- | --- | --- | --- |
| Автоматический выключатель однополюсный, 6А | NaN | 2CDS251001R0064 | ABB | шт. | 17 |
"""
    result = clean_md(md)
    assert result is not None
    assert "Автоматический выключатель" in result
