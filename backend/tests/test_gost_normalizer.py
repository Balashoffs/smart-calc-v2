from app.services.gost_normalizer import normalize_md, RowData

MD_WITH_HEADER = """## Лист1
| Наименование и техническая характеристика | Тип, марка | Код продукции | Поставщик | Ед. измерения | Кол. |
| --- | --- | --- | --- | --- | --- |
| Реле миниатюрное | IR-230AC-4CO-D | IR-230AC-4CO-D | DKC | шт. | 21.0 |
| Колодка 3-х уровневая | IR-B4-SC-2 | IR-B4-SC-2 | DKC | шт. | 5.0 |
"""

MD_NO_HEADER = """## Лист1
| Автоматический выключатель трёхплюсный, 32А | Unnamed: 1 | 2CDS253001R0324 | ABB | шт. | 1 |
| --- | --- | --- | --- | --- | --- |
| Автоматический выключатель однополюсный, 6А | NaN | 2CDS251001R0064 | ABB | шт. | 17 |
"""

MD_WITH_SECTIONS = """## Спецификация
| Поз. | Наименование | Тип, марка | Код | Поставщик | Ед. изм. | Кол. |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Оборудование | NaN | NaN | NaN | NaN | NaN |
| KL | Реле миниатюрное | IR-230AC | IR-230AC | DKC | шт. | 21.0 |
| 5 | Кабельная продукция | NaN | NaN | NaN | NaN | NaN |
| NaN | Кабель контрольный | КППГЭнг | NaN | Россия | м | 300.0 |
"""


def test_normalize_with_header_returns_rows():
    rows = normalize_md(MD_WITH_HEADER)
    assert len(rows) == 2
    assert rows[0].name == "Реле миниатюрное"
    assert rows[0].type_mark == "IR-230AC-4CO-D"
    assert rows[0].qty == 21
    assert rows[0].pos == 1
    assert rows[1].pos == 2


def test_normalize_no_header_positional_mapping():
    rows = normalize_md(MD_NO_HEADER)
    assert len(rows) == 2
    assert rows[0].name == "Автоматический выключатель трёхплюсный, 32А"
    assert rows[0].article == "2CDS253001R0324"
    assert rows[0].manufacturer == "ABB"
    assert rows[0].unit == "шт."
    assert rows[0].qty == 1


def test_qty_coercion_from_float_string():
    rows = normalize_md(MD_WITH_HEADER)
    assert isinstance(rows[0].qty, int)
    assert rows[0].qty == 21


def test_section_detection():
    rows = normalize_md(MD_WITH_SECTIONS)
    assert rows[0].section == "equipment"
    assert rows[1].section == "materials"  # after "Кабельная продукция" marker


def test_pos_is_auto_sequential():
    rows = normalize_md(MD_WITH_HEADER)
    assert [r.pos for r in rows] == [1, 2]
