import math
import os
import re
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache, partial
from pathlib import Path
from io import BytesIO
from textwrap import indent
from zipfile import ZipFile
import xml.etree.ElementTree as ET

import pytest
import yaml
from hypothesis import assume, event, example, given, settings
from hypothesis import strategies as st
from policyengine_core.errors import ParameterParsingError
from policyengine_core.parameters import ParameterNode, config
from policyengine_core.parameters.operations.uprate_parameters import (
    uprate_parameters,
)

from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    create_economic_assumption_indices,
)
from policyengine_uk.system import system
from policyengine_uk.tax_benefit_system import statutory_parameters
from policyengine_uk.utils import import_obr_forecasts

from policyengine_uk.utils.import_obr_forecasts import (
    ALCOHOL_CLEARANCES,
    CLEARANCE_SERIES_SPECS,
    CLEARANCE_TABLE_ENDS,
    CLEARANCE_TABLE_TEXTS,
    TOBACCO_CLEARANCES,
    RECEIPTS_SERIES_SPECS,
    SERIES_SPECS,
    STATUTORY_GAP_SPECS,
    _sheet_paths,
    ClearanceSeriesSpec,
    ForecastGap,
    LevelAnchor,
    MACHINE_GAMES_HIGHER_STAKE_SHARE,
    ReceiptsGrowth,
    ReceiptsLine,
    ReceiptsSeriesSpec,
    machine_games_spec,
    average_earnings_path,
    average_earnings_years,
    build_model_index,
    check_index,
    compute_level_growth,
    compute_receipts_growth,
    compound_model_index,
    find_receipts_line,
    format_gap,
    format_growth,
    get_yoy_growth_path,
    growth_in_effect,
    infer_workbook_release,
    level_text,
    main,
    nearest_units,
    per_head_growth,
    population_growth,
    projected_rate_units,
    read_calendar_values,
    read_level_anchor,
    read_sheet_rows,
    receipts_label,
    read_workbook_sheets,
    render_forecast_gap_yaml,
    render_level_series_yaml,
    render_receipts_growth_yaml,
    render_yoy_growth_yaml,
    build_efo_href,
    compute_statutory_forecast_gaps,
    extract_annual_series_from_xlsx,
    extract_september_cpi_from_receipts,
    infer_forecast_start_year,
    infer_release,
    update_forecast_gap_yaml,
    update_yoy_growth_yaml,
)


def make_inline_cell(ref: str, value: str) -> str:
    return f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>'


def make_number_cell(ref: str, value: float) -> str:
    return f'<c r="{ref}"><v>{value}</v></c>'


def make_sheet(rows: dict[int, list[str]]) -> bytes:
    row_xml = []
    for row_num in sorted(rows):
        row_xml.append(f'<row r="{row_num}">{"".join(rows[row_num])}</row>')
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(row_xml)}</sheetData>"
        "</worksheet>"
    )
    return xml.encode()


def make_test_xlsx(earnings_quarter: bool = True) -> bytes:
    workbook_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="1.6" sheetId="1" r:id="rId1"/>
    <sheet name="1.7" sheetId="2" r:id="rId2"/>
    <sheet name="1.16" sheetId="3" r:id="rId3"/>
    <sheet name="1.13" sheetId="4" r:id="rId4"/>
  </sheets>
</workbook>
"""
    rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet4.xml"/>
</Relationships>
"""

    sheet_16 = make_sheet(
        {
            3: [make_inline_cell("Q3", "Average weekly earnings growth (per cent)")],
            97: [
                make_inline_cell("B97", "2025"),
                make_number_cell("Q97", 5.17),
            ],
            98: [
                make_inline_cell("B98", "2026"),
                make_number_cell("Q98", 3.33),
            ],
            **(
                {
                    99: [
                        make_inline_cell("B99", "2026Q2"),
                        make_number_cell("Q99", 3.67),
                    ]
                }
                if earnings_quarter
                else {}
            ),
        }
    )
    sheet_17 = make_sheet(
        {
            3: [
                make_inline_cell("C3", "RPI"),
                make_inline_cell("E3", "CPI"),
                make_inline_cell("F3", "CPIH"),
                make_inline_cell(
                    "H3",
                    "Mortgage interest payments on dwellings (per cent change on a year earlier)",
                ),
                make_inline_cell(
                    "I3",
                    "Actual rents for housing (per cent change on a year earlier)",
                ),
            ],
            98: [
                make_inline_cell("B98", "2025"),
                make_number_cell("C98", 4.33),
                make_number_cell("E98", 3.45),
                make_number_cell("F98", 3.88),
                make_number_cell("H98", 9.52),
                make_number_cell("I98", 5.42),
            ],
            99: [
                make_inline_cell("B99", "2026"),
                make_number_cell("C99", 3.71),
                make_number_cell("E99", 2.48),
                make_number_cell("F99", 2.55),
                make_number_cell("H99", 7.97),
                make_number_cell("I99", 3.34),
            ],
            100: [
                make_inline_cell("B100", "2026Q3"),
                make_number_cell("C100", 3.2),
                make_number_cell("E100", 2.08),
                make_number_cell("F100", 2.3),
                make_number_cell("H100", 8.0),
                make_number_cell("I100", 3.3),
            ],
        }
    )
    sheet_116 = make_sheet(
        {
            3: [
                make_inline_cell(
                    "D3",
                    "House price index (per cent change on a year earlier)",
                )
            ],
            97: [
                make_inline_cell("B97", "2025"),
                make_number_cell("D97", 2.80),
            ],
            98: [
                make_inline_cell("B98", "2026"),
                make_number_cell("D98", 2.40),
            ],
        }
    )

    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("xl/workbook.xml", workbook_xml)
        archive.writestr("xl/_rels/workbook.xml.rels", rels_xml)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_16)
        archive.writestr("xl/worksheets/sheet2.xml", sheet_17)
        archive.writestr("xl/worksheets/sheet3.xml", sheet_116)
        archive.writestr("xl/worksheets/sheet4.xml", nlw_sheet(nlw_rows()))
    return buffer.getvalue()


def test_extract_annual_series_from_xlsx():
    series = extract_annual_series_from_xlsx(make_test_xlsx())

    assert series["average_earnings"] == {2025: 0.0517, 2026: 0.0333}
    assert series["rpi"] == {2025: 0.0433, 2026: 0.0371}
    assert series["consumer_price_index"] == {2025: 0.0345, 2026: 0.0248}
    assert series["cpih"] == {2025: 0.0388, 2026: 0.0255}
    assert series["mortgage_interest"] == {2025: 0.0952, 2026: 0.0797}
    assert series["rent"] == {2025: 0.0542, 2026: 0.0334}
    assert series["house_prices"] == {2025: 0.028, 2026: 0.024}


def test_release_inference_helpers():
    assert infer_release("Economy_Detailed_forecast_tables_November_2025.xlsx") == (
        "November",
        2025,
    )
    assert infer_forecast_start_year("March", 2026) == 2025
    assert build_efo_href("March", 2026) == (
        "https://obr.uk/efo/economic-and-fiscal-outlook-march-2026/"
    )


def test_update_yoy_growth_yaml_updates_forecast_window_only(tmp_path):
    yaml_path = tmp_path / "yoy_growth.yaml"
    yaml_path.write_text("""obr:
  rpi:
    values:
      2024-01-01: 0.0300
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2031-01-01: 0.0230
    metadata:
      reference:
        - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.7)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
  average_earnings:
    values:
      2024-01-01: 0.0400
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2031-01-01: 0.0383
    metadata:
      reference:
        - title: Old
          href: https://example.com/old
  consumer_price_index:
    values:
      2024-01-01: 0.0200
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2031-01-01: 0.0200
    metadata:
      reference:
        - title: Old
          href: https://example.com/old
  cpih:
    values:
      2024-01-01: 0.0200
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2031-01-01: 0.0230
    metadata:
      reference:
        - title: Old
          href: https://example.com/old
  house_prices:
    values:
      2024-01-01: 0.0100
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2031-01-01: 0.0200
    metadata:
      reference:
        - title: Old
          href: https://example.com/old
  mortgage_interest:
    values:
      2024-01-01: 0.1000
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2031-01-01: 0.0300
    metadata:
      reference:
        - title: Old
          href: https://example.com/old
  rent:
    values:
      2024-01-01: 0.0500
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2031-01-01: 0.0200
    metadata:
      reference:
        - title: Old
          href: https://example.com/old
""")

    update_yoy_growth_yaml(
        yaml_path=yaml_path,
        series_values=extract_annual_series_from_xlsx(make_test_xlsx()),
        month="March",
        year=2026,
        forecast_start_year=2025,
        forecast_years=2,
    )

    content = yaml_path.read_text()
    assert "2024-01-01: 0.0300" in content
    assert "2025-01-01: 0.0433" in content
    assert "2026-01-01: 0.0371" in content
    assert "2031-01-01: 0.0230" in content
    assert "2025-01-01: 0.0280" in content
    assert "2026-01-01: 0.0240" in content
    assert (
        "OBR EFO March 2026 (detailed forecast tables, economy, Table 1.16)" in content
    )
    assert "https://obr.uk/efo/economic-and-fiscal-outlook-march-2026/" in content


def test_update_yoy_growth_yaml_keeps_existing_values_when_obr_has_blank_years(
    tmp_path,
):
    yaml_path = tmp_path / "yoy_growth.yaml"
    yaml_path.write_text("""obr:
  mortgage_interest:
    values:
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2027-01-01: 0.0553
    metadata:
      reference:
        - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.7)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
  rpi:
    values:
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2027-01-01: 0.0000
    metadata:
      reference:
        - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.7)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
  average_earnings:
    values:
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2027-01-01: 0.0000
    metadata:
      reference:
        - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.6)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
  consumer_price_index:
    values:
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2027-01-01: 0.0000
    metadata:
      reference:
        - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.7)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
  cpih:
    values:
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2027-01-01: 0.0000
    metadata:
      reference:
        - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.7)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
  house_prices:
    values:
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2027-01-01: 0.0000
    metadata:
      reference:
        - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.16)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
  rent:
    values:
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2027-01-01: 0.0000
    metadata:
      reference:
        - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.7)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
""")

    update_yoy_growth_yaml(
        yaml_path=yaml_path,
        series_values=extract_annual_series_from_xlsx(make_test_xlsx()),
        month="March",
        year=2026,
        forecast_start_year=2025,
        forecast_years=3,
    )

    content = yaml_path.read_text()
    assert "2025-01-01: 0.0952" in content
    assert "2026-01-01: 0.0797" in content
    assert "2027-01-01: 0.0553" in content


def make_workbook(sheets: dict[str, bytes]) -> bytes:
    """An XLSX with the given sheets, in order."""
    names = list(sheets)
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        "<sheets>"
        + "".join(
            f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>'
            for i, name in enumerate(names, start=1)
        )
        + "</sheets></workbook>"
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/'
            f'officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(names) + 1)
        )
        + "</Relationships>"
    )
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("xl/workbook.xml", workbook_xml)
        archive.writestr("xl/_rels/workbook.xml.rels", rels_xml)
        for i, name in enumerate(names, start=1):
            archive.writestr(f"xl/worksheets/sheet{i}.xml", sheets[name])
    return buffer.getvalue()


def column_letter(index: int) -> str:
    return chr(ord("A") + index - 1)


def receipts_table(
    title: str,
    first_year: int,
    rows: list[tuple[str, tuple]],
    first_column: int = 3,
    outturn_years: int = 1,
) -> bytes:
    """A receipts table laid out as the OBR's: title in B2, the "Outturn"
    and "Forecast" markers in row 4 (each only where it has years), fiscal
    years in row 5, then one row per line (label in column B). Levels may be
    numbers or published cell text."""
    years = max(len(levels) for _, levels in rows)
    columns = [column_letter(first_column + i) for i in range(years)]
    sheet = {
        1: [make_inline_cell("A1", "Back to contents")],
        2: [make_inline_cell("B2", title)],
        3: [make_inline_cell(f"{columns[0]}3", "£ billion")],
        4: [
            *([make_inline_cell(f"{columns[0]}4", "Outturn")] if outturn_years else []),
            *(
                [make_inline_cell(f"{columns[outturn_years]}4", "Forecast")]
                if outturn_years < years
                else []
            ),
        ],
        5: [
            make_inline_cell(
                f"{column}5", f"{first_year + i}-{str(first_year + i + 1)[2:]}"
            )
            for i, column in enumerate(columns)
        ],
    }
    for row, (label, levels) in enumerate(rows, start=6):
        sheet[row] = [make_inline_cell(f"B{row}", label)] + [
            make_number_cell(f"{column}{row}", level)
            for column, level in zip(columns, levels)
        ]
    return make_sheet(sheet)


# Synthetic receipts, £bn, by property type and nation, from each EFO's
# first (outturn) year. Growth is checked against these by hand.
RECEIPTS_LEVELS = {
    "residential": (10.0, 11.0, 12.1),
    "non_residential": (4.0, 5.0, 4.5),
    "great_britain": (30.0, 31.5, 33.075),
    "northern_ireland": (0.4, 0.41, 0.4182),
}
PREVIOUS_RECEIPTS_LEVELS = {
    "residential": (8.0, 9.9, 10.5),
    "non_residential": (3.2, 3.0, 3.1),
    "great_britain": (29.0, 30.1, 31.0),
    "northern_ireland": (0.39, 0.395, 0.4),
}
# Synthetic betting and gaming duty receipts, £bn, from the year after each
# EFO's first (outturn) year, as the OBR's forecast breakdown starts. Remote
# Gaming Duty doubles in 2026-27 (2.8 = 1.4 x 40% / 21% x 1.05), when its
# rate rises from 21% to 40%, so its base grows 5%.
GAMBLING_LEVELS = {
    "remote_gaming": (1.4, 2.8, 2.94),
    "lottery": (1.0, 1.05, 1.1),
    "general_betting": (0.7, 0.72, 0.9),
    "machine_games": (0.65, 0.66, 0.8),
    "gaming": (0.17, 0.18, 0.19),
    "bingo": (0.03, 0.0001, 0.0),
    "pool_betting": (0.004, 0.0042, 0.0044),
}
GAMBLING_LABELS = {
    "remote_gaming": "Remote gaming duty",
    "lottery": "Lottery duty",
    "general_betting": "General betting duty",
    "machine_games": "Machine games duty",
    "gaming": "Gaming duty",
    "bingo": "Bingo duty",
    "pool_betting": "Pool betting duty",
}
# Synthetic clearances from each EFO's first (outturn) year, in each line's
# own unit: million sticks, thousand kg or thousand hectolitres of alcohol.
CLEARANCE_LEVELS = {
    "cigarettes": (12_000.0, 10_800.0, 9_720.0),
    "hand_rolling_tobacco": (3_300.0, 3_135.0, 2_978.25),
    "other_tobacco_products": (600.0, 588.0, 576.24),
    "beer_and_cider": (2_100.0, 2_079.0, 2_058.21),
    "wine": (1_570.0, 1_585.7, 1_569.843),
    "spirits": (1_270.0, 1_257.3, 1_244.727),
}
PREVIOUS_CLEARANCE_LEVELS = {
    "cigarettes": (13_500.0, 12_150.0, 11_000.0),
    "hand_rolling_tobacco": (4_000.0, 3_600.0, 3_400.0),
    "other_tobacco_products": (700.0, 650.0, 640.0),
    "beer_and_cider": (2_150.0, 2_120.0, 2_100.0),
    "wine": (1_600.0, 1_590.0, 1_580.0),
    "spirits": (1_300.0, 1_280.0, 1_270.0),
}


def clearance_table(
    title: str,
    first_year: int,
    rows: list[tuple[str, tuple]],
    notes: tuple[str, ...] = (),
    outturn_years: int = 1,
    start: int = 2,
    unit: str | None = None,
) -> dict[int, list[str]]:
    """Build a table in the layout of the OBR's Tables 4.11 and 4.12: title
    in column B, the "Outturn" and "Forecast" markers on the next row,
    fiscal years on the row after, then one row per line and any notes. A
    clearance table has no unit cell, since the OBR states the unit in a
    label or a note; ``unit`` adds one on a row of its own below the title,
    as a receipts table has."""
    years = max(len(levels) for _, levels in rows)
    columns = [column_letter(3 + i) for i in range(years)]
    sheet = {start: [make_inline_cell(f"B{start}", title)]}
    if unit is not None:
        start += 1
        sheet[start] = [make_inline_cell(f"C{start}", unit)]
    sheet[start + 1] = [
        *([make_inline_cell(f"C{start + 1}", "Outturn")] if outturn_years else []),
        *(
            [make_inline_cell(f"{columns[outturn_years]}{start + 1}", "Forecast")]
            if outturn_years < years
            else []
        ),
    ]
    sheet[start + 2] = [
        make_inline_cell(
            f"{column}{start + 2}", f"{first_year + i}-{str(first_year + i + 1)[2:]}"
        )
        for i, column in enumerate(columns)
    ]
    row = start + 3
    for label, levels in rows:
        sheet[row] = [make_inline_cell(f"B{row}", label)] + [
            make_number_cell(f"{column}{row}", level)
            for column, level in zip(columns, levels)
        ]
        row += 1
    for note in notes:
        sheet[row] = [make_inline_cell(f"B{row}", note)]
        row += 1
    return sheet


def tobacco_table(chapter, first_year, levels, outturn_years=1):
    """Build Table 4.11 (3.11 to March 2026): cigarettes in million sticks,
    then non-cigarette clearances in thousand kg and their "of which" split."""
    non_cigarette = tuple(
        float(hand_rolled) + float(other)
        for hand_rolled, other in zip(
            levels["hand_rolling_tobacco"], levels["other_tobacco_products"]
        )
    )
    return make_sheet(
        {
            1: [make_inline_cell("A1", "Back to contents")],
            **clearance_table(
                f" {chapter}.11 Tobacco clearances",
                first_year,
                [
                    ("Cigarette clearances (million sticks)", levels["cigarettes"]),
                    ("Non-cigarette clearances ('000s kg)", non_cigarette),
                    ("of which:", ()),
                    ("Hand rolled tobacco clearances", levels["hand_rolling_tobacco"]),
                    ("Other tobacco products", levels["other_tobacco_products"]),
                ],
                outturn_years=outturn_years,
            ),
        }
    )


def alcohol_table(chapter, first_year, levels, outturn_years=1, note=None):
    """Build Table 4.12 (3.12 to March 2026): clearances in thousand
    hectolitres of alcohol, which the OBR states in a note, then the duties'
    receipts in £ billion under the same labels, which the importer must not
    read for the clearance lines."""
    labels = {
        "beer_and_cider": " Beer and cider",
        "wine": " Wine1",
        "spirits": " Spirits2",
    }
    clearances = clearance_table(
        f"{chapter}.12 Alcohol clearance forecasts",
        first_year,
        [(labels[key], levels[key]) for key in labels],
        notes=(
            note or "Note: All clearances are in thousands of hectolitres of alcohol.",
            "1 Includes other fermented products such as fruit ciders.",
            "2 Includes spirit-based ‘ready-to-drinks’ such as alcopops.",
        ),
        outturn_years=outturn_years,
    )
    receipts = clearance_table(
        f"{chapter}.12 Alcohol receipts forecasts",
        first_year,
        [(labels[key], (4.0,) * len(levels[key])) for key in labels],
        notes=("Note: All taxes are on an accrued basis.",),
        outturn_years=outturn_years,
        start=max(clearances) + 2,
        unit="£ billion",
    )
    return make_sheet(
        {1: [make_inline_cell("A1", "Back to contents")], **clearances, **receipts}
    )


def make_receipts_xlsx(
    release: str | None = "March 2026",
    first_year: int = 2024,
    levels: dict[str, tuple] | None = None,
    cash_table: str = "3.8",
    northern_ireland_label: str = "Northern Ireland business rates",
    outturn_years: int = 1,
    sdlt_rows: list[tuple[str, tuple]] | None = None,
    chapter: int = 3,
    gambling_levels: dict[str, tuple] | None = None,
    clearance_levels: dict[str, tuple] | None = None,
    alcohol_note: str | None = None,
) -> bytes:
    """Receipts tables numbered in ``chapter``: 3 to March 2026, 4 from
    October 2026."""
    levels = levels or RECEIPTS_LEVELS
    gambling_levels = gambling_levels or GAMBLING_LEVELS
    clearance_levels = clearance_levels or CLEARANCE_LEVELS
    sheet_318 = make_sheet({2: [make_inline_cell("B2", "Other table")]})
    sheet_319 = make_sheet(
        {
            # An earlier table on the same sheet, with other years.
            2: [
                make_inline_cell("C2", "2020-21"),
                make_inline_cell("D2", "2021-22"),
            ],
            4: [
                make_inline_cell("C4", "2026-27"),
                make_inline_cell("D4", "2027-28"),
            ],
            21: [
                make_inline_cell("B21", "Memo: CPI used to uprate thresholds"),
                make_number_cell("C21", 3.81),
                make_number_cell("D21", 2.12),
            ],
        }
    )
    sheets = {}
    if release is not None:
        sheets["Contents"] = make_sheet(
            {
                2: [
                    make_inline_cell(
                        "B2",
                        f"{release} Economic and fiscal outlook – detailed "
                        "forecast tables: receipts",
                    )
                ],
                # The contents list names tables but holds none of their rows.
                6: [make_inline_cell("B6", f"{chapter}.2 Other taxes")],
            }
        )
    sheets[f"{chapter}.2"] = receipts_table(
        f"{chapter}.2 Other taxes",
        first_year,
        [
            (
                "Northern Ireland domestic rates",
                (0.5,) * len(levels["northern_ireland"]),
            ),
            (northern_ireland_label, levels["northern_ireland"]),
            ("Other taxes1", (12.0,) * len(levels["northern_ireland"])),
        ],
        outturn_years=outturn_years,
    )
    sheets[f"{chapter}.7"] = receipts_table(
        f"{chapter}.7 Property transactions taxes: Receipts by sector",
        first_year,
        sdlt_rows
        if sdlt_rows is not None
        else [
            (
                "Total SDLT",
                tuple(
                    r + n
                    for r, n in zip(levels["residential"], levels["non_residential"])
                ),
            ),
            ("SDLT from residential property", levels["residential"]),
            ("SDLT from non-residential property", levels["non_residential"]),
        ],
        outturn_years=outturn_years,
    )
    # An accrued table with a "Business rates" row of its own, which the
    # cash-basis series must not read.
    sheets[f"{chapter}.5"] = receipts_table(
        f"{chapter}.5 Current receipts (on an accrued basis)",
        first_year,
        [("Business rates", (99.0,) * len(levels["great_britain"]))],
        outturn_years=outturn_years,
    )
    sheets[cash_table] = receipts_table(
        f"{cash_table} Current receipts (on a cash basis)",
        first_year,
        [
            ("Stamp duty land tax", (14.0,) * len(levels["great_britain"])),
            ("Business rates", levels["great_britain"]),
            ("Council tax", (46.0,) * len(levels["great_britain"])),
        ],
        first_column=4,
        outturn_years=outturn_years,
    )
    # The betting and gaming breakdown publishes forecasts only, from the
    # year after the outturn year, under a total and an "of which" row.
    sheets[f"{chapter}.10"] = receipts_table(
        f"{chapter}.10 Betting and gaming duties forecast breakdown",
        first_year + 1,
        [
            (
                "Betting and gaming duties",
                tuple(
                    sum(float(level) for level in year)
                    for year in zip(*gambling_levels.values())
                ),
            ),
            ("of which:", ()),
            *((GAMBLING_LABELS[key], gambling_levels[key]) for key in GAMBLING_LABELS),
        ],
        outturn_years=0,
    )
    sheets[f"{chapter}.11"] = tobacco_table(
        chapter, first_year, clearance_levels, outturn_years
    )
    sheets[f"{chapter}.12"] = alcohol_table(
        chapter, first_year, clearance_levels, outturn_years, alcohol_note
    )
    sheets[f"{chapter}.18"] = sheet_318
    sheets[f"{chapter}.19"] = sheet_319
    return make_workbook(sheets)


def make_previous_receipts_xlsx(**overrides) -> bytes:
    """The EFO before: outturn a year earlier, current receipts in Table 3.9
    and the Northern Ireland label in title case, as in March 2025."""
    return make_receipts_xlsx(
        **{
            "release": "March 2025",
            "first_year": 2023,
            "levels": PREVIOUS_RECEIPTS_LEVELS,
            "cash_table": "3.9",
            "northern_ireland_label": "Northern Ireland Business Rates",
            "clearance_levels": PREVIOUS_CLEARANCE_LEVELS,
            **overrides,
        }
    )


def test_september_cpi_is_keyed_to_the_september_before_the_uprating_year():
    table, rates = extract_september_cpi_from_receipts(make_receipts_xlsx())

    assert table == "3.19"
    assert rates == {2025: 0.0381, 2026: 0.0212}


def test_statutory_forecast_gaps_use_the_statutory_quarter():
    gaps = compute_statutory_forecast_gaps(make_test_xlsx(), 2025, 2)

    # Q3 CPI 2.08% minus calendar-year 2.48%; no 2025 quarter in the fixture.
    assert {y: g.value for y, g in gaps["cpi_september"].items()} == {2026: -0.004}
    # Q2 earnings 3.67% minus calendar-year 3.33%.
    assert {y: g.value for y, g in gaps["awe_total_pay_may_july"].items()} == {
        2026: 0.0034
    }


def test_statutory_forecast_gaps_prefer_published_september_cpi():
    gaps = compute_statutory_forecast_gaps(
        make_test_xlsx(), 2025, 2, receipts_xlsx_bytes=make_receipts_xlsx()
    )

    # September 2025 (3.81%) minus calendar-year 2025 CPI (3.45%), and
    # September 2026 (2.12%) minus calendar-year 2026 CPI (2.48%).
    cpi = gaps["cpi_september"]
    assert {y: g.value for y, g in cpi.items()} == {2025: 0.0036, 2026: -0.0036}
    assert "receipts Table 3.19" in cpi[2026].source


def test_update_forecast_gap_yaml_rewrites_values_and_reference(tmp_path):
    yaml_path = tmp_path / "cpi_september.yaml"
    yaml_path.write_text("""description: Gap.
values:
  2010-09-01: 0
  2025-09-01: 0.001
  2031-09-01: 0
metadata:
  unit: /1
  documentation: |
    Kept.
  reference:
    - title: OBR EFO November 2025 (detailed forecast tables, economy, Table 1.7)
      href: https://obr.uk/efo/economic-and-fiscal-outlook-november-2025/
""")
    spec = next(s for s in STATUTORY_GAP_SPECS if s.key == "cpi_september")
    gaps = compute_statutory_forecast_gaps(
        make_test_xlsx(), 2025, 2, receipts_xlsx_bytes=make_receipts_xlsx()
    )["cpi_september"]

    update_forecast_gap_yaml(yaml_path, spec, gaps, "March", 2026)

    content = yaml_path.read_text()
    assert "2025-09-01: 0.0036" in content
    assert "2026-09-01: -0.0036" in content
    assert "2027-09-01: 0" in content
    assert "0.001" not in content
    assert "Kept." in content
    assert "November 2025" not in content
    assert (
        "OBR EFO March 2026 (detailed forecast tables, economy, Table 1.7)" in content
    )
    assert (
        "OBR EFO March 2026 (detailed forecast tables, receipts, Table 3.19)" in content
    )
    assert "https://obr.uk/efo/economic-and-fiscal-outlook-march-2026/" in content


def test_gaps_are_measured_from_the_stored_calendar_growth():
    """Stored growth plus the gap must equal the OBR figure, so the gap is
    taken from whatever yoy_growth.yaml holds, not the unrounded workbook."""
    gaps = compute_statutory_forecast_gaps(
        make_test_xlsx(),
        2026,
        1,
        calendar_values={
            "consumer_price_index": {2026: 0.025},
            "average_earnings": {2026: 0.033},
        },
    )
    assert gaps["cpi_september"][2026].value == pytest.approx(0.0208 - 0.025)
    assert gaps["awe_total_pay_may_july"][2026].value == pytest.approx(0.0367 - 0.033)


def test_read_calendar_values(tmp_path):
    path = tmp_path / "yoy_growth.yaml"
    path.write_text(YOY_GROWTH_FIXTURE)
    values = read_calendar_values(path)
    assert values["consumer_price_index"] == {
        2024: 0.02,
        2025: 0.0,
        2026: 0.0,
        2031: 0.02,
    }


@pytest.mark.parametrize(
    "value, text",
    [
        (3e-05, "0.00003"),
        (-4e-05, "-0.00004"),
        (0.0003, "0.0003"),
        (0.0, "0"),
        (-0.00184, "-0.00184"),
    ],
)
def test_small_gaps_are_written_in_fixed_point(value, text):
    """YAML 1.1 reads 3e-05 as a string, which breaks parameter loading."""
    assert format_gap(value) == text
    spec = next(s for s in STATUTORY_GAP_SPECS if s.key == "cpi_september")
    content = render_forecast_gap_yaml(
        GAP_FIXTURE, spec, {2027: ForecastGap(value, "test", "test")}, "March", 2026
    )
    assert isinstance(yaml.safe_load(content)["values"][date(2027, 9, 1)], (int, float))


SERIES_KEYS = [
    "rpi",
    "average_earnings",
    "consumer_price_index",
    "cpih",
    "house_prices",
    "mortgage_interest",
    "rent",
]
FLAT_SERIES_FIXTURE = """  {key}:
    values:
      2024-01-01: 0.0200
      2025-01-01: 0.0000
      2026-01-01: 0.0000
      2031-01-01: 0.0200
    metadata:
      reference:
        - title: Old
          href: https://example.com/old
"""
RECEIPTS_SERIES_FIXTURE = """    {key}:
      description: {key} receipts growth.
      values:
        # Outturn (2023-24 over 2022-23), from an older EFO
        2023-01-01: 0.0500
        # Older forecast
        2024-01-01: 0.0100
        2025-01-01: 0.0100
        2031-01-01: 0.0200
      metadata:
        unit: /1
        label: {key} receipts growth
        reference:
          - title: Old
            href: https://example.com/old
"""
RECEIPTS_FIXTURE = (
    "\n  # Receipts growth; this comment and the blank lines around it stay.\n"
    "  stamp_duty_land_tax:\n"
    + RECEIPTS_SERIES_FIXTURE.format(key="residential")
    + RECEIPTS_SERIES_FIXTURE.format(key="non_residential")
    + "  business_rates:\n"
    + RECEIPTS_SERIES_FIXTURE.format(key="great_britain")
    + RECEIPTS_SERIES_FIXTURE.format(key="northern_ireland")
    + "\n"
)
# The gambling duty bases, which the importer writes per head of
# ons.population under per_capita.
PER_CAPITA_FIXTURE = (
    "  per_capita:\n"
    "    gambling_duty_bases:\n"
    + "".join(
        indent(RECEIPTS_SERIES_FIXTURE.format(key=key), "  ")
        for key in (
            "remote_gaming",
            "lottery",
            "general_betting",
            "machine_games",
            "gaming",
            "bingo",
            "pool_betting",
        )
    )
    + "\n"
)
LEVEL_SERIES_FIXTURE = """  national_living_wage:
    description: National living wage growth.
    # The series' own comment stays.
    values:
      # From an older table
      2021-01-01: 0.0100
      # Older estimates
      2024-01-01: 0.0100
      2031-01-01: 0.0200
    metadata:
      unit: /1
      reference:
        - title: Old
          href: https://example.com/old
        - title: Kept
          href: https://example.com/kept
"""
CLEARANCE_SERIES_FIXTURE = """      {key}:
        description: {key} clearances growth per person.
        values:
          # Base year, which every run keeps
          2023-01-01: 0.0000
          # Older forecast
          2024-01-01: 0.0100
          2031-01-01: 0.0200
        metadata:
          unit: /1
          label: {key} clearances growth per person
          reference:
            - title: Old
              href: https://example.com/old
"""
CLEARANCE_FIXTURE = (
    "".join(
        f"    {group}:\n"
        + "".join(
            CLEARANCE_SERIES_FIXTURE.format(key=spec.path[-1])
            for spec in CLEARANCE_SERIES_SPECS
            if spec.path[1] == group
        )
        for group in ("tobacco_clearances", "alcohol_clearances")
    )
    + "\n"
)
# Population growth changes in 2026 and 2030, so each year's per-head growth
# must take that year's population growth out.
POPULATION_FIXTURE = """ons:
  population:
    values:
      2024-01-01: 0.0100
      2026-01-01: 0.0200
      2030-01-01: -0.0050
"""
YOY_GROWTH_FIXTURE = (
    "obr:\n"
    + "".join(FLAT_SERIES_FIXTURE.format(key=key) for key in SERIES_KEYS[:2])
    + LEVEL_SERIES_FIXTURE
    + RECEIPTS_FIXTURE
    + PER_CAPITA_FIXTURE
    + CLEARANCE_FIXTURE
    + "".join(FLAT_SERIES_FIXTURE.format(key=key) for key in SERIES_KEYS[2:])
    + POPULATION_FIXTURE
)
GAP_FIXTURE = """description: Gap.
values:
  2010-09-01: 0
metadata:
  unit: /1
  reference:
    - title: Old
      href: https://example.com/old
"""


def write_tree(tmp_path):
    """A yoy_growth.yaml with the forecast_gap files next to it."""
    yoy = tmp_path / "economic_assumptions" / "yoy_growth.yaml"
    gap_dir = yoy.parent / "statutory_uprating_inputs" / "forecast_gap"
    gap_dir.mkdir(parents=True)
    yoy.write_text(YOY_GROWTH_FIXTURE)
    for spec in STATUTORY_GAP_SPECS:
        (gap_dir / f"{spec.key}.yaml").write_text(
            GAP_FIXTURE.replace("09-01", spec.month_day)
        )
    return yoy, gap_dir


@contextmanager
def synthetic_nlw_model():
    """Run main on the test files with the national living wage's index from
    create_economic_assumption_indices on the test file alone, and its
    anchor from the rate the test table's note sets. The model's other
    generation steps cannot read the fixture's short growth series (its rpi
    starts in 2024)."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(import_obr_forecasts, "build_model_index", fixture_index)
        patch.setattr(
            import_obr_forecasts, "read_level_anchor", lambda spec: CLI_NLW_ANCHOR
        )
        yield


def run_main(
    tmp_path, workbook, *extra, receipts=None, previous_receipts=None, previous=True
):
    economy = tmp_path / "economy_march_2026.xlsx"
    economy.write_bytes(workbook)
    receipts_path = tmp_path / "receipts.xlsx"
    receipts_path.write_bytes(receipts or make_receipts_xlsx())
    previous_path = tmp_path / "previous_receipts.xlsx"
    previous_path.write_bytes(previous_receipts or make_previous_receipts_xlsx())
    with synthetic_nlw_model():
        return main(
            [
                "--file",
                str(economy),
                "--forecast-start-year",
                "2025",
                "--forecast-years",
                "2",
                "--release-month",
                "March",
                "--release-year",
                "2026",
                "--receipts-file",
                str(receipts_path),
                *(["--previous-receipts-file", str(previous_path)] if previous else []),
                *extra,
            ]
        )


def test_main_writes_growth_and_gaps_next_to_the_yaml_path(tmp_path):
    yoy, gap_dir = write_tree(tmp_path)
    assert run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy)) == 0

    assert "2026-01-01: 0.0248" in yoy.read_text()
    cpi = yaml.safe_load((gap_dir / "cpi_september.yaml").read_text())["values"]
    # September 2026 (2.12%) minus the 2026 CPI just written (2.48%).
    assert cpi[date(2026, 9, 1)] == pytest.approx(-0.0036)
    awe = yaml.safe_load((gap_dir / "awe_total_pay_may_july.yaml").read_text())
    assert awe["values"][date(2026, 7, 1)] == pytest.approx(0.0034)


def test_main_writes_nothing_when_a_gap_cannot_be_built(tmp_path):
    """Without the Q2 earnings row there is no earnings gap: the run fails
    before any file changes, so growth and gaps never mix two forecasts."""
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_text() for path in [yoy, *gap_dir.iterdir()]}

    with pytest.raises(ValueError, match="No forecast gaps"):
        run_main(
            tmp_path, make_test_xlsx(earnings_quarter=False), "--yaml-path", str(yoy)
        )

    assert {path: path.read_text() for path in before} == before


def test_main_requires_the_receipts_tables_for_the_gaps(tmp_path):
    yoy, _ = write_tree(tmp_path)
    economy = tmp_path / "economy_march_2026.xlsx"
    economy.write_bytes(make_test_xlsx())
    with pytest.raises(ValueError, match="receipts"):
        main(["--file", str(economy), "--yaml-path", str(yoy)])


def test_gaps_only_leaves_growth_alone(tmp_path):
    yoy, gap_dir = write_tree(tmp_path)
    growth = yoy.read_text()
    assert (
        run_main(
            tmp_path,
            make_test_xlsx(),
            "--yaml-path",
            str(yoy),
            "--gaps-only",
            previous=False,
        )
        == 0
    )

    assert yoy.read_text() == growth
    cpi = yaml.safe_load((gap_dir / "cpi_september.yaml").read_text())["values"]
    # September 2026 (2.12%) minus the stored 2026 CPI (0%).
    assert cpi[date(2026, 9, 1)] == pytest.approx(0.0212)


@pytest.mark.parametrize("failing_call", [1, 2, 3])
def test_main_restores_every_file_when_a_write_fails(
    tmp_path, monkeypatch, failing_call
):
    """A failure while moving the second or third file into place (or the
    first) leaves growth and both gap files exactly as they were."""
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_text() for path in [yoy, *gap_dir.iterdir()]}
    real_replace = os.replace
    calls = []

    def flaky_replace(source, target):
        calls.append(target)
        if len(calls) == failing_call:
            raise OSError("disk full")
        real_replace(source, target)

    monkeypatch.setattr(import_obr_forecasts.os, "replace", flaky_replace)
    with pytest.raises(OSError, match="disk full"):
        run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy))

    assert {path: path.read_text() for path in before} == before
    leftovers = [*tmp_path.rglob("*.staged"), *tmp_path.rglob("*.backup")]
    assert leftovers == []


def test_main_leaves_files_alone_when_staging_fails(tmp_path, monkeypatch):
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_text() for path in [yoy, *gap_dir.iterdir()]}
    real_write_text = Path.write_text
    staged = []

    def flaky_write_text(self, *args, **kwargs):
        if self.name.endswith(".staged"):
            staged.append(self)
            if len(staged) == 2:
                raise OSError("disk full")
        return real_write_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", flaky_write_text)
    with pytest.raises(OSError, match="disk full"):
        run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy))

    assert {path: path.read_text() for path in before} == before
    assert [*tmp_path.rglob("*.staged"), *tmp_path.rglob("*.backup")] == []


def test_a_failed_restore_keeps_the_original_and_never_empties_a_file(
    tmp_path, monkeypatch
):
    """The third move fails and so does the first restore. No file may be
    left empty: the unrestored file keeps the new text, its original is kept
    in a backup named in the error, and the other file is restored."""
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_text() for path in [yoy, *gap_dir.iterdir()]}
    real_replace = os.replace
    calls = []

    def failing_replace(source, target):
        calls.append(target)
        if len(calls) in (3, 4):
            raise OSError("I/O error")
        real_replace(source, target)

    monkeypatch.setattr(import_obr_forecasts.os, "replace", failing_replace)
    with pytest.raises(OSError, match="original text is kept in") as error:
        run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy))

    unrestored = Path(calls[3])
    backup = unrestored.with_name(f".{unrestored.name}.backup")
    assert str(backup) in str(error.value)
    assert backup.read_text() == before[unrestored]
    for path, original in before.items():
        assert path.read_text(), path
        if path not in (unrestored, Path(calls[2])):
            assert path.read_text() == original, path
    assert list(tmp_path.rglob("*.staged")) == []


# Receipts growth series: stamp_duty_land_tax and business_rates under obr,
# which link their first year to the previous EFO's outturn, and under
# per_capita the gambling_duty_bases, which grow a duty's base per head from
# HMRC's outturn, and the clearance series, which link their first year as
# receipts do.

RECEIPTS_SPECS = tuple(
    spec
    for spec in RECEIPTS_SERIES_SPECS
    if spec.outturn is None and not isinstance(spec, ClearanceSeriesSpec)
)
RECEIPTS_PATHS = {spec.path[-1]: spec.path for spec in RECEIPTS_SPECS}
GAMBLING_PATHS = {
    spec.path[-1]: spec.path
    for spec in RECEIPTS_SERIES_SPECS
    if spec.outturn is not None
}
CLEARANCE_PATHS = {spec.path[-1]: spec.path for spec in CLEARANCE_SERIES_SPECS}
ALL_RECEIPTS_PATHS = {**RECEIPTS_PATHS, **GAMBLING_PATHS, **CLEARANCE_PATHS}


def _series(tree, path):
    node = tree["obr"]
    for key in path:
        node = node[key]
    return node


def _values(content, path):
    return {
        instant.year: value
        for instant, value in _series(yaml.safe_load(content), path)["values"].items()
    }


def _in_effect(values, year):
    return values[max(y for y in values if y <= year)]


def render(content=YOY_GROWTH_FIXTURE, current=None, previous=None, **releases):
    growth = compute_receipts_growth(
        current or make_receipts_xlsx(), previous or make_previous_receipts_xlsx()
    )
    return render_receipts_growth_yaml(
        content,
        growth,
        releases.get("release", ("March", 2026)),
        releases.get("previous_release", ("March", 2025)),
    )


def test_receipts_lines_are_found_by_title_and_label_not_table_number():
    current = read_workbook_sheets(make_receipts_xlsx())
    previous = read_workbook_sheets(make_previous_receipts_xlsx())
    tables = {
        spec.path: (
            find_receipts_line(current, spec),
            find_receipts_line(previous, spec),
        )
        for spec in RECEIPTS_SPECS
    }

    great_britain, great_britain_before = tables[RECEIPTS_PATHS["great_britain"]]
    # Current receipts on a cash basis move from 3.9 to 3.8; the accrued
    # table's own "Business rates" row is ignored.
    assert (great_britain.table, great_britain_before.table) == ("3.8", "3.9")
    assert great_britain.levels == {2024: 30.0, 2025: 31.5, 2026: 33.075}
    northern_ireland, northern_ireland_before = tables[
        RECEIPTS_PATHS["northern_ireland"]
    ]
    assert northern_ireland.label == "Northern Ireland business rates"
    assert northern_ireland_before.label == "Northern Ireland Business Rates"
    assert northern_ireland_before.levels[2023] == 0.39
    for line, line_before in tables.values():
        assert line.outturn_years == {2024}
        assert line_before.outturn_years == {2023}


def test_receipts_growth_is_the_ratio_of_published_levels():
    growth = compute_receipts_growth(
        make_receipts_xlsx(), make_previous_receipts_xlsx()
    )
    # The first year is this EFO's outturn over the previous EFO's outturn,
    # e.g. residential 10.0 / 8.0; later years are this EFO's own ratios.
    assert {
        path[-1]: series.values
        for path, series in growth.items()
        if path in RECEIPTS_PATHS.values()
    } == {
        "residential": {2024: 0.25, 2025: 0.1, 2026: 0.1},
        "non_residential": {2024: 0.25, 2025: 0.25, 2026: -0.1},
        "great_britain": {2024: 0.034483, 2025: 0.05, 2026: 0.05},
        "northern_ireland": {2024: 0.025641, 2025: 0.025, 2026: 0.02},
    }


def test_the_previous_efo_must_publish_outturn_for_the_base_year():
    # An EFO whose first outturn year is 2022-23 has 2023-24 as a forecast.
    two_years_back = make_previous_receipts_xlsx(first_year=2022)
    with pytest.raises(ValueError, match="no 2023-24 outturn"):
        compute_receipts_growth(make_receipts_xlsx(), two_years_back)
    # An EFO from the same outturn year has no 2023-24 at all.
    with pytest.raises(ValueError, match="no 2023-24 outturn"):
        compute_receipts_growth(make_receipts_xlsx(), make_receipts_xlsx())


def test_the_first_year_must_be_outturn():
    no_outturn = make_receipts_xlsx(outturn_years=0)
    with pytest.raises(
        ValueError,
        match="residential: 2024-25, the first year in Table 3.7, is not outturn",
    ):
        compute_receipts_growth(no_outturn, make_previous_receipts_xlsx())


@pytest.mark.parametrize(
    "sdlt_rows, message",
    [
        ([("SDLT from non-residential property", (4.0, 5.0, 4.5))], "found none"),
        (
            [
                ("SDLT from residential property", (10.0, 11.0, 12.1)),
                ("SDLT from residential property", (10.0, 11.0, 12.1)),
                ("SDLT from non-residential property", (4.0, 5.0, 4.5)),
            ],
            "found sheet 3.7, sheet 3.7",
        ),
    ],
)
def test_each_receipts_line_must_appear_exactly_once(sdlt_rows, message):
    with pytest.raises(ValueError, match=message):
        compute_receipts_growth(
            make_receipts_xlsx(sdlt_rows=sdlt_rows), make_previous_receipts_xlsx()
        )


def test_receipts_growth_rejects_a_missing_or_non_positive_level():
    missing = make_receipts_xlsx(
        sdlt_rows=[
            ("SDLT from residential property", (10.0, 11.0)),
            ("SDLT from non-residential property", (4.0, 5.0, 4.5)),
        ]
    )
    with pytest.raises(ValueError, match="no numeric 2026-27 .* value: None"):
        compute_receipts_growth(missing, make_previous_receipts_xlsx())
    zero = make_receipts_xlsx(
        sdlt_rows=[
            ("SDLT from residential property", (10.0, 0.0, 12.1)),
            ("SDLT from non-residential property", (4.0, 5.0, 4.5)),
        ]
    )
    with pytest.raises(ValueError, match="2025-26 receipts of 0.0 are not positive"):
        compute_receipts_growth(zero, make_previous_receipts_xlsx())


@pytest.mark.parametrize("last", [0.0, -1.0])
def test_a_last_level_at_or_below_zero_is_refused(last):
    # Growth of -100% or less would zero (or flip) the index from then on.
    levels = make_receipts_xlsx(
        sdlt_rows=[
            ("SDLT from residential property", (10.0, 11.0, last)),
            ("SDLT from non-residential property", (4.0, 5.0, 4.5)),
        ]
    )
    with pytest.raises(
        ValueError, match=f"2026-27 receipts of {last} are not positive"
    ):
        compute_receipts_growth(levels, make_previous_receipts_xlsx())


def test_a_tail_that_rounds_the_index_to_zero_is_refused():
    # The forecast keeps the index above zero; the average_earnings tail
    # takes it there, after the forecast's own check has run.
    levels = make_receipts_xlsx(
        sdlt_rows=[
            ("SDLT from residential property", (1.0, 1.0, 0.00005)),
            ("SDLT from non-residential property", (4.0, 5.0, 4.5)),
        ]
    )
    falling = FLAT_SERIES_FIXTURE.format(key="average_earnings").replace(
        "0.0200", "-0.5100"
    )
    content = YOY_GROWTH_FIXTURE.replace(
        FLAT_SERIES_FIXTURE.format(key="average_earnings"), falling
    )
    assert content != YOY_GROWTH_FIXTURE
    render(current=levels)
    with pytest.raises(ValueError, match="stamp_duty_land_tax.residential: the index"):
        render(content, current=levels)


def test_the_index_check_reaches_the_end_of_the_growth_file():
    # A fall from 2035 takes the index to zero at five decimals in 2044.
    with pytest.raises(ValueError, match="in 2044"):
        import_obr_forecasts.check_index_stays_positive(
            ("example",),
            {
                date(2024, 1, 1): 0.0,
                date(2035, 1, 1): -0.75,
                date(2074, 1, 1): 0.0,
            },
        )


def test_the_index_check_reads_the_value_in_force_each_january():
    # A value dated mid-year applies from the next January, so it must not
    # replace that year's January value.
    with pytest.raises(ValueError, match="in 2023"):
        import_obr_forecasts.check_index_stays_positive(
            ("example",),
            {
                date(2022, 1, 1): 0.0,
                date(2023, 1, 1): -1.0,
                date(2023, 7, 1): 0.0,
            },
        )


def test_receipts_labels_lose_footnote_markers_only():
    line = find_receipts_line(
        read_workbook_sheets(
            make_receipts_xlsx(
                sdlt_rows=[
                    ("SDLT from residential property2", (10.0, 11.0, 12.1)),
                    ("SDLT from non-residential property", (4.0, 5.0, 4.5)),
                ]
            )
        ),
        RECEIPTS_SERIES_SPECS[0],
    )
    assert line.label == "SDLT from residential property"


def test_a_non_numeric_level_is_refused():
    text = make_receipts_xlsx(
        sdlt_rows=[
            ("SDLT from residential property", (10.0, "[x]", 12.1)),
            ("SDLT from non-residential property", (4.0, 5.0, 4.5)),
        ]
    )
    with pytest.raises(ValueError, match="no numeric 2025-26 .* value: '\\[x\\]'"):
        compute_receipts_growth(text, make_previous_receipts_xlsx())


CASH_TITLE = "3.8 Current receipts (on a cash basis)"
GREAT_BRITAIN = next(
    spec for spec in RECEIPTS_SERIES_SPECS if spec.path[-1] == "great_britain"
)


def cash_table_rows(*, markers=None, years=None, label="Business rates"):
    """Rows of a cash-basis receipts table as read_workbook_sheets returns
    them: title, markers, fiscal years, then one line."""
    return [
        {"B": CASH_TITLE},
        {"D": "£ billion"},
        *(markers or [{"D": "Outturn", "E": "Forecast"}]),
        years or {"D": "2024-25", "E": "2025-26", "F": "2026-27"},
        {"B": label, "D": "30", "E": "31.5", "F": "33.075"},
    ]


def test_a_line_is_read_only_from_its_own_table():
    # A cash-basis table without the line, then an accrued-basis table with
    # one, on the same sheet: the accrued line must not stand in for it.
    rows = [
        {"B": CASH_TITLE},
        {"D": "Outturn", "E": "Forecast"},
        {"D": "2024-25", "E": "2025-26", "F": "2026-27"},
        {"B": "Council tax", "D": "46", "E": "47", "F": "48"},
        {"B": "3.5 Current receipts (on an accrued basis)"},
        {"D": "Outturn", "E": "Forecast"},
        {"D": "2024-25", "E": "2025-26", "F": "2026-27"},
        {"B": "Business rates", "D": "99", "E": "100", "F": "101"},
    ]
    with pytest.raises(ValueError, match="found none"):
        find_receipts_line({"3.8": rows}, GREAT_BRITAIN)


def test_a_table_title_below_publication_notes_is_found():
    rows = [
        {"A": "Publication note"},
        {"A": "Another note"},
        {"A": "Back to contents"},
        *cash_table_rows(),
    ]
    line = find_receipts_line({"3.8": rows}, GREAT_BRITAIN)
    assert (line.table, line.levels) == ("3.8", {2024: 30, 2025: 31.5, 2026: 33.075})


def test_outturn_and_forecast_markers_may_sit_on_separate_rows():
    rows = cash_table_rows(markers=[{"E": "Forecast"}, {"D": "Outturn"}])
    line = find_receipts_line({"3.8": rows}, GREAT_BRITAIN)
    assert line.outturn_years == {2024}


def test_a_marker_in_two_columns_is_refused():
    rows = cash_table_rows(
        markers=[{"D": "Outturn", "E": "Forecast"}, {"E": "Outturn"}]
    )
    with pytest.raises(ValueError, match='marks "Outturn" in two different columns'):
        find_receipts_line({"3.8": rows}, GREAT_BRITAIN)


def test_a_fiscal_year_heading_two_columns_is_refused():
    rows = cash_table_rows(years={"D": "2024-25", "E": "2025-26", "F": "2025-26"})
    with pytest.raises(ValueError, match="heads more than one column 2025-26"):
        find_receipts_line({"3.8": rows}, GREAT_BRITAIN)


def test_render_rewrites_values_and_references():
    rendered = render()
    start = rendered.index("    residential:")
    end = rendered.index("    non_residential:")
    assert rendered[start:end] == (
        """    residential:
      description: residential receipts growth.
      values:
        # Outturn (2023-24 over 2022-23), from an older EFO
        2023-01-01: 0.0500
        # Outturn (2024-25 over 2023-24) from OBR EFO March 2026 over March 2025, receipts Table 3.7 "SDLT from residential property"
        2024-01-01: 0.2500
        # Forecast (2025-2026) from OBR EFO March 2026, receipts Table 3.7
        2025-01-01: 0.1000
        2026-01-01: 0.1000
        # Beyond the OBR forecast: the average_earnings long-run path above
        2027-01-01: 0.0000
        2031-01-01: 0.0200
      metadata:
        unit: /1
        label: residential receipts growth
        reference:
          - title: OBR EFO March 2026 (detailed forecast tables, receipts, Table 3.7)
            href: https://obr.uk/efo/economic-and-fiscal-outlook-march-2026/
          - title: OBR EFO March 2025 (detailed forecast tables, receipts, Table 3.7; 2023-24 outturn)
            href: https://obr.uk/efo/economic-and-fiscal-outlook-march-2025/
"""
    )
    assert (
        "# Outturn (2024-25 over 2023-24) from OBR EFO March 2026 over March 2025, "
        'receipts Table 3.8 (March 2025: Table 3.9) "Business rates"'
    ) in rendered
    assert "receipts, Table 3.9; 2023-24 outturn" in rendered


def test_render_changes_only_the_receipts_values_and_references():
    rendered = render()
    before, after = yaml.safe_load(YOY_GROWTH_FIXTURE), yaml.safe_load(rendered)
    for tree in (before, after):
        for path in ALL_RECEIPTS_PATHS.values():
            del _series(tree, path)["values"]
            del _series(tree, path)["metadata"]["reference"]
    assert after == before
    # Text outside the series' values and reference blocks is untouched.
    assert rendered.startswith(
        YOY_GROWTH_FIXTURE[: YOY_GROWTH_FIXTURE.index("    residential:")]
    )
    tail = YOY_GROWTH_FIXTURE[YOY_GROWTH_FIXTURE.index("\n  consumer_price_index:") :]
    assert rendered.endswith(tail)
    assert (
        "# Receipts growth; this comment and the blank lines around it stay."
        in rendered
    )


@pytest.mark.parametrize("indent", [0, 2, 4, 6, 8])
def test_a_comment_at_any_indent_ends_no_yaml_block(indent):
    comment = " " * indent + "# A comment before the values"
    anchor = "    residential:\n      description: residential receipts growth.\n"
    assert YOY_GROWTH_FIXTURE.count(anchor) == 1
    content = YOY_GROWTH_FIXTURE.replace(anchor, anchor + comment + "\n")
    assert yaml.safe_load(content) == yaml.safe_load(YOY_GROWTH_FIXTURE)

    rendered = render(content)

    assert anchor + comment + "\n      values:\n" in rendered
    assert rendered.replace(comment + "\n", "", 1) == render()


def test_render_is_idempotent():
    once = render()
    assert render(once) == once


def test_a_later_efo_keeps_the_years_before_its_outturn_year():
    """The next EFO's first year is 2025: 2024 keeps its value and comment,
    so each index keeps its base year."""
    march_2026 = render()
    march_2027 = render(
        march_2026,
        current=make_receipts_xlsx(
            release="March 2027",
            first_year=2025,
            levels={key: (11.0, 12.1, 13.31) for key in RECEIPTS_LEVELS},
        ),
        previous=make_receipts_xlsx(),
        release=("March", 2027),
        previous_release=("March", 2026),
    )
    path = RECEIPTS_PATHS["residential"]
    assert _values(march_2027, path) == {
        2023: 0.05,
        2024: 0.25,
        # 2025-26 outturn (11.0) over 2024-25 outturn in March 2026 (10.0).
        2025: 0.1,
        2026: 0.1,
        2027: 0.1,
        2028: 0.0,
        2031: 0.02,
    }
    assert (
        "# Outturn (2024-25 over 2023-24) from OBR EFO March 2026 over March 2025, "
        'receipts Table 3.7 "SDLT from residential property"\n'
        "        2024-01-01: 0.2500\n"
        "        # Outturn (2025-26 over 2024-25) from OBR EFO March 2027 over March 2026"
    ) in march_2027
    assert "March 2025 (detailed" not in march_2027


def test_later_outturn_years_get_their_own_comment():
    rendered = render(current=make_receipts_xlsx(outturn_years=2))
    assert (
        "# Outturn (2025) from OBR EFO March 2026, receipts Table 3.7\n"
        "        2025-01-01: 0.1000\n"
        "        # Forecast (2026) from OBR EFO March 2026, receipts Table 3.7\n"
    ) in rendered


def test_average_earnings_path_lists_each_change_after_the_forecast():
    content = """obr:
  average_earnings:
    values:
      2029-01-01: 0.022
      2030-01-01: 0.024
      2031-01-01: 0.0332
      2032-01-01: 0.0371
      2036-01-01: 0.0383
      2037-01-01: 0.0383
      2073-01-01: 0.0383
"""
    assert average_earnings_path(content, 2030) == {
        2031: 0.0332,
        2032: 0.0371,
        2036: 0.0383,
    }
    # Starting between entries takes the value then in effect.
    assert average_earnings_path(content, 2033) == {2034: 0.0371, 2036: 0.0383}
    with pytest.raises(ValueError, match="no value in effect in 2028"):
        average_earnings_path(content, 2027)


@pytest.mark.parametrize(
    "value, text",
    [
        (0.0383, "0.0383"),
        (0.038, "0.0380"),
        (0.1302, "0.1302"),
        (0.06083, "0.06083"),
        (0.211202, "0.211202"),
        (-0.1, "-0.1000"),
        (1e-05, "0.00001"),
        (-0.0, "0.0000"),
    ],
)
def test_growth_is_written_in_fixed_point(value, text):
    assert format_growth(value) == text


@settings(max_examples=300, deadline=None, derandomize=True)
@given(st.floats(min_value=-1, max_value=100, allow_nan=False))
def test_written_growth_reads_back_exactly(value):
    text = format_growth(value)
    assert "e" not in text.lower()
    assert len(text.partition(".")[2]) >= 4
    assert yaml.safe_load(f"x: {text}")["x"] == value


def test_read_calendar_values_includes_nested_series(tmp_path):
    path = tmp_path / "yoy_growth.yaml"
    path.write_text(YOY_GROWTH_FIXTURE)
    values = read_calendar_values(path)
    assert values["stamp_duty_land_tax.residential"] == {
        2023: 0.05,
        2024: 0.01,
        2025: 0.01,
        2031: 0.02,
    }
    assert set(values) == set(SERIES_KEYS) | {"national_living_wage"} | {
        ".".join(path) for path in ALL_RECEIPTS_PATHS.values()
    }


LEVELS = st.floats(min_value=0.01, max_value=1_000, allow_nan=False)


@settings(max_examples=40, deadline=None, derandomize=True)
@given(
    years=st.integers(2, 8),
    data=st.data(),
)
def test_rendered_growth_compounds_the_published_levels(years, data):
    """For any published levels: every year from the outturn year is the
    six-decimal ratio of consecutive levels, every later year equals
    average_earnings, years before the outturn year are kept, and a second
    run changes nothing."""
    levels = {
        key: tuple(data.draw(st.lists(LEVELS, min_size=years, max_size=years)))
        for key in RECEIPTS_LEVELS
    }
    base = {key: (data.draw(LEVELS),) for key in RECEIPTS_LEVELS}
    current = make_receipts_xlsx(levels=levels)
    previous = make_previous_receipts_xlsx(levels=base)
    rendered = render(current=current, previous=previous)

    average_earnings = _values(rendered, ("average_earnings",))
    last = 2024 + years - 1
    for key, path in RECEIPTS_PATHS.items():
        values = _values(rendered, path)
        published = {
            2023: base[key][0],
            **dict(zip(range(2024, last + 1), levels[key])),
        }
        for year in range(2024, last + 1):
            expected = round(published[year] / published[year - 1] - 1, 6)
            assert values[year] == expected
        for year in range(last + 1, 2050):
            assert _in_effect(values, year) == _in_effect(average_earnings, year)
        assert values[2023] == 0.05
    assert render(rendered, current=current, previous=previous) == rendered


# Published OBR receipts levels as the workbooks hold them (£bn): the October
# 2026 EFO from 2025-26 and the March 2026 EFO from 2024-25.
OCTOBER_2026_RECEIPTS = {
    "residential": ("11.55444496305409", "11.598497804863152", "12.81121827423391", "14.275385542155488", "15.523034837312446", "16.708206755202507", "17.97120998332108"),
    "non_residential": ("3.6048001541859174", "3.4392848579522055", "4.060008995487192", "4.6692547224804075", "4.8746831796154595", "5.306606478148783", "5.725680069577546"),
    "great_britain": ("33.929814327646056", "35.43608032863263", "37.21735218338801", "38.66510919685915", "41.462982206056644", "42.42035811098974", "43.447399285510656"),
    "northern_ireland": ("0.3955394050104385", "0.40595301023058955", "0.414556055466312", "0.4226801104356366", "0.43095512116333085", "0.4394491849889923", "0.44783993918412923"),
}  # fmt: skip
# The October 2026 EFO's betting and gaming duties (£bn, Table 4.10) from
# 2026-27, which publishes forecasts only.
OCTOBER_2026_GAMBLING = {
    "remote_gaming": ("2.7520296250837784", "2.7812750734699425", "2.8416867878041874", "2.9053716896455919", "2.9446821891345443", "2.963204761653297"),
    "lottery": ("0.83052038459597621", "0.84965566898040046", "0.87574553838772884", "0.90350845044750805", "0.92958587301870155", "0.95685079671453654"),
    "general_betting": ("0.65560522982822456", "0.87744453968275893", "0.91694664204685206", "0.94862995017184315", "0.97646741817020943", "1.0041740187990271"),
    "machine_games": ("0.67707068705786499", "0.82692873727074745", "0.85695449075649544", "0.86524127517297356", "0.87550370868921701", "0.89631020781238802"),
    "gaming": ("0.17422987982556123", "0.18488058456996015", "0.18523427331264838", "0.18548069649974164", "0.18650974968911124", "0.18568125218312026"),
    "bingo": ("1.8867652000000002E-4", "0", "0", "0", "0", "0"),
    "pool_betting": ("2.8288821260900035E-3", "2.6802893699237468E-3", "2.85842704577818E-3", "2.8371447589557743E-3", "2.9959073747097458E-3", "3.1258296515431082E-3"),
}  # fmt: skip
MARCH_2026_RECEIPTS = {
    "residential": ("10.379999999999999", "11.731471524432562", "13.428906667032589", "14.984943814530874", "16.673948133476184", "17.964513468126285", "19.057301113969185"),
    "non_residential": ("3.5049999999999999", "3.6750451743530199", "4.72127759316189", "5.3288288104799904", "5.9009139798817092", "6.5330695355310402", "7.1046581772762902"),
    "great_britain": ("32.376814327646052", "34.051963932489258", "37.413586572144581", "38.240930947824609", "39.111850954748434", "42.419067764546902", "42.463193622519263"),
    "northern_ireland": ("0.38233350730688931", "0.39471664406441903", "0.40263364127921164", "0.41045270712298504", "0.41810894612429189", "0.42590403232705243", "0.43449009714292341"),
}  # fmt: skip
# Clearances as the OBR publishes them in the workbooks, from each EFO's outturn
# year: October 2026 Tables 4.11 (rows 5, 8 and 9) and 4.12 (rows 5 to 7)
# from 2025-26, and March 2026 Tables 3.11 and 3.12 from 2024-25.
OCTOBER_2026_CLEARANCES = {
    "cigarettes": ("12224.568453264392", "10962.756413840059", "9853.5452739735829", "9042.8621730867635", "8222.5673694138313", "7677.1786518547042", "7165.065963684312"),
    "hand_rolling_tobacco": ("3338.0207129187247", "3112.6781722236924", "2886.8250342433803", "2649.2381871262742", "2482.242556381048", "2384.6513795861088", "2273.4315215751089"),
    "other_tobacco_products": ("601.72119516629675", "570.78371235846851", "547.48868265410397", "502.43014658034485", "478.01479115950667", "460.50663098211788", "434.81308397816122"),
    "beer_and_cider": ("2108.7303043893562", "2069.8474469367434", "2027.3458030333193", "2012.6406194934405", "2001.8700847628832", "1982.9201100206114", "1962.5485885566063"),
    "wine": ("1569.041217813324", "1567.7826624097067", "1540.2033043369458", "1530.2485351419407", "1520.7475110216285", "1505.5439058920508", "1491.4031570887553"),
    "spirits": ("1272.4562775587838", "1262.3692523269856", "1241.1318815407608", "1235.8250379612948", "1230.5012764962146", "1218.4826638265554", "1209.5688671337984"),
}  # fmt: skip
MARCH_2026_CLEARANCES = {
    "cigarettes": ("13578.199084269218", "12254.443899171421", "10935.71615536125", "9796.6640404179016", "8866.6130178015883", "7995.729597841897", "7564.6566739628925"),
    "hand_rolling_tobacco": ("4028.4786869103718", "3526.3857151341385", "3293.6576388022659", "2892.1697163272493", "2753.8285838812085", "2585.2813720012768", "2487.166773432516"),
    "other_tobacco_products": ("696.58878604045401", "669.27631225428354", "677.85087256392069", "583.39376884631531", "632.00622388116062", "635.62283867654082", "648.80354856597478"),
    "beer_and_cider": ("2168.2921615793966", "2083.3332688432952", "2047.9991564911497", "2055.0663286925724", "2069.6074004097741", "2085.2376704507528", "2101.0702511760765"),
    "wine": ("1619.9398031719702", "1534.8113403538073", "1521.0993234521127", "1529.4264001780152", "1542.2932290667245", "1555.708517982323", "1569.3328887285095"),
    "spirits": ("1289.5543778979199", "1239.4917691306655", "1236.8062704924209", "1240.0908662025893", "1247.2437066467319", "1254.8362045261438", "1262.8339376703782"),
}  # fmt: skip


def test_october_2026_tables_reproduce_the_committed_series():
    """yoy_growth.yaml holds, byte for byte, what the importer writes from the
    October 2026 receipts tables (Tables 4.7, 4.8, 4.2, 4.10, 4.11 and 4.12)
    and the March 2026 ones (3.7, 3.8, 3.2, 3.11 and 3.12): rerunning it on
    the committed file changes nothing."""
    committed = get_yoy_growth_path().read_text()
    rendered = render(
        committed,
        current=make_receipts_xlsx(
            release="October 2026",
            first_year=2025,
            levels=OCTOBER_2026_RECEIPTS,
            cash_table="4.8",
            chapter=4,
            gambling_levels=OCTOBER_2026_GAMBLING,
            clearance_levels=OCTOBER_2026_CLEARANCES,
        ),
        previous=make_previous_receipts_xlsx(
            release="March 2026",
            first_year=2024,
            levels=MARCH_2026_RECEIPTS,
            cash_table="3.8",
            northern_ireland_label="Northern Ireland business rates",
            clearance_levels=MARCH_2026_CLEARANCES,
        ),
        release=("October", 2026),
        previous_release=("March", 2026),
    )
    assert rendered == committed


REAL_RECEIPTS_DIR = Path(__file__).parent / "fixtures" / "obr_receipts"
REAL_RECEIPTS = {
    year: (REAL_RECEIPTS_DIR / f"obr_efo_march_{year}_receipts.xlsx").read_bytes()
    for year in (2025, 2026)
}
REAL_OCTOBER_2026_RECEIPTS = (
    REAL_RECEIPTS_DIR / "obr_efo_october_2026_receipts.xlsx"
).read_bytes()
COMMITTED_RELEASES = {"release": ("October", 2026), "previous_release": ("March", 2026)}
XLSX_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XLSX_NS = {"m": XLSX_MAIN}
XML_NAMESPACE = "http://www.w3.org/XML/1998/namespace"


def mutate_real_receipts(workbook, table, unit, scale=1):
    """Change the real table's unit cell and scale its selected receipts rows.

    Keep all other archive entries, including the shared strings, unchanged.
    """
    output = BytesIO()
    with ZipFile(BytesIO(workbook)) as source, ZipFile(output, "w") as dest:
        path = _sheet_paths(source)[table]
        strings = [
            "".join(node.itertext())
            for node in ET.fromstring(source.read("xl/sharedStrings.xml"))
        ]
        sheet = ET.fromstring(source.read(path))
        first_column = "D" if table in ("3.8", "3.9", "4.8") else "C"
        cell = sheet.find(f"m:sheetData/m:row/m:c[@r='{first_column}3']", XLSX_NS)
        cell.clear()
        cell.attrib.update(r=f"{first_column}3", t="inlineStr")
        ET.SubElement(
            ET.SubElement(cell, f"{{{XLSX_MAIN}}}is"), f"{{{XLSX_MAIN}}}t"
        ).text = unit
        labels = {spec.row for spec in RECEIPTS_SERIES_SPECS}
        for row in sheet.findall("m:sheetData/m:row", XLSX_NS):
            label = row.find("m:c[@t='s']/m:v", XLSX_NS)
            if label is None or strings[int(label.text)].lower() not in labels:
                continue
            for number in row.findall("m:c", XLSX_NS):
                value = number.find("m:v", XLSX_NS)
                if value is not None and number.attrib.get("t") != "s":
                    value.text = repr(float(value.text) * scale)
        for entry in source.infolist():
            dest.writestr(
                entry,
                ET.tostring(sheet) if entry.filename == path else source.read(entry),
            )
    return output.getvalue()


def test_real_receipts_workbooks_reproduce_committed_yaml_byte_for_byte():
    committed = get_yoy_growth_path().read_bytes()
    rendered = render(
        committed.decode(),
        current=REAL_OCTOBER_2026_RECEIPTS,
        previous=REAL_RECEIPTS[2026],
        **COMMITTED_RELEASES,
    )
    assert rendered.encode() == committed


def test_october_2026_cash_receipts_cite_the_sheet_not_the_misprinted_title():
    # The October 2026 workbook titles sheet 4.8 "43.8 Current receipts (on a
    # cash basis)"; its contents sheet and sheet name say 4.8.
    growth = compute_receipts_growth(REAL_OCTOBER_2026_RECEIPTS, REAL_RECEIPTS[2026])
    assert growth[("business_rates", "great_britain")].line.table == "4.8"


@pytest.mark.parametrize(
    "year, tables", [(2026, ("3.2", "3.7", "3.8")), (2025, ("3.2", "3.7", "3.9"))]
)
@pytest.mark.parametrize(
    "unit, scale",
    [
        ("£ million", 1000),
        ("£m", 1000),
        ("% of GDP", 1),
        ("£ billion (real terms)", 1),
        ("£ billion per cent", 1),
        ("€ billion", 1),
        ("", 1),
    ],
)
def test_real_receipts_units_are_refused_before_any_write(
    tmp_path, year, tables, unit, scale
):
    for table in tables:
        yoy, gap_dir = write_tree(tmp_path / table)
        before = {path: path.read_bytes() for path in [yoy, *gap_dir.iterdir()]}
        receipts = dict(REAL_RECEIPTS)
        receipts[year] = mutate_real_receipts(receipts[year], table, unit, scale)
        with pytest.raises(ValueError, match=rf"Table {table} .*receipts unit"):
            run_main(
                tmp_path,
                make_test_xlsx(),
                "--yaml-path",
                str(yoy),
                receipts=receipts[2026],
                previous_receipts=receipts[2025],
            )
        assert {path: path.read_bytes() for path in before} == before
        assert not list(yoy.parent.rglob("*.staged"))


SUPPORTED_BILLION_LABELS = (
    "£ billion",
    "£bn",
    "£ bn",
    "  £ BILLION  ",
    "£\u00a0billion",
)


@pytest.mark.parametrize("unit", SUPPORTED_BILLION_LABELS)
def test_explicit_billion_unit_aliases_preserve_the_real_workbook_output(unit):
    assert (
        render(
            get_yoy_growth_path().read_text(),
            current=mutate_real_receipts(REAL_OCTOBER_2026_RECEIPTS, "4.8", unit),
            previous=mutate_real_receipts(REAL_RECEIPTS[2026], "3.8", unit),
            **COMMITTED_RELEASES,
        ).encode()
        == get_yoy_growth_path().read_bytes()
    )


@pytest.mark.parametrize(
    "declarations",
    [[], [{"D": "£ billion"}, {"D": "£ million"}], [{"D": "£ billion", "E": "% GDP"}]],
)
def test_receipts_units_must_be_unambiguous_and_belong_to_the_selected_table(
    declarations,
):
    rows = cash_table_rows()
    rows[1:2] = declarations
    # A valid unit in another table must not supply a missing cash-table unit.
    rows += [{"B": "3.5 Current receipts (on an accrued basis)"}, {"D": "£ billion"}]
    with pytest.raises(ValueError, match="receipts unit"):
        find_receipts_line({"3.8": rows}, GREAT_BRITAIN)


@settings(max_examples=50, deadline=None, derandomize=True)
@given(
    current_unit=st.one_of(
        st.sampled_from(SUPPORTED_BILLION_LABELS),
        st.sampled_from(
            ("£m", "£ million", "£ billion per cent", "% GDP", "USD billion", "")
        ),
        st.text(
            alphabet="£€$%abcdefghijklmnopqrstuvwxyz ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789./()-_",
            max_size=30,
        ),
    ),
    previous_unit=st.sampled_from((*SUPPORTED_BILLION_LABELS, "£m", "€ billion", "")),
    scale=st.floats(
        min_value=0.001, max_value=1000, allow_nan=False, allow_infinity=False
    ),
)
def test_real_receipts_unit_labels_and_scale_factors(
    current_unit, previous_unit, scale
):
    """A common scale cannot change ratios; unsupported declarations always fail."""
    current = mutate_real_receipts(REAL_RECEIPTS[2026], "3.8", current_unit, scale)
    previous = mutate_real_receipts(REAL_RECEIPTS[2025], "3.9", previous_unit, scale)
    supported = {"£ billion", "£bn", "£ bn"}
    if any(
        " ".join(unit.lower().split()) not in supported
        for unit in (current_unit, previous_unit)
    ):
        with pytest.raises(ValueError, match="receipts unit"):
            compute_receipts_growth(current, previous)
    else:
        expected = compute_receipts_growth(REAL_RECEIPTS[2026], REAL_RECEIPTS[2025])
        actual = compute_receipts_growth(current, previous)
        assert {path: series.values for path, series in actual.items()} == {
            path: series.values for path, series in expected.items()
        }


def test_next_release_real_receipts_refuse_a_thousandfold_unit_change():
    """The review's next-EFO attack must never turn zero growth into 999."""
    output = BytesIO()
    with ZipFile(BytesIO(REAL_RECEIPTS[2026])) as source, ZipFile(output, "w") as dest:
        # Shift only the release and year labels in the original shared strings,
        # retaining every numeric cell and the worksheets' original layout.
        path = "xl/sharedStrings.xml"
        strings = ET.fromstring(source.read(path))
        for text in strings.iter(f"{{{XLSX_MAIN}}}t"):
            if text.text and import_obr_forecasts.FISCAL_YEAR_RE.fullmatch(text.text):
                text.text = import_obr_forecasts.fiscal_year_label(
                    int(text.text[:4]) + 1
                )
            elif text.text:
                text.text = text.text.replace("March 2026", "March 2027")
        for entry in source.infolist():
            dest.writestr(
                entry,
                ET.tostring(strings) if entry.filename == path else source.read(entry),
            )
    advanced = output.getvalue()
    assert infer_workbook_release(advanced) == ("March", 2027)
    control = compute_receipts_growth(advanced, REAL_RECEIPTS[2026])
    assert control[RECEIPTS_PATHS["great_britain"]].values[2025] == 0.0
    attacked = mutate_real_receipts(advanced, "3.8", "£m", 1000)
    with pytest.raises(ValueError, match="receipts unit"):
        compute_receipts_growth(attacked, REAL_RECEIPTS[2026])


def test_workbook_release_comes_from_the_contents_sheet():
    assert infer_workbook_release(make_receipts_xlsx()) == ("March", 2026)
    assert infer_workbook_release(make_receipts_xlsx(release=None)) is None
    assert infer_workbook_release(make_test_xlsx()) is None


def test_main_updates_receipts_growth_from_the_new_average_earnings(tmp_path):
    yoy, _ = write_tree(tmp_path)
    assert run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy)) == 0

    content = yoy.read_text()
    assert _values(content, RECEIPTS_PATHS["great_britain"]) == {
        2023: 0.05,
        2024: 0.034483,
        2025: 0.05,
        2026: 0.05,
        # 2026 average earnings as this run writes it, then the long run.
        2027: 0.0333,
        2031: 0.02,
    }
    assert "2026-01-01: 0.0333" in content


def test_main_requires_the_previous_receipts_tables(tmp_path):
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_text() for path in [yoy, *gap_dir.iterdir()]}
    with pytest.raises(ValueError, match="--skip-receipts-growth"):
        run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy), previous=False)
    assert {path: path.read_text() for path in before} == before

    assert (
        run_main(
            tmp_path,
            make_test_xlsx(),
            "--yaml-path",
            str(yoy),
            "--skip-receipts-growth",
            previous=False,
        )
        == 0
    )
    content = yoy.read_text()
    assert "2026-01-01: 0.0248" in content
    for path in ALL_RECEIPTS_PATHS.values():
        assert _values(content, path) == _values(YOY_GROWTH_FIXTURE, path)


def test_main_dry_run_without_previous_receipts_only_warns(tmp_path, capsys):
    yoy, _ = write_tree(tmp_path)
    assert (
        run_main(
            tmp_path,
            make_test_xlsx(),
            "--yaml-path",
            str(yoy),
            "--dry-run",
            previous=False,
        )
        == 0
    )
    assert "Warning: Pass the receipts tables" in capsys.readouterr().out
    assert yoy.read_text() == YOY_GROWTH_FIXTURE


@pytest.mark.parametrize(
    "receipts, previous_receipts, message",
    [
        (
            make_receipts_xlsx(release="November 2025"),
            None,
            "receipts tables are from November 2025 but the economy tables are "
            "from March 2026",
        ),
        (
            None,
            make_previous_receipts_xlsx(release="March 2026"),
            r"previous receipts tables \(March 2026\) must come from an EFO "
            "before March 2026",
        ),
        (
            None,
            make_previous_receipts_xlsx(release=None),
            "Could not tell which EFO the previous receipts tables are from",
        ),
        # No contents sheet and a file name without a release: the growth
        # would otherwise be written from tables of an unknown EFO.
        (
            make_receipts_xlsx(release=None),
            None,
            "Could not tell which EFO the receipts tables are from",
        ),
    ],
    ids=[
        "receipts_from_another_efo",
        "previous_not_earlier",
        "previous_unidentified",
        "receipts_unidentified",
    ],
)
def test_main_refuses_tables_from_the_wrong_efo(
    tmp_path, receipts, previous_receipts, message
):
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_text() for path in [yoy, *gap_dir.iterdir()]}
    with pytest.raises(ValueError, match=message):
        run_main(
            tmp_path,
            make_test_xlsx(),
            "--yaml-path",
            str(yoy),
            receipts=receipts,
            previous_receipts=previous_receipts,
        )
    assert {path: path.read_text() for path in before} == before


def rebuild_workbook(xlsx_bytes, *, drop=(), first=None):
    """The workbook without the ``drop`` sheets, with ``first`` sheets
    (name to sheet XML) in front."""
    with ZipFile(BytesIO(xlsx_bytes)) as archive:
        sheets = {
            name: archive.read(path)
            for name, path in _sheet_paths(archive).items()
            if name not in drop
        }
    return make_workbook({**(first or {}), **sheets})


def economy_with_contents(release):
    return rebuild_workbook(
        make_test_xlsx(),
        first={
            "Contents": make_sheet(
                {
                    2: [
                        make_inline_cell(
                            "B2",
                            f"{release} Economic and fiscal outlook – detailed "
                            "forecast tables: economy",
                        )
                    ]
                }
            )
        },
    )


def test_main_refuses_release_flags_the_economy_tables_contradict(tmp_path):
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_text() for path in [yoy, *gap_dir.iterdir()]}
    # The file is named March 2026 and the flags say March 2026, but the
    # workbook's contents sheet says November 2025.
    with pytest.raises(
        ValueError,
        match="economy tables are from November 2025, not March 2026",
    ):
        run_main(
            tmp_path,
            economy_with_contents("November 2025"),
            "--yaml-path",
            str(yoy),
        )
    assert {path: path.read_text() for path in before} == before


def test_main_takes_the_release_from_the_economy_contents_sheet(tmp_path):
    yoy, _ = write_tree(tmp_path)
    economy = tmp_path / "economy.xlsx"
    economy.write_bytes(economy_with_contents("March 2026"))
    receipts = tmp_path / "receipts.xlsx"
    receipts.write_bytes(make_receipts_xlsx())
    previous = tmp_path / "previous_receipts.xlsx"
    previous.write_bytes(make_previous_receipts_xlsx())
    with synthetic_nlw_model():
        code = main(
            [
                "--file",
                str(economy),
                "--forecast-start-year",
                "2025",
                "--forecast-years",
                "2",
                "--receipts-file",
                str(receipts),
                "--previous-receipts-file",
                str(previous),
                "--yaml-path",
                str(yoy),
            ]
        )
    assert code == 0
    assert "OBR EFO March 2026" in yoy.read_text()


def test_release_is_read_from_a_url_encoded_name():
    url = "https://obr.uk/docs/March%202026%20Economic%20and%20fiscal%20outlook.xlsx"
    assert infer_release(url) == ("March", 2026)


@pytest.mark.parametrize(
    "flags", [["--skip-statutory-gaps"], [], ["--skip-statutory-gaps", "--dry-run"]]
)
def test_a_growth_only_run_does_not_need_september_cpi(tmp_path, flags):
    yoy, _ = write_tree(tmp_path)
    output = tmp_path / "out.yaml"
    # Receipts tables whose September CPI memo (sheet 3.19) is missing.
    no_cpi = rebuild_workbook(make_receipts_xlsx(), drop={"3.19"})
    with pytest.raises(ValueError, match="Could not find September CPI"):
        extract_september_cpi_from_receipts(no_cpi)
    assert (
        run_main(
            tmp_path,
            make_test_xlsx(),
            "--yaml-path",
            str(yoy),
            "--output",
            str(output),
            *flags,
            receipts=no_cpi,
        )
        == 0
    )
    assert yoy.read_text() == YOY_GROWTH_FIXTURE
    if "--dry-run" not in flags:
        assert _values(output.read_text(), RECEIPTS_PATHS["residential"])[2024] == 0.25


def test_a_forecast_year_a_series_lacks_is_named():
    # The fixture's series hold 2024-2026 and 2031, so a forecast reaching
    # 2027 has no entry to replace.
    values = {spec.key: {2025: 0.01, 2026: 0.02, 2027: 0.03} for spec in SERIES_SPECS}
    with pytest.raises(
        ValueError, match=f"{SERIES_SPECS[0].key} has no 2027-01-01 entry"
    ):
        render_yoy_growth_yaml(YOY_GROWTH_FIXTURE, values, "March", 2026, 2025, 3)


def test_gaps_only_refuses_the_previous_receipts_tables(tmp_path):
    yoy, _ = write_tree(tmp_path)
    with pytest.raises(ValueError, match="--gaps-only leaves yoy_growth.yaml alone"):
        run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy), "--gaps-only")


def test_main_writes_receipts_growth_to_the_output_path(tmp_path):
    yoy, _ = write_tree(tmp_path)
    output = tmp_path / "out.yaml"
    assert (
        run_main(
            tmp_path,
            make_test_xlsx(),
            "--yaml-path",
            str(yoy),
            "--output",
            str(output),
            "--skip-statutory-gaps",
        )
        == 0
    )
    assert yoy.read_text() == YOY_GROWTH_FIXTURE
    assert _values(output.read_text(), RECEIPTS_PATHS["residential"])[2024] == 0.25


# Gambling duty bases (#2738): each line's receipts over the rate the model
# charges, after HMRC's outturn.

GAMBLING_SPECS = tuple(spec for spec in RECEIPTS_SERIES_SPECS if spec.outturn)
# HMRC's 2024-25 and 2025-26 receipts, £bn (July 2026 Betting and Gaming
# tables, Table_1_BG_receipts rows 45 and 46).
HMRC_RECEIPTS = {
    "remote_gaming": (1.162539, 1.320966),
    "lottery": (0.931887, 0.980132),
    "general_betting": (0.713858, 0.684502),
    "machine_games": (0.609245, 0.641010),
    "gaming": (0.165397, 0.173902),
    "bingo": (0.025233, 0.026073),
    "pool_betting": (0.008125, 0.003970),
}
# The remote part of the General Betting Duty base, which pays 25% from
# 1 April 2027; the rest pays 15% throughout.
REMOTE_BETTING_SHARE = 2_163_978_657 / (2_471_124_767 + 2_163_978_657 + 123_949_909)
# Machine Games Duty's 2024-25 bands (£): HMRC's liabilities (Table_2_MGD
# row 20, £ thousand) over their rates, 5%, 20% and 25%.
MACHINE_GAMES_BANDS = {
    "lower": (6_921e3 / 0.05, 0.05),
    "standard": (604_748e3 / 0.20, 0.20),
    "higher": (596e3 / 0.25, 0.25),
}
# The Gambling Commission's 2024-25 gaming machine yield, £ million, in
# Category B and in Category C (Industry Statistics, April 2025 to March 2026
# release, sheet 4, K34 and L34).
HIGHER_STAKE_SHARE = 2_289.84969448829 / (2_289.84969448829 + 232.47489298159996)


def machine_games_rate(year, share=HIGHER_STAKE_SHARE):
    """Machine Games Duty's rate on its 2024-25 bands in the OBR's fiscal
    year ``year``: Budget 2026 moves ``share`` of the standard-rate band from
    20% to 25% on 1 April 2027, the first day of 2027-28."""
    total = sum(base for base, _ in MACHINE_GAMES_BANDS.values())
    charged = sum(base * rate for base, rate in MACHINE_GAMES_BANDS.values())
    if year >= 2027:
        charged += MACHINE_GAMES_BANDS["standard"][0] * share * 0.05
    return charged / total


def gambling_growth(**overrides):
    growth = compute_receipts_growth(
        make_receipts_xlsx(**overrides), b"not read", specs=GAMBLING_SPECS
    )
    return {path[-1]: series.values for path, series in growth.items()}


def ratio(new, old):
    return round(new / old - 1, 6)


def test_parameter_values_accepts_a_rate_from_year_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(import_obr_forecasts, "get_repo_root", lambda: tmp_path)
    path = tmp_path / "policyengine_uk/parameters/test_rate.yaml"
    path.parent.mkdir(parents=True)
    path.write_text("values:\n  0000-01-01: 1\n  2025-10-01: 2\n")

    assert import_obr_forecasts.parameter_values("test_rate") == (
        (date.min, 1),
        (date(2025, 10, 1), 2),
    )


def test_gambling_bases_take_out_the_rates_the_model_charges():
    """Synthetic March 2026 tables: growth from HMRC's 2024-25 receipts into
    the table's first year (2025-26), then the table's own years. Remote
    Gaming Duty's rise from 21% to 40% (1 April 2026) and the remote betting
    rise from 15% to 25% (1 April 2027) come out of the base, and so does the
    higher-stake machines' rise from 20% to 25% (1 April 2027); Bingo Duty's
    abolition (1 April 2026) holds its base flat."""
    growth = gambling_growth()
    hmrc = {key: values[0] for key, values in HMRC_RECEIPTS.items()}
    remote = 0.15 * (1 - REMOTE_BETTING_SHARE) + 0.25 * REMOTE_BETTING_SHARE
    expected = {
        "remote_gaming": {
            2025: ratio(1.4, hmrc["remote_gaming"]),
            # Receipts double (1.4 to 2.8), the base grows 5%.
            2026: ratio(2.8 / 0.40, 1.4 / 0.21),
            2027: ratio(2.94, 2.8),
        },
        "general_betting": {
            2025: ratio(0.7, hmrc["general_betting"]),
            2026: ratio(0.72, 0.7),
            2027: ratio(0.9 / remote, 0.72 / 0.15),
        },
        "bingo": {2025: ratio(0.03, hmrc["bingo"]), 2026: 0.0, 2027: 0.0},
        # Higher-stake machines pay 25% from 2027-28.
        "machine_games": {
            2025: ratio(0.65, hmrc["machine_games"]),
            2026: ratio(0.66, 0.65),
            2027: ratio(
                0.8 / machine_games_rate(2027), 0.66 / machine_games_rate(2026)
            ),
        },
    }
    for key in ("lottery", "gaming", "pool_betting"):
        levels = (hmrc[key], *GAMBLING_LEVELS[key])
        expected[key] = {2025 + i: ratio(levels[i + 1], levels[i]) for i in range(3)}
    assert growth.keys() == expected.keys()
    for key, values in expected.items():
        assert growth[key] == pytest.approx(values, abs=1.5e-6), key
    # Without the rate taken out, Remote Gaming Duty's 2026 growth would be
    # the receipts' 100%.
    assert growth["remote_gaming"][2026] == pytest.approx(0.05, abs=1e-6)


def test_real_october_2026_gambling_series():
    """The committed series, from Table 4.10 of the real October 2026 tables
    and HMRC's outturn, by hand."""
    growth = compute_receipts_growth(
        REAL_OCTOBER_2026_RECEIPTS, b"not read", specs=GAMBLING_SPECS
    )
    values = {path[-1]: series.values for path, series in growth.items()}
    # Remote Gaming Duty: 2026-27 at 40% over HMRC's 2025-26 at 21%.
    assert values["remote_gaming"][2026] == round(
        (2.7520296250837784 / 0.40) / (1.320966 / 0.21) - 1, 6
    )
    assert values["remote_gaming"][2026] == 0.093757
    # General Betting Duty: 2027-28 with its remote part at 25%.
    remote = 0.15 + 0.10 * REMOTE_BETTING_SHARE
    assert values["general_betting"][2027] == round(
        (0.87744453968275893 / remote) / (0.65560522982822456 / 0.15) - 1, 6
    )
    assert values["general_betting"][2027] == 0.027038
    # Machine Games Duty: 2027-28 with the higher-stake share at 25%.
    assert values["machine_games"][2027] == round(
        (0.82692873727074745 / machine_games_rate(2027))
        / (0.67707068705786499 / machine_games_rate(2026))
        - 1,
        6,
    )
    assert values["machine_games"][2027] == -0.002319
    assert values["bingo"] == dict.fromkeys(range(2026, 2032), 0.0) | {2025: 0.03329}
    for series in values.values():
        assert sorted(series) == list(range(2025, 2032))


def test_committed_gambling_series_are_the_real_bases_per_head():
    """yoy_growth.yaml holds each real October 2026 base's growth over one
    plus the committed ons.population growth: Remote Gaming Duty's 2026-27
    base growth of 9.38% is 9.16% per head as population grows 0.2%. One plus
    each value, times one plus population growth, is one plus the base's
    growth, to the rounding of the six decimals both carry."""
    committed = get_yoy_growth_path().read_text()
    population = population_growth(committed)
    assert population[2026] == 0.002
    growth = compute_receipts_growth(
        REAL_OCTOBER_2026_RECEIPTS, b"not read", specs=GAMBLING_SPECS
    )
    per_head = {
        path[-1]: per_head_growth(series, population).values
        for path, series in growth.items()
    }
    base_growth = (2.7520296250837784 / 0.40) / (1.320966 / 0.21)
    assert per_head["remote_gaming"][2026] == round(
        base_growth / (1 + population[2026]) - 1, 6
    )
    for key, values in per_head.items():
        stored = _values(committed, GAMBLING_PATHS[key])
        assert stored[2024] == 0.0
        assert {year: stored[year] for year in values} == values, key
        aggregate = growth[GAMBLING_PATHS[key]].values
        for year, value in values.items():
            assert (1 + value) * (1 + population[year]) == pytest.approx(
                1 + aggregate[year], abs=1.1e-6
            ), (key, year)


def test_gambling_lines_read_no_previous_efo():
    # March 2025's tables have no betting and gaming breakdown; the gambling
    # lines take 2024-25 and 2025-26 from HMRC instead.
    real = compute_receipts_growth(REAL_RECEIPTS[2026], REAL_RECEIPTS[2025])
    alone = compute_receipts_growth(REAL_RECEIPTS[2026], b"", specs=GAMBLING_SPECS)
    assert {path: real[path].values for path in alone} == {
        path: series.values for path, series in alone.items()
    }
    assert all(series.previous_line is None for series in alone.values())


def test_gambling_outturn_must_reach_the_year_before_the_table():
    # A table from 2027-28 needs 2026-27 receipts, which HMRC has not
    # published in the July 2026 tables.
    with pytest.raises(ValueError, match="have no 2026-27, the year before Table"):
        compute_receipts_growth(
            make_receipts_xlsx(first_year=2026), b"", specs=GAMBLING_SPECS
        )


def test_bingo_holds_its_base_flat_after_the_forecast():
    """Bingo Duty's rate is zero from 1 April 2026, so its base holds flat.
    Per head it falls with population in every year to the last that
    ons.population states, so the weighted base stays where it was."""
    rendered = render()
    start = rendered.index("      bingo:")
    block = rendered[start : rendered.index("      pool_betting:")]
    assert (
        "# Beyond the OBR forecast: held flat, as the rate is zero; per head: "
        "(1 + that growth) / (1 + ons.population growth) - 1"
    ) in block
    bingo = _values(rendered, GAMBLING_PATHS["bingo"])
    population = population_growth(rendered)
    for year in range(2026, 2040):
        flat = round(1 / (1 + _in_effect(population, year)) - 1, 6)
        assert _in_effect(bingo, year) == flat, year
    # Population last changes in 2030.
    assert max(bingo) == 2030
    # Remote Gaming Duty follows average earnings, as the receipts lines do,
    # over population growth: 2% to 2029, then -0.5%.
    remote_gaming = _values(rendered, GAMBLING_PATHS["remote_gaming"])
    assert {year: remote_gaming[year] for year in (2028, 2030, 2031)} == {
        2028: round(1 / 1.02 - 1, 6),
        2030: round(1 / 0.995 - 1, 6),
        2031: round(1.02 / 0.995 - 1, 6),
    }


def test_gambling_comments_and_references_name_hmrc_and_the_rates():
    rendered = render()
    block = rendered[
        rendered.index("      remote_gaming:") : rendered.index("      lottery:")
    ]
    # March 2026's table starts in 2025-26, so no year comes from HMRC alone.
    assert "# Outturn (2025" not in block
    assert (
        "# Forecast (2025-26 over 2024-25) from OBR EFO March 2026, receipts "
        'Table 3.10 "Remote gaming duty", over HMRC\'s receipts (July 2026 '
        "Betting and Gaming tables, Table_1_BG_receipts); per head: base growth "
        "(receipts over the rate the model charges) over one plus ons.population "
        "growth"
    ) in block
    references = _series(yaml.safe_load(rendered), GAMBLING_PATHS["remote_gaming"])[
        "metadata"
    ]["reference"]
    assert [reference["title"] for reference in references] == [
        "OBR EFO March 2026 (detailed forecast tables, receipts, Table 3.10)",
        "HMRC UK Betting and Gaming Statistics, July 2026 tables "
        "(Table_1_BG_receipts, 2024-25 and 2025-26 receipts)",
    ]


def test_gambling_series_are_written_per_head():
    """The importer writes each gambling base's growth over one plus that
    year's ons.population growth. In the synthetic March 2026 tables Remote
    Gaming Duty's receipts double into 2026-27 as its rate rises from 21% to
    40%, so its base grows 5%, and per head 5% over population growth of 2%.
    Every other year and duty divides the same way."""
    rendered = render()
    remote_gaming = _values(rendered, GAMBLING_PATHS["remote_gaming"])
    assert remote_gaming[2026] == round((2.8 / 0.40) / (1.4 / 0.21) / 1.02 - 1, 6)
    population = population_growth(YOY_GROWTH_FIXTURE)
    for key, aggregate in gambling_growth().items():
        values = _values(rendered, GAMBLING_PATHS[key])
        assert sorted(aggregate) == [2025, 2026, 2027]
        for year, growth in aggregate.items():
            per_head = (1 + growth) / (1 + _in_effect(population, year)) - 1
            # Both carry six decimals.
            assert values[year] == pytest.approx(per_head, abs=1.1e-6), (key, year)


def test_the_index_check_reads_the_per_head_series():
    """The model compounds the per-head series, so the index check reads it.
    Bingo Duty's 2025-26 receipts here leave its index at 0.00002, and its
    base holds flat from 2026-27, so the aggregate index stays there. If
    population triples in 2028 and 2029, the per-head index falls to 0.00001
    and then to zero at five decimals, and the importer refuses it."""
    bingo = HMRC_RECEIPTS["bingo"][0] * 0.00002
    workbook = make_receipts_xlsx(
        gambling_levels=GAMBLING_LEVELS | {"bingo": (bingo, 0.0001, 0.0)}
    )
    aggregate = compute_receipts_growth(workbook, b"", specs=GAMBLING_SPECS)
    assert aggregate[GAMBLING_PATHS["bingo"]].values == {
        2025: -0.99998,
        2026: 0.0,
        2027: 0.0,
    }
    render(current=workbook)
    tripling = YOY_GROWTH_FIXTURE.replace(
        "      2030-01-01: -0.0050\n",
        "      2028-01-01: 2.0000\n      2030-01-01: -0.0050\n",
    )
    assert population_growth(tripling)[2028] == 2.0
    with pytest.raises(
        ValueError,
        match="per_capita.gambling_duty_bases.bingo: the index reaches 0.0 in 2029",
    ):
        render(tripling, current=workbook)


def test_the_machine_games_parameters_are_the_oracles():
    """The hand-written Machine Games Duty rates above are the model's: 5%,
    20% and 25%, with higher-stake machines at the higher rate from 1 April
    2027."""
    folder = Path(__file__).parents[1] / "parameters/gov/hmrc/gambling_duty"

    def values(name):
        data = yaml.safe_load((folder / f"machine_games/{name}.yaml").read_text())
        return {
            str(day): value["value"] if isinstance(value, dict) else value
            for day, value in data["values"].items()
        }

    assert values("rates/lower") == {"2013-02-01": 0.05}
    assert values("rates/standard") == {"2013-02-01": 0.2}
    assert values("rates/higher") == {"2015-03-01": 0.25}
    assert values("higher_stake_machines_at_higher_rate") == {
        "2013-02-01": False,
        "2027-04-01": True,
    }


def test_the_higher_stake_share_is_category_b_over_b_and_c():
    assert MACHINE_GAMES_HIGHER_STAKE_SHARE == HIGHER_STAKE_SHARE
    assert HIGHER_STAKE_SHARE == pytest.approx(0.907833, abs=1e-6)
    spec = machine_games_spec(HIGHER_STAKE_SHARE)
    assert spec in GAMBLING_SPECS
    standard = MACHINE_GAMES_BANDS["standard"][0]
    assert [part.weight for part in spec.rates] == pytest.approx(
        [
            MACHINE_GAMES_BANDS["lower"][0],
            standard * (1 - HIGHER_STAKE_SHARE),
            standard * HIGHER_STAKE_SHARE,
            MACHINE_GAMES_BANDS["higher"][0],
        ]
    )


def machine_games_levels(levels):
    """A synthetic March 2026 workbook whose Machine Games Duty line is
    ``levels`` from 2025-26 (the other lines are 1)."""
    return make_receipts_xlsx(
        gambling_levels={key: (1.0,) * len(levels) for key in GAMBLING_LABELS}
        | {"machine_games": tuple(levels)}
    )


def machine_games_growth(spec, levels):
    growth = compute_receipts_growth(machine_games_levels(levels), b"", specs=(spec,))
    return growth[spec.path].values


def test_a_rise_that_behaviour_offsets_gives_a_base_index_of_0_8():
    """£100 of higher-stake takings pay £20 at 20%. If the rise to 25% cuts
    them to £80, they pay the same £20 and receipts hold flat. The base index
    falls to 0.8, so the model's 25% on the projected £80 gives back £20."""
    spec = machine_games_spec(1.0)
    standard_only = replace(
        spec,
        rates=tuple(part for part in spec.rates if part.parameter.endswith("standard")),
        outturn=replace(spec.outturn, receipts_thousands=((2024, 20e3),)),
    )
    values = machine_games_growth(standard_only, (0.02, 0.02, 0.02))
    assert values == {2025: 0.0, 2026: 0.0, 2027: -0.2}
    index = (1 + values[2025]) * (1 + values[2026]) * (1 + values[2027])
    assert index == pytest.approx(0.8, abs=1e-12)
    assert 100 * index * 0.25 == pytest.approx(20, abs=1e-9)


SHARES = st.floats(min_value=0, max_value=1, allow_nan=False)


@settings(max_examples=60, deadline=None, derandomize=True)
@given(share=SHARES, levels=st.lists(LEVELS, min_size=5, max_size=5))
def test_machine_games_bases_reconcile_to_receipts_at_any_share(share, levels):
    """For any higher-stake share and any receipts path from 2025-26 to
    2029-30: each year's growth is the receipts' growth over the growth in
    the rate the model charges with that share at 25% from 2027-28. So a base
    that gives 2024-25's receipts gives every later year's at that rate, to
    within the rounding of the six-decimal growth."""
    values = machine_games_growth(machine_games_spec(share), levels)
    receipts = {2024: HMRC_RECEIPTS["machine_games"][0]}
    receipts |= dict(zip(range(2025, 2030), levels))
    rates = {year: machine_games_rate(year, share) for year in receipts}
    assert sorted(values) == list(range(2025, 2030))
    base = receipts[2024] / rates[2024]
    tolerance = 1.0
    for year in range(2025, 2030):
        exact = (receipts[year] / rates[year]) / (receipts[year - 1] / rates[year - 1])
        assert values[year] == pytest.approx(exact - 1, abs=5.1e-7)
        base *= 1 + values[year]
        tolerance *= 1 + 5.1e-7 / exact
        assert base * rates[year] == pytest.approx(
            receipts[year], rel=tolerance - 1 + 1e-12
        )


@settings(max_examples=40, deadline=None, derandomize=True)
@given(levels=st.lists(LEVELS, min_size=5, max_size=5))
def test_a_zero_share_grows_the_machine_games_base_with_receipts(levels):
    """With no higher-stake share the rate does not change, so the base grows
    with receipts: the plain rule of receipts over the rate, the series of
    the three bands alone."""
    zero = machine_games_spec(0.0)
    bands = replace(zero, rates=tuple(part for part in zero.rates if not part.switch))
    assert len(bands.rates) == 3
    values = machine_games_growth(zero, levels)
    assert values == machine_games_growth(bands, levels)
    receipts = {2024: HMRC_RECEIPTS["machine_games"][0]}
    receipts |= dict(zip(range(2025, 2030), levels))
    assert values == pytest.approx(
        {year: receipts[year] / receipts[year - 1] - 1 for year in range(2025, 2030)},
        abs=5.1e-7,
    )


GAMBLING_RATE_PARAMETERS = sorted(
    {path for spec in GAMBLING_SPECS for part in spec.rates for path in part.paths}
)
SWITCHES = {part.switch for spec in GAMBLING_SPECS for part in spec.rates} - {None}
RATE = st.floats(min_value=0.01, max_value=0.6, allow_nan=False)


@st.composite
def rate_schedules(draw):
    """Dated values for every gambling rate parameter: a first value, then
    perhaps a change on any day from 2024 to 2028, to zero or not. A switch
    takes true or false, read as 1 or 0."""
    schedules = {}
    for parameter in GAMBLING_RATE_PARAMETERS:
        value = st.booleans().map(float) if parameter in SWITCHES else RATE
        changed = st.booleans().map(float) if parameter in SWITCHES else RATE
        entries = [(date(2015, 1, 1), draw(value))]
        if draw(st.booleans()):
            day = draw(st.dates(date(2024, 1, 1), date(2028, 12, 31)))
            entries.append((day, draw(st.one_of(st.just(0.0), changed))))
        schedules[parameter] = tuple(entries)
    return schedules


def oracle_rate(spec, schedules, year):
    """The weighted mean of each part's daily rate over 1 April to 31 March.
    A switched part pays its switched rate on the days its switch is on."""
    days = [
        date.fromordinal(day)
        for day in range(date(year, 4, 1).toordinal(), date(year + 1, 4, 1).toordinal())
    ]

    def on(parameter, day):
        entries = schedules[parameter]
        return max((e for e in entries if e[0] <= day), default=entries[0])[1]

    total = sum(component.weight for component in spec.rates)
    mean = 0.0
    for component in spec.rates:
        daily = [
            on(component.switched, day)
            if component.switch and on(component.switch, day)
            else on(component.parameter, day)
            for day in days
        ]
        mean += component.weight * sum(daily) / len(daily)
    return mean / total


def oracle_growth(spec, receipts, schedules):
    """Each year's base growth to six decimals, and whether the index the
    model compounds from it, rounded to five decimals, reaches zero."""
    rates = {year: oracle_rate(spec, schedules, year) for year in receipts}
    growth, index, zero = {}, 1.0, False
    for year in sorted(receipts)[1:]:
        if rates[year] < 1e-12 or rates[year - 1] < 1e-12:
            growth[year] = 0.0
        else:
            exact = (receipts[year] / rates[year]) / (
                receipts[year - 1] / rates[year - 1]
            )
            growth[year] = round(exact - 1, 6)
        index = round(index * (1 + growth[year]), 5)
        zero = zero or index <= 0
    return growth, rates, zero


def gambling_receipts(key, levels):
    return {
        2024: HMRC_RECEIPTS[key][0],
        **dict(zip(range(2025, 2025 + len(levels)), levels)),
    }


@settings(max_examples=40, deadline=None, derandomize=True)
@given(
    levels=st.fixed_dictionaries(
        {key: st.tuples(LEVELS, LEVELS, LEVELS) for key in GAMBLING_LABELS}
    ),
    schedules=rate_schedules(),
    factor=st.floats(min_value=0.1, max_value=10, allow_nan=False),
)
def test_base_growth_is_receipts_growth_over_rate_growth(levels, schedules, factor):
    """For any positive receipts and dated rates: one plus each year's growth
    times the rate's growth is the receipts' growth (to the six decimals
    written); a year whose rate, or the year before's, is zero holds the base
    flat; and one factor on every rate, a rate reform the model applies
    itself, changes no growth. A series whose index would round to zero is
    refused instead."""
    module = import_obr_forecasts
    workbook = make_receipts_xlsx(gambling_levels=levels)
    scaled = {
        parameter: tuple(
            (day, value if parameter in SWITCHES else value * factor)
            for day, value in entries
        )
        for parameter, entries in schedules.items()
    }
    oracles = {
        spec.path: oracle_growth(
            spec, gambling_receipts(spec.path[-1], levels[spec.path[-1]]), schedules
        )
        for spec in GAMBLING_SPECS
    }
    with pytest.MonkeyPatch.context() as patch:
        if any(zero for _, _, zero in oracles.values()):
            event("refused")
            patch.setattr(module, "parameter_values", lambda p: schedules[p])
            with pytest.raises(ValueError, match="too small to grow from"):
                compute_receipts_growth(workbook, b"", specs=GAMBLING_SPECS)
            return
        event("written")
        patch.setattr(module, "parameter_values", lambda p: schedules[p])
        growth = compute_receipts_growth(workbook, b"", specs=GAMBLING_SPECS)
        patch.setattr(module, "parameter_values", lambda p: scaled[p])
        growth_scaled = compute_receipts_growth(workbook, b"", specs=GAMBLING_SPECS)
    for spec in GAMBLING_SPECS:
        values = growth[spec.path].values
        receipts = gambling_receipts(spec.path[-1], levels[spec.path[-1]])
        expected, rates, _ = oracles[spec.path]
        assert sorted(values) == [2025, 2026, 2027]
        for year, value in values.items():
            if rates[year] < 1e-12 or rates[year - 1] < 1e-12:
                assert value == 0.0
            else:
                exact = (receipts[year] / rates[year]) / (
                    receipts[year - 1] / rates[year - 1]
                )
                assert value == pytest.approx(exact - 1, abs=1e-6, rel=1e-9)
                assert 1 + value > 0
        assert growth_scaled[spec.path].values == pytest.approx(values, abs=1.5e-6)


# Per head (#2738): dataset projection grows household weights by
# ons.population, so each gambling series is its base's growth over one plus
# population growth, and compounding it with population growth gives back
# the aggregate base.

GROWTH_FACTOR = st.floats(min_value=0.5, max_value=2, allow_nan=False)
POPULATION_GROWTH = st.floats(min_value=-0.02, max_value=0.03, allow_nan=False).map(
    lambda value: round(value, 4)
)
REAL_RATES = {
    parameter: import_obr_forecasts.parameter_values(parameter)
    for parameter in GAMBLING_RATE_PARAMETERS
}
# The model's gambling rates last change in 2027-28, so each line's rate holds
# from 2028-29.
assert max(day.year for entries in REAL_RATES.values() for day, _ in entries) < 2028
LINE_RATES = {
    spec.path: {year: oracle_rate(spec, REAL_RATES, year) for year in range(2024, 2029)}
    for spec in GAMBLING_SPECS
}


@settings(max_examples=40, deadline=None, derandomize=True)
@given(last=st.integers(2025, 2045), data=st.data())
def test_per_head_series_compound_to_the_aggregate_index(last, data):
    """For any gambling receipts and any ons.population series ending in any
    year: in every year to 2060, one plus a rendered series' growth, times one
    plus population growth, is one plus the base's growth, to the rounding of
    the six decimals written. The base grows by receipts over the rate the
    model charges to the end of the forecast, then with average_earnings, or
    holds flat while its rate is zero. So the per-head index, compounded with
    the population index, gives the aggregate index, and a second run changes
    nothing."""
    levels = {}
    for key in GAMBLING_LABELS:
        level = HMRC_RECEIPTS[key][0]
        series = []
        for _ in range(3):
            level *= data.draw(GROWTH_FACTOR)
            series.append(level)
        levels[key] = tuple(series)
    population = {
        year: data.draw(POPULATION_GROWTH, label=f"population {year}")
        for year in range(2024, last + 1)
    }
    content = YOY_GROWTH_FIXTURE.replace(
        POPULATION_FIXTURE,
        "ons:\n  population:\n    values:\n"
        + "".join(
            f"      {year}-01-01: {format_growth(value)}\n"
            for year, value in population.items()
        ),
    )
    current = make_receipts_xlsx(gambling_levels=levels)
    rendered = render(content, current=current)
    earnings = _values(rendered, ("average_earnings",))
    for spec in GAMBLING_SPECS:
        values = _values(rendered, spec.path)
        # Years before the first growth year keep the fixture's values.
        assert (values[2023], values[2024]) == (0.05, 0.01)
        receipts = gambling_receipts(spec.path[-1], levels[spec.path[-1]])
        rates = {
            year: LINE_RATES[spec.path][min(year, 2028)] for year in range(2024, 2061)
        }
        per_head_index = population_index = aggregate_index = tolerance = 1.0
        for year in range(2025, 2061):
            if rates[year] < 1e-12 or rates[year - 1] < 1e-12:
                exact = 1.0
            elif year in receipts:
                exact = (receipts[year] / rates[year]) / (
                    receipts[year - 1] / rates[year - 1]
                )
            else:
                exact = 1 + _in_effect(earnings, year)
            growth = _in_effect(values, year)
            people = 1 + _in_effect(population, year)
            assert growth > -1
            # Six-decimal rounding moves the product by at most 5e-7 times
            # one plus the population growth.
            error = 5e-7 * people + 1e-12
            assert abs((1 + growth) * people - exact) <= error, (spec.path, year)
            per_head_index *= 1 + growth
            population_index *= people
            aggregate_index *= exact
            tolerance *= 1 + error / exact
            assert per_head_index * population_index == pytest.approx(
                aggregate_index, rel=tolerance - 1 + 1e-12
            ), (spec.path, year)
    assert render(rendered, current=current) == rendered


def test_a_fall_that_rounds_the_index_to_zero_is_refused():
    """Receipts that fall from £1,000bn to £0.01bn as the rate rises from 1%
    to 60% shrink the base by a factor of six million. To six decimals that
    growth is -100%, which would hold the index at zero in every later year,
    so the importer refuses it."""
    spec = next(spec for spec in GAMBLING_SPECS if spec.path[-1] == "remote_gaming")
    workbook = make_receipts_xlsx(
        gambling_levels=GAMBLING_LEVELS | {"remote_gaming": (1000.0, 0.01, 0.01)}
    )
    schedule = ((date(2015, 1, 1), 0.01), (date(2026, 4, 1), 0.6))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(import_obr_forecasts, "parameter_values", lambda p: schedule)
        with pytest.raises(
            ValueError,
            match="2026-27 growth of -1.0 takes the index to 0.0 at five decimals",
        ):
            compute_receipts_growth(workbook, b"", specs=(spec,))


POSITIVE = st.one_of(LEVELS, st.floats(min_value=1e-9, max_value=1e-2, allow_nan=False))


@settings(max_examples=60, deadline=None, derandomize=True)
@given(
    levels=st.fixed_dictionaries(
        {key: st.tuples(POSITIVE, POSITIVE, POSITIVE) for key in GAMBLING_LABELS}
    ),
    schedules=rate_schedules(),
)
def test_a_written_series_keeps_every_index_positive(levels, schedules):
    """For any positive receipts, however small, and any dated rates: the
    importer either refuses, when the written growth would round the model's
    index to zero, or writes series whose index the model compounds to five
    decimals stays above zero in every year."""
    workbook = make_receipts_xlsx(gambling_levels=levels)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(import_obr_forecasts, "parameter_values", lambda p: schedules[p])
        try:
            growth = compute_receipts_growth(workbook, b"", specs=GAMBLING_SPECS)
        except ValueError as error:
            event("refused")
            assert "too small to grow from" in str(error)
            assert any(
                oracle_growth(
                    spec,
                    gambling_receipts(spec.path[-1], levels[spec.path[-1]]),
                    schedules,
                )[2]
                for spec in GAMBLING_SPECS
            )
            return
    event("written")
    for series in growth.values():
        index = 1.0
        for year in sorted(series.values):
            index = round(index * (1 + series.values[year]), 5)
            assert index > 0


# The national living wage (#2721): the OBR publishes its levels, £ an hour,
# across a row of calendar years in economy Table 1.13, and the importer
# writes their growth.

NLW_PATH = ("national_living_wage",)
NLW_LEVELS = (10.0, 10.5, 11.0, 11.55, 12.0)
NLW_NOTE = (
    "Note: The NLW has been set by the Government up until {set_until} "
    "following recommendations from the Low Pay Commission (LPC) in accordance "
    "with its remit, and the state of the labour market and economy. Figures "
    "beyond {estimates_after} are OBR estimates consistent with the rest of our "
    "economy forecast. "
)


def nlw_rows(levels=NLW_LEVELS, first_year=2023, set_until=2025):
    """Table 1.13's cells by row and column, laid out as the OBR's: the
    title in B2, the unit in C3, years across row 4 from column C, the
    levels in row 5 (labelled in B5) and the note in B6."""
    columns = [column_letter(3 + i) for i in range(len(levels))]
    return {
        1: {"A": "Back to contents"},
        2: {"B": "1.13 National Living Wage "},
        3: {"C": "£ per hour "},
        4: {column: first_year + i for i, column in enumerate(columns)},
        5: {"B": "National Living Wage (NLW)", **dict(zip(columns, levels))},
        6: {"B": NLW_NOTE.format(set_until=set_until, estimates_after=set_until)},
    }


def nlw_sheet(rows) -> bytes:
    """A sheet holding ``rows``: text as inline strings, numbers as numbers."""
    return make_sheet(
        {
            number: [
                make_inline_cell(f"{column}{number}", value)
                if isinstance(value, str)
                else make_number_cell(f"{column}{number}", value)
                for column, value in sorted(
                    cells.items(),
                    key=lambda item: import_obr_forecasts.column_index(item[0]),
                )
            ]
            for number, cells in rows.items()
        }
    )


def nlw_workbook(rows=None) -> bytes:
    return make_workbook({"1.13": nlw_sheet(nlw_rows() if rows is None else rows)})


def nlw_tree(values, **extra):
    """A parameter tree holding only the national living wage's growth
    series, ``values`` by year, and ``extra``."""
    return ParameterNode(
        "",
        data={
            "gov": {
                "economic_assumptions": {
                    "yoy_growth": {
                        "obr": {
                            "national_living_wage": {
                                "values": {
                                    f"{year}-01-01": value
                                    for year, value in values.items()
                                }
                            }
                        }
                    }
                }
            },
            **extra,
        },
    )


def index_years(tree, path=NLW_PATH):
    """The index create_economic_assumption_indices wrote for ``obr.<path>``
    in ``tree``, by year, in every year it wrote."""
    index = tree.get_child("gov.economic_assumptions.indices.obr." + ".".join(path))
    return {
        int(entry.instant_str[:4]): entry.value
        for entry in sorted(index.values_list, key=lambda entry: entry.instant_str)
    }


def model_index(values):
    """The index the model compounds from a growth series
    (create_economic_assumption_indices on a tree holding only it), in
    every year the builder writes."""
    tree = nlw_tree(values)
    create_economic_assumption_indices(tree)
    return index_years(tree)


def fixture_index(content, path):
    """The index create_economic_assumption_indices builds from ``content``'s
    ``obr.<path>`` on a tree holding only ``content``'s growth series, as
    policyengine-core loads them. The model's other generation steps read
    series the test files hold too briefly, so renders of a test file take
    their index from here."""
    tree = ParameterNode(
        "",
        data={
            "gov": {
                "economic_assumptions": {
                    "yoy_growth": yaml.load(content, Loader=config.Loader)
                }
            }
        },
    )
    create_economic_assumption_indices(tree)
    return index_years(tree, path)


MINIMUM_WAGE_DIR = Path(__file__).parents[1] / "parameters/gov/hmrc/minimum_wage"
# The national living wage's uprating metadata: the index, and the rounding to
# the nearest penny.
NLW_UPRATING = yaml.safe_load((MINIMUM_WAGE_DIR / "non_apprentice.yaml").read_text())[
    "brackets"
][-1]["amount"]["metadata"]["uprating"]
(NLW_SPEC,) = import_obr_forecasts.LEVEL_SERIES_SPECS
# The rate the CLI tests' Table 1.13 sets (nlw_rows: £11.00 up until 2025).
CLI_NLW_ANCHOR = LevelAnchor(date(2025, 4, 1), 11.0, NLW_UPRATING)


def uprated_wages(index, anchor):
    """The rate policyengine-core's uprate_parameters projects in April of
    each year after ``anchor``'s to the end of ``index``, from the anchor's
    rate and with its uprating metadata."""
    tree = ParameterNode(
        "",
        data={
            "gov": {
                "economic_assumptions": {
                    "indices": {
                        "obr": {
                            "national_living_wage": {
                                "values": {
                                    f"{year}-01-01": value
                                    for year, value in index.items()
                                }
                            }
                        }
                    }
                }
            },
            "wage": {
                "metadata": {"uprating": anchor.uprating},
                "values": {anchor.instant.isoformat(): anchor.rate},
            },
        },
    )
    uprate_parameters(tree)
    return {
        year: tree.wage(f"{year}-04-01")
        for year in range(anchor.instant.year + 1, max(index) + 1)
    }


def model_wages(values, set_until, rate):
    """The national living wage the model projects in April of each year
    after ``set_until`` to the end of its index, from ``rate`` set in April
    ``set_until``: the growth series through create_economic_assumption_indices
    on a tree holding only it, then a rate with the national living wage's
    uprating metadata through policyengine-core's uprate_parameters."""
    return uprated_wages(
        model_index(values), LevelAnchor(date(set_until, 4, 1), rate, NLW_UPRATING)
    )


def wages_in_the_model(content):
    """The national living wage the model projects in April of each year
    after the rate the parameter file sets last, when the model reads
    ``content`` as its yoy_growth.yaml: the index the model's own generation steps build
    (build_model_index), carried from the file's rate by policyengine-core's
    uprate_parameters."""
    return uprated_wages(
        build_model_index(content, NLW_PATH), read_level_anchor(NLW_SPEC)
    )


def penny(level):
    """Round the published decimal independently of the importer's fractions."""
    return round(Decimal(str(level)) * 100) / 100


def table_anchor(workbook):
    """The rate a parameter file would hold for a test table: the table's
    level in the year its note names, to the nearest penny, from April that
    year."""
    line = compute_level_growth(workbook)[NLW_PATH].line
    return LevelAnchor(
        date(line.set_until, 4, 1),
        penny(line.levels[line.set_until]),
        NLW_UPRATING,
    )


def compounded(values, last_year):
    """A growth series' index as the model's rule states it: 1 in the first
    listed year, then each January's value in force, to five decimals."""
    years = sorted(values)
    index = {years[0]: 1.0}
    for year in range(years[0] + 1, last_year + 1):
        in_force = values[max(y for y in years if y <= year)]
        index[year] = round(index[year - 1] * (1 + in_force), 5)
    return index


def test_level_growth_is_the_ratio_of_consecutive_levels():
    growth = compute_level_growth(nlw_workbook())[NLW_PATH]
    assert growth.line.levels == dict(zip(range(2023, 2028), NLW_LEVELS))
    assert growth.line.set_until == 2025
    assert growth.line.table == "1.13"
    assert growth.line.label == "National Living Wage (NLW)"
    # 10.5 / 10, 11 / 10.5, 11.55 / 11 and 12 / 11.55, to six decimals.
    assert growth.values == {2024: 0.05, 2025: 0.047619, 2026: 0.05, 2027: 0.038961}


def test_years_written_as_text_read_as_years():
    rows = nlw_rows()
    rows[4] = {column: str(year) for column, year in rows[4].items()}
    assert compute_level_growth(nlw_workbook(rows)) == compute_level_growth(
        nlw_workbook()
    )


def test_levels_laid_out_down_a_column_are_refused():
    rows = {
        2: {"B": "1.13 National Living Wage"},
        3: {"C": "£ per hour"},
        **{4 + i: {"B": 2023 + i, "C": level} for i, level in enumerate(NLW_LEVELS)},
        10: {"B": NLW_NOTE.format(set_until=2025, estimates_after=2025)},
    }
    with pytest.raises(ValueError, match="one row of years across the columns of"):
        compute_level_growth(nlw_workbook(rows))


def test_the_table_must_appear_once():
    sheet = nlw_sheet(nlw_rows())
    with pytest.raises(ValueError, match="found sheet 1.13, sheet 1.13b"):
        compute_level_growth(make_workbook({"1.13": sheet, "1.13b": sheet}))


REAL_TABLE_1_13 = (
    Path(__file__).parent
    / "fixtures"
    / "obr_economy"
    / "efo_october_2026_economy_table_1_13.xlsx"
).read_bytes()
# Table 1.13 of the October 2026 economy tables, £ an hour, as its cells
# hold it.
OCTOBER_2026_NLW = {
    2020: "8.7200000000000006", 2021: "8.91", 2022: "9.5", 2023: "10.42",
    2024: "11.44", 2025: "12.21", 2026: "12.71", 2027: "13.21",
    2028: "13.513623297578135", 2029: "13.854853379339588",
    2030: "14.23293930734993", 2031: "14.617023376183901",
}  # fmt: skip
# The growth the importer must write from OCTOBER_2026_NLW: each year's level
# over the year before's, less one, to six decimals, written out by hand. No
# year's ratio projects another penny, so every year keeps it.
OCTOBER_2026_NLW_GROWTH = {
    2021: 0.021789, 2022: 0.066218, 2023: 0.096842, 2024: 0.097889,
    2025: 0.067308, 2026: 0.040950, 2027: 0.039339, 2028: 0.022984,
    2029: 0.025251, 2030: 0.027289, 2031: 0.026986,
}  # fmt: skip


def test_the_october_2026_table_is_read_across_its_row():
    """The real Table 1.13: the level under each year, the rates set by the
    Government up until 2027, and each year's ratio as growth."""
    growth = compute_level_growth(REAL_TABLE_1_13)[NLW_PATH]
    assert growth.line.levels == {
        year: float(text) for year, text in OCTOBER_2026_NLW.items()
    }
    assert growth.line.set_until == 2027
    assert growth.line.table == "1.13"
    assert growth.values == OCTOBER_2026_NLW_GROWTH
    assert infer_workbook_release(REAL_TABLE_1_13) == ("October", 2026)


def test_october_2026_table_1_13_reproduces_the_committed_series():
    """yoy_growth.yaml holds exactly what the importer writes from the real
    Table 1.13: rerunning it on the committed file changes nothing."""
    committed = get_yoy_growth_path().read_bytes()
    rendered = render_level_series_yaml(
        committed.decode(), compute_level_growth(REAL_TABLE_1_13), ("October", 2026)
    )
    assert rendered.encode() == committed


def projected_from_committed(workbook):
    """The national_living_wage values the importer writes from ``workbook``
    into the committed yoy_growth.yaml, and the national living wage the
    model projects from them after the £13.21 the parameter file sets for
    2027."""
    rendered = render_level_series_yaml(
        get_yoy_growth_path().read_text(),
        compute_level_growth(workbook),
        ("October", 2026),
    )
    return _values(rendered, NLW_PATH), wages_in_the_model(rendered)


def test_an_estimate_a_millionth_above_half_a_penny_keeps_its_penny():
    """Table 1.13 with £14.625001 in 2031 (cell N5). Its ratio to 2030,
    0.027546, takes the model to £14.62, so the importer writes the growth
    from the index's 2030 level to £14.625001, 0.027548, and the model
    projects £14.63. Every other year keeps its ratio."""
    values, wages = projected_from_committed(edit_real_table_1_13({"N5": 14.625001}))
    assert [wages[year] for year in range(2028, 2032)] == pytest.approx(
        [13.51, 13.85, 14.23, 14.63], abs=1e-9
    )
    assert values[2031] == 0.027548
    assert {year: values[year] for year in range(2021, 2031)} == {
        year: OCTOBER_2026_NLW_GROWTH[year] for year in range(2021, 2031)
    }


def test_the_smallest_table_with_a_wrong_penny_keeps_its_penny():
    """£13.21 set for 2027 and an estimate of £13.515001 for 2028: the ratio,
    0.023089, takes the model to £13.51, so the importer writes 0.023092 and
    the model projects £13.52."""
    workbook = nlw_workbook(nlw_rows((13.21, 13.515001), 2027, 2027))
    assert compute_level_growth(workbook)[NLW_PATH].values == {2028: 0.023089}
    values, wages = projected_from_committed(workbook)
    assert values[2028] == 0.023092
    assert wages[2028] == pytest.approx(13.52, abs=1e-9)


def test_an_estimate_just_below_half_a_penny_takes_the_nearest_growth():
    """£13.21 set for 2027 and an estimate of £13.614999 for 2028: the ratio,
    0.030659, takes the model to £13.62. Every growth from 0.029904 to 0.030658
    keeps £13.61, and the importer writes the one nearest the growth from the
    £13.21 rate to £13.614999, 0.030658."""
    workbook = nlw_workbook(nlw_rows((13.21, 13.614999), 2027, 2027))
    assert compute_level_growth(workbook)[NLW_PATH].values == {2028: 0.030659}
    values, wages = projected_from_committed(workbook)
    for growth, wage in (
        (0.029903, 13.60),
        (0.029904, 13.61),
        (0.030658, 13.61),
        (0.030659, 13.62),
    ):
        projected = model_wages({**values, 2028: growth}, 2027, 13.21)[2028]
        assert projected == pytest.approx(wage, abs=1e-9), growth
    assert values[2028] == 0.030658
    assert wages[2028] == pytest.approx(13.61, abs=1e-9)


def test_dated_values_accepts_a_rate_from_year_zero():
    values = {"0000-01-01": 1, "2025-10": 2}
    assert import_obr_forecasts.dated_values("rate", values) == {
        date.min: 1,
        date(2025, 10, 1): 2,
    }


def test_the_anchor_is_the_last_national_living_wage_rate_in_its_file():
    """The importer projects from the rate the model projects from: the last
    dated value of the national living wage, the last bracket of
    gov.hmrc.minimum_wage.non_apprentice, as the model loads it, with that
    amount's uprating metadata."""
    anchor = read_level_anchor(NLW_SPEC)
    assert anchor == LevelAnchor(date(2027, 4, 1), 13.21, NLW_UPRATING)
    amount = (
        statutory_parameters().gov.hmrc.minimum_wage.non_apprentice.brackets[-1].amount
    )
    assert amount.values_list[0].instant_str == anchor.instant.isoformat()
    assert amount.values_list[0].value == anchor.rate


def nlw_parameter_file(tmp_path, monkeypatch, entry):
    """Copy non_apprentice.yaml under ``tmp_path`` with ``entry``, YAML text,
    added after the last dated value of its last bracket, point the
    importer's repo root there, and return the copy's text."""
    text = (MINIMUM_WAGE_DIR / "non_apprentice.yaml").read_text()
    assert text.count("\n\nmetadata:") == 1
    text = text.replace("\n\nmetadata:", f"\n{entry}\nmetadata:")
    path = tmp_path / MINIMUM_WAGE_DIR.relative_to(MINIMUM_WAGE_DIR.parents[4])
    path.mkdir(parents=True, exist_ok=True)
    (path / "non_apprentice.yaml").write_text(text)
    monkeypatch.setattr(import_obr_forecasts, "get_repo_root", lambda: tmp_path)
    return text


@pytest.mark.parametrize(
    "entry, instant, rate",
    [
        ("      '2028-04-01':\n        value: 13.51\n", date(2028, 4, 1), 13.51),
        ("      2028-10:\n        value: 13.6\n", date(2028, 10, 1), 13.6),
        ("      2028-04-01: expected\n", date(2027, 4, 1), 13.21),
    ],
    ids=["quoted_date", "year_and_month", "expected_value"],
)
def test_the_anchor_is_the_last_rate_core_reads(
    tmp_path, monkeypatch, entry, instant, rate
):
    """An entry after the file's £13.21 from 2027-04-01: £13.51 keyed by the
    quoted date '2028-04-01', which yaml.safe_load reads as text beside the
    other keys' dates; £13.60 keyed by 2028-10, which policyengine-core reads
    as 1 October 2028; or a 2028 value marked expected, which core drops. In
    each case the importer anchors on the rate core reads from the same
    file, from the same day, and core reads no later rate."""
    text = nlw_parameter_file(tmp_path, monkeypatch, entry)
    assert read_level_anchor(NLW_SPEC) == LevelAnchor(instant, rate, NLW_UPRATING)
    tree = ParameterNode("", data={"wage": yaml.load(text, Loader=config.Loader)})
    amount = tree.wage.brackets[-1].amount
    assert amount(instant.isoformat()) == rate
    assert amount((instant - timedelta(days=1)).isoformat()) != rate
    assert amount(date(2074, 12, 31).isoformat()) == rate


def test_the_quoted_date_mixes_key_types_for_yaml_safe_load(tmp_path, monkeypatch):
    """The quoted '2028-04-01' gives yaml.safe_load a text key beside the date
    keys of the file's other entries, which max() cannot compare; core's
    loader reads every key as text."""
    text = nlw_parameter_file(
        tmp_path, monkeypatch, "      '2028-04-01':\n        value: 13.51\n"
    )
    keys = yaml.safe_load(text)["brackets"][-1]["amount"]["values"]
    assert {type(key) for key in keys} == {date, str}
    with pytest.raises(TypeError):
        max(keys)
    core = yaml.load(text, Loader=config.Loader)["brackets"][-1]["amount"]["values"]
    assert {type(key) for key in core} == {str}


def test_a_day_keyed_twice_is_refused(tmp_path, monkeypatch):
    """A quoted '2027-04-01' beside the unquoted 2027-04-01 the file holds:
    policyengine-core's loader refuses the duplicate key, and the importer,
    which loads the file with it, refuses it too."""
    text = nlw_parameter_file(
        tmp_path, monkeypatch, "      '2027-04-01':\n        value: 13.22\n"
    )
    for read in (
        lambda: yaml.load(text, Loader=config.Loader),
        lambda: read_level_anchor(NLW_SPEC),
    ):
        with pytest.raises(yaml.YAMLError, match="duplicate key '2027-04-01'"):
            read()


def test_a_day_spelled_twice_is_refused(tmp_path, monkeypatch):
    """2028-04 and 2028-04-01 after the file's last rate: two keys for 1
    April 2028. policyengine-core refuses them from 3.49.27, where it read
    them as two values before, and the importer, which reads the values as
    core does, refuses the file rather than choose between them."""
    text = nlw_parameter_file(
        tmp_path,
        monkeypatch,
        "      2028-04:\n        value: 13.5\n      2028-04-01:\n        value: 13.51\n",
    )
    for read in (
        lambda: ParameterNode("", data={"wage": yaml.load(text, Loader=config.Loader)}),
        lambda: read_level_anchor(NLW_SPEC),
    ):
        with pytest.raises(
            ParameterParsingError, match="Duplicate instant '2028-04-01'"
        ):
            read()


def test_a_table_level_the_file_rounds_to_its_rate_projects_from_the_file():
    """£13.210001 for 2027, the year the parameter file sets £13.21, and an
    estimate of £13.595001 for 2028. From the table's unrounded 2027 level
    the ratio, 0.029145, would reach £13.60; the model projects from the
    file's £13.21, where that growth reaches £13.59. The importer writes
    0.029148, and the model projects £13.60."""
    workbook = nlw_workbook(nlw_rows((13.210001, 13.595001), 2027, 2027))
    assert compute_level_growth(workbook)[NLW_PATH].values == {2028: 0.029145}
    values, wages = projected_from_committed(workbook)
    assert model_wages({**values, 2028: 0.029145}, 2027, 13.21)[2028] == (
        pytest.approx(13.59, abs=1e-9)
    )
    assert values[2028] == 0.029148
    assert wages[2028] == pytest.approx(13.60, abs=1e-9)


def test_a_table_that_disagrees_with_the_rate_set_is_refused():
    """The real Table 1.13 with £13.22 for 2027, the year the parameter file
    sets £13.21: the OBR and the file disagree about a rate the government
    has set, so the importer refuses the table and names both figures."""
    with pytest.raises(
        ValueError,
        match=r"the OBR's 2027 level, 13\.22, differs to the nearest 0\.01 from "
        r"13\.21, the rate gov\.hmrc\.minimum_wage\.non_apprentice holds from "
        r"2027-04-01",
    ):
        projected_from_committed(edit_real_table_1_13({"J5": 13.22}))


def test_a_table_that_starts_after_the_files_rate_projects_its_first_year():
    """The OBR publishes £13.51 for 2028 and £13.85 for 2029, from the year
    after the parameter file's £13.21 for 2027. With no 2027 level, the
    importer has no ratio into 2028: the model carries £13.21 to 2028
    through the growth the importer keeps, 0.022984, and projects £13.51,
    the OBR's penny. The importer writes the ratio into 2029, and the model
    projects £13.85."""
    workbook = nlw_workbook(nlw_rows((13.51, 13.85), 2028, 2028))
    assert compute_level_growth(workbook)[NLW_PATH].values == {2029: 0.025167}
    values, wages = projected_from_committed(workbook)
    assert values[2028] == OCTOBER_2026_NLW_GROWTH[2028]
    assert values[2029] == 0.025167
    assert [wages[2028], wages[2029]] == pytest.approx([13.51, 13.85], abs=1e-9)


def test_a_first_level_the_files_growth_misses_is_refused():
    """£13.55 for 2028, the table's first year, after the parameter file's
    £13.21 for 2027: the growth the importer keeps for 2028 takes £13.21 to
    £13.51, and no earlier level in the table sets a growth into 2028 that
    could reach £13.55. The importer refuses the table and names the year,
    the OBR's level, the projected rate and the file's rate."""
    workbook = nlw_workbook(nlw_rows((13.55, 13.85), 2028, 2028))
    with pytest.raises(
        ValueError,
        match=r"^national_living_wage: the OBR publishes Table 1\.13 from 2028, "
        r"after 2027, the year of the last rate "
        r"gov\.hmrc\.minimum_wage\.non_apprentice holds: 13\.21 from "
        r"2027-04-01\. The model carries that rate to 2028 through the growth "
        r"the importer keeps and projects 13\.51, but the OBR publishes 13\.55, "
        r"which rounds to 13\.55 to the nearest 0\.01$",
    ):
        projected_from_committed(workbook)


def test_a_table_two_years_after_the_files_rate_projects_from_it():
    """The OBR publishes £13.85 for 2029 and £14.23 for 2030, from two years
    after the parameter file's £13.21 for 2027. The growth the importer
    keeps for 2028 and 2029 takes £13.21 to £13.85, the OBR's penny. The
    ratio into 2030, 0.027437, would take the model to £14.24, so the
    importer writes the growth from the model's unrounded 2029 level to
    £14.23, 0.027073, and the model projects £14.23."""
    workbook = nlw_workbook(nlw_rows((13.85, 14.23), 2029, 2029))
    assert compute_level_growth(workbook)[NLW_PATH].values == {2030: 0.027437}
    values, wages = projected_from_committed(workbook)
    assert {year: values[year] for year in (2028, 2029)} == {
        year: OCTOBER_2026_NLW_GROWTH[year] for year in (2028, 2029)
    }
    assert values[2030] == 0.027073
    assert [wages[2029], wages[2030]] == pytest.approx([13.85, 14.23], abs=1e-9)
    ratio = model_wages({**values, 2030: 0.027437}, 2027, 13.21)
    assert ratio[2030] == pytest.approx(14.24, abs=1e-9)


def nlw_comments(rendered):
    """The national_living_wage series' comment lines in a rendered file."""
    block = rendered[rendered.index("  national_living_wage:") :]
    block = block[: block.index("    metadata:")]
    return [line.strip() for line in block.split("\n") if line.strip().startswith("#")]


def test_a_comment_names_the_penny_the_model_projects():
    """The OBR's £13.525 for 2028 after £13.21 for 2027. policyengine-core
    divides by the penny first, which gives exactly 1,352.5 pennies, and
    Python's round() takes the half to the even 1,352, so the model
    projects £13.52. The comment on the estimate names £13.52, not the
    £13.53 that formatting the level to two places gives."""
    workbook = nlw_workbook(nlw_rows((13.21, 13.525), 2027, 2027))
    rendered = render_level_series_yaml(
        get_yoy_growth_path().read_text(),
        compute_level_growth(workbook),
        ("October", 2026),
    )
    assert (13.525 / 0.01, f"{13.525:.2f}") == (1352.5, "13.53")
    assert nlw_comments(rendered)[-2] == (
        "# The OBR estimates the rates for 2028: £13.21 in 2027 to £13.52 in "
        '2028 (OBR EFO October 2026, economy Table 1.13 "National Living Wage '
        '(NLW)")'
    )
    assert wages_in_the_model(rendered)[2028] == pytest.approx(13.52, abs=1e-9)


@pytest.mark.parametrize(
    "level, pennies, text",
    [
        (13.525, 1352, "13.52"),
        (13.535, 1354, "13.54"),
        (2.675, 268, "2.68"),
        (1.015, 102, "1.02"),
        (13.5250001, 1353, "13.53"),
        (1e-100, 0, "0.00"),
    ],
)
def test_level_text_writes_the_penny_check_s_penny(level, pennies, text):
    """The comment and penny check round decimal ties to the even penny,
    including £1.015, where float division falls just below 101.5."""
    assert nearest_units(level, 0.01) == pennies
    assert level_text(level, 0.01) == text


def test_a_note_a_year_after_the_files_rate_leaves_the_file_to_anchor():
    """The real table with a note that the government has set the rate up
    until 2028, a year after the parameter file's last rate, and £13.515001
    for 2028. The model still projects 2028 from the file's £13.21 for 2027,
    so the importer checks 2028 as well: it writes 0.023092, and the model
    projects £13.52. The note still labels 2028 among the rates the
    government set."""
    note = NLW_NOTE.format(set_until=2028, estimates_after=2028)
    workbook = edit_real_table_1_13({"B6": note, "K5": 13.515001})
    values, wages = projected_from_committed(workbook)
    assert values[2028] == 0.023092
    assert [wages[year] for year in range(2028, 2032)] == pytest.approx(
        [13.52, 13.85, 14.23, 14.62], abs=1e-9
    )
    rendered = render_level_series_yaml(
        get_yoy_growth_path().read_text(),
        compute_level_growth(workbook),
        ("October", 2026),
    )
    assert nlw_comments(rendered)[-3:-1] == [
        "# The government set the rates for 2021-2028: £8.72 in 2020 to £13.52 "
        'in 2028 (OBR EFO October 2026, economy Table 1.13 "National Living '
        'Wage (NLW)")',
        "# The OBR estimates the rates for 2029-2031: £13.52 in 2028 to £14.62 "
        'in 2031 (OBR EFO October 2026, economy Table 1.13 "National Living '
        'Wage (NLW)")',
    ]


def test_a_note_a_year_before_the_files_rate_leaves_the_file_to_anchor():
    """The real table with a note that the government has set the rate up
    until 2026, a year before the parameter file's last rate, and
    £14.625001 for 2031. From the table's £12.71 for 2026 the ratio,
    0.027546, would reach £14.63; the model projects from the file's £13.21
    for 2027, where it reaches £14.62. The importer writes 0.027548, and the
    model projects £14.63. The note still labels 2027 among the OBR's
    estimates."""
    note = NLW_NOTE.format(set_until=2026, estimates_after=2026)
    workbook = edit_real_table_1_13({"B6": note, "N5": 14.625001})
    values, wages = projected_from_committed(workbook)
    assert {year: values[year] for year in range(2021, 2031)} == {
        year: OCTOBER_2026_NLW_GROWTH[year] for year in range(2021, 2031)
    }
    assert values[2031] == 0.027548
    assert [wages[year] for year in range(2028, 2032)] == pytest.approx(
        [13.51, 13.85, 14.23, 14.63], abs=1e-9
    )
    rendered = render_level_series_yaml(
        get_yoy_growth_path().read_text(),
        compute_level_growth(workbook),
        ("October", 2026),
    )
    assert nlw_comments(rendered)[-2].startswith(
        "# The OBR estimates the rates for 2027-2031: £12.71 in 2026 to £14.63 in 2031"
    )


def test_a_fall_the_kept_years_hold_above_zero_is_written():
    """£13.21 for 2027 and £0.00005284 for 2028: growth of -0.999996. From 1
    in 2027 the five-decimal index would fall to 0.0, but the model's index
    starts in 2021, and the years the file keeps take it to 1.48261 by 2027,
    so it falls only to 0.00001. The importer writes the table, and the
    model projects £0.00 for 2028, the table's penny."""
    workbook = nlw_workbook(nlw_rows((13.21, 0.00005284), 2027, 2027))
    values, wages = projected_from_committed(workbook)
    assert values[2028] == -0.999996
    index = model_index(values)
    assert (index[2021], index[2027], index[2028]) == (1.0, 1.48261, 0.00001)
    assert wages[2028] == 0.0


def test_a_level_fall_that_takes_the_index_to_zero_is_refused():
    """£13.21 for 2027 and £0.000000001 for 2028: the growth rounds to -1,
    so the index the model compounds through the kept years reaches 0.0."""
    workbook = nlw_workbook(nlw_rows((13.21, 1e-9), 2027, 2027))
    with pytest.raises(
        ValueError,
        match="national_living_wage: 2028 growth of -1.0 takes the index to 0.0",
    ):
        projected_from_committed(workbook)


def test_a_level_no_six_decimal_growth_can_reach_is_refused():
    """With £5,000 set for 2024, one step of the five-decimal index moves the
    projection by about 5p, so no growth projects £5,000.02 for 2025."""
    workbook = nlw_workbook(nlw_rows((5000.0, 5000.0, 5000.02), 2023, 2024))
    written = _values(YOY_GROWTH_FIXTURE, NLW_PATH)
    kept = {date(year, 1, 1): value for year, value in written.items() if year < 2024}
    for micros in range(-100, 101):
        index = compound_model_index(
            {**kept, date(2024, 1, 1): 0.0, date(2025, 1, 1): micros / 1_000_000},
            2025,
        )
        assert projected_rate_units(index, 2024, 5000.0, 2025, 0.01) != 500002
    with pytest.raises(ValueError, match="no 2025 growth to six decimals"):
        render_nlw(workbook=workbook)


def test_a_table_needs_an_index_in_the_year_set():
    """A rate set only in the table's first year, with no earlier year kept:
    the index starts a year later, so the model has no index level to
    project that rate from."""
    workbook = nlw_workbook(nlw_rows(NLW_LEVELS, 2016, 2016))
    with pytest.raises(ValueError, match="the index starts in 2017, after 2016"):
        render_nlw(EARLY_EARNINGS_FIXTURE, workbook)


def test_a_table_renders_as_far_as_the_model_builds_the_index():
    """A table running to 2040, rendered into the committed file: where the
    model's own builder ends the index before 2040, the importer refuses the
    table; otherwise it writes it, and the model projects each estimate
    after the £10.50 set for 2037 to the table's penny."""
    workbook = nlw_workbook(nlw_rows(NLW_LEVELS, 2036, 2037))
    committed = get_yoy_growth_path().read_text()
    anchor = LevelAnchor(date(2037, 4, 1), 10.5, NLW_UPRATING)
    horizon = max(build_model_index(committed, NLW_PATH))
    render = partial(
        render_level_series_yaml,
        committed,
        compute_level_growth(workbook),
        ("October", 2026),
        {NLW_PATH: anchor},
    )
    if horizon < 2040:
        with pytest.raises(
            ValueError,
            match=f"the model's index ends in {horizon}, so it cannot project the 2040",
        ):
            render()
        return
    rendered = render()
    wages = uprated_wages(build_model_index(rendered, NLW_PATH), anchor)
    assert [wages[year] for year in (2038, 2039, 2040)] == pytest.approx(
        [11.0, 11.55, 12.0], abs=1e-9
    )


def test_the_series_rounds_as_the_rates_it_projects():
    """Every parameter the national living wage index uprates rounds each
    projected rate to the nearest penny, the rounding the importer checks."""
    (spec,) = import_obr_forecasts.LEVEL_SERIES_SPECS
    index = "gov.economic_assumptions.indices.obr.national_living_wage"
    found = []

    def visit(node):
        if isinstance(node, dict):
            uprating = (node.get("metadata") or {}).get("uprating")
            if uprating == index:
                found.append(None)
            elif isinstance(uprating, dict) and uprating["parameter"] == index:
                found.append(uprating.get("rounding"))
            for child in node.values():
                visit(child)
        elif isinstance(node, list):
            for child in node:
                visit(child)

    for path in (Path(__file__).parents[1] / "parameters").rglob("*.yaml"):
        if index in path.read_text():
            visit(yaml.safe_load(path.read_text()))
    assert len(found) == 6
    assert all(
        rounding == {"type": "nearest", "interval": spec.rounding} for rounding in found
    )


def test_projected_rate_rounds_a_half_penny_after_indexing():
    # £1.50 × 0.29 is exactly £0.435. Float multiplication loses the tie.
    assert projected_rate_units({2025: 1.0, 2026: 0.29}, 2025, 1.5, 2026, 0.01) == 44


@settings(max_examples=60, deadline=None, derandomize=True)
@given(
    growth=st.dictionaries(
        st.integers(2010, 2030),
        st.integers(-200_000, 300_000).map(lambda micros: micros / 1_000_000),
        min_size=1,
        max_size=12,
    ),
    offset=st.integers(0, 8),
    rate=st.floats(min_value=0.5, max_value=2000, allow_nan=False),
)
@example(growth={2010: 0.000095, 2028: 0.0}, offset=0, rate=3.0)
def test_the_importer_projects_rates_as_the_model_does(growth, offset, rate):
    """Differential, on generated series (up to 12 years from 2010 to 2030,
    each growing -20% to +30% in millionths) and rates (50p to £2,000):
    compound_model_index, compounded to where create_economic_assumption_indices
    ends the index, equals the index that builder writes from the same series
    in every year, and projected_rate_units, in pennies, equals the rate
    uprate_parameters projects with the national living wage's metadata in
    every year from the one after the rate set to the index's last."""
    model = model_index(growth)
    set_until = min(min(growth) + offset, max(model))
    index = compound_model_index(
        {date(year, 1, 1): v for year, v in growth.items()}, max(model)
    )
    assert index == model
    wages = model_wages(growth, set_until, rate)
    assert set(wages) == set(range(set_until + 1, max(model) + 1))
    for year in wages:
        units = projected_rate_units(index, set_until, rate, year, 0.01)
        # Core 3.49.8 converts the exact penny amount to float. Earlier
        # versions multiplied by a float penny, e.g. 3.0100000000000002.
        assert wages[year] in (units / 100, units * 0.01), year


def test_the_builder_decides_where_the_index_ends():
    """The importer takes the index's last year from the builder. With a
    builder that ends the index in 2026, the model has no index to project
    the default table's 2027 estimate, so the importer refuses the table;
    with one that compounds the same series to 2045, compound_model_index
    compounds to 2045 too and the importer writes it."""
    workbook = nlw_workbook()
    anchors = {NLW_PATH: table_anchor(workbook)}
    render = partial(
        render_level_series_yaml,
        YOY_GROWTH_FIXTURE,
        compute_level_growth(workbook),
        ("March", 2026),
        anchors,
    )

    def ending_in_2026(content, path):
        return {
            year: value
            for year, value in fixture_index(content, path).items()
            if year <= 2026
        }

    with pytest.raises(
        ValueError,
        match="the model's index ends in 2026, so it cannot project the 2027 level",
    ):
        render(build_index=ending_in_2026)

    def running_to_2045(content, path):
        index = fixture_index(content, path)
        values = _series(yaml.safe_load(content), path)["values"]
        assert compound_model_index(values, max(index)) == index
        return compound_model_index(values, 2045)

    assert render(build_index=running_to_2045) == render_nlw()


def test_the_importer_index_is_the_models_for_the_committed_series():
    """Differential against the model itself: for the committed
    yoy_growth.yaml, the index build_model_index reads from the model's own
    generation steps runs to the year the model's builder ends it, and
    compound_model_index compounds the same index from the committed
    series. The processed parameters of the model hold that index on
    1 January of each of those years."""
    committed = get_yoy_growth_path().read_text()
    model = build_model_index(committed, NLW_PATH)
    written = _series(yaml.safe_load(committed), NLW_PATH)["values"]
    assert compound_model_index(written, max(model)) == model
    assert min(model) == min(written).year
    processed = system.parameters.gov.economic_assumptions.indices.obr
    for year, value in model.items():
        assert processed.national_living_wage(f"{year}-01-01") == value, year


def edit_real_table_1_13(edits):
    """The real October 2026 workbook with cells of sheet 1.13 set: text as
    an inline string, a number as a number, None to empty the cell. It
    copies every other archive entry unchanged."""
    output = BytesIO()
    with ZipFile(BytesIO(REAL_TABLE_1_13)) as source, ZipFile(output, "w") as dest:
        path = _sheet_paths(source)["1.13"]
        sheet = ET.fromstring(source.read(path))
        data = sheet.find("m:sheetData", XLSX_NS)
        for ref, value in edits.items():
            number = ref.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
            row = data.find(f"m:row[@r='{number}']", XLSX_NS)
            if row is None:
                row = ET.SubElement(data, f"{{{XLSX_MAIN}}}row", r=number)
            cell = row.find(f"m:c[@r='{ref}']", XLSX_NS)
            if cell is not None:
                row.remove(cell)
            if value is None:
                continue
            cell = ET.SubElement(row, f"{{{XLSX_MAIN}}}c", r=ref)
            if isinstance(value, str):
                cell.set("t", "inlineStr")
                text = ET.SubElement(cell, f"{{{XLSX_MAIN}}}is")
                ET.SubElement(text, f"{{{XLSX_MAIN}}}t").text = value
            else:
                ET.SubElement(cell, f"{{{XLSX_MAIN}}}v").text = repr(value)
        for entry in source.infolist():
            dest.writestr(
                entry,
                ET.tostring(sheet) if entry.filename == path else source.read(entry),
            )
    return output.getvalue()


NLW_COLUMNS = "CDEFGHIJKLMN"
REAL_LAYOUT_CHANGES = {
    "retitled": (
        {"B2": "1.13 National Minimum Wage"},
        'Expected one "national living wage" table for national_living_wage; '
        "found none",
    ),
    "unit_in_pence": (
        {"C3": "pence per hour"},
        "needs the unit '£ per hour', and no other",
    ),
    "second_unit": ({"D3": "per cent"}, "needs the unit"),
    "no_unit": ({"C3": None}, "needs the unit"),
    "row_relabelled": (
        {"B5": "National Living Wage"},
        r'Expected one "national living wage \(nlw\)" row .* found 0',
    ),
    "second_row": (
        {"B7": "National Living Wage (NLW)", "C7": 9.0},
        r'Expected one "national living wage \(nlw\)" row .* found 2',
    ),
    "row_above_years": (
        {"B3": "National Living Wage (NLW)", "B5": None},
        "row above its years",
    ),
    "level_missing": ({"N5": None}, "no positive 2031 national_living_wage level"),
    "level_as_text": ({"K5": "n/a"}, "no positive 2028 national_living_wage level"),
    "level_of_zero": ({"C5": 0.0}, "no positive 2020 national_living_wage level"),
    "level_below_zero": ({"D5": -8.91}, "no positive 2021 national_living_wage level"),
    "level_without_a_year": ({"O5": 15.0}, r"no year above them: \['O'\]"),
    "year_skipped": ({"N4": 2032}, "years skip, repeat or run backwards"),
    "year_repeated": ({"N4": 2030}, "years skip, repeat or run backwards"),
    "years_backwards": ({"C4": 2031, "N4": 2020}, "years skip, repeat or run"),
    "second_row_of_years": (
        {"C8": 2020, "D8": 2021},
        "one row of years across the columns of .*; found 2",
    ),
    "labelled_row_of_years": (
        {"B4": "Calendar year"},
        "one row of years across the columns of .*; found 0",
    ),
    "no_note": ({"B6": None}, "needs one note .* found 0"),
    "second_note": (
        {"B9": NLW_NOTE.format(set_until=2027, estimates_after=2027)},
        "needs one note .* found 2",
    ),
    "note_disagrees": (
        {"B6": NLW_NOTE.format(set_until=2027, estimates_after=2028)},
        "no statement in .* that the figures beyond 2027, and no others, are OBR "
        "estimates",
    ),
    "set_beyond_the_table": (
        {"B6": NLW_NOTE.format(set_until=2035, estimates_after=2035)},
        "up until 2035, outside the table's years 2020-2031",
    ),
    "set_before_the_table": (
        {"B6": NLW_NOTE.format(set_until=2019, estimates_after=2019)},
        "up until 2019, outside the table's years 2020-2031",
    ),
    "note_sets_two_years": (
        {
            "B6": "The NLW has been set by the Government up until 2027. Figures "
            "beyond 2027 are OBR estimates. The NLW has been set by the "
            "Government up until 2028."
        },
        r"names more than one year the government has set the rate up until, "
        r"\[2027, 2028\]",
    ),
    "estimates_beyond_another_year": (
        {"B7": "Figures beyond 2028 are OBR estimates."},
        r"the OBR names \[2027, 2028\]",
    ),
    "note_denies_the_year": (
        {
            "B6": NLW_NOTE.format(set_until=2027, estimates_after=2027).replace(
                "has been set", "has not been set"
            )
        },
        "says the rate has not been set by the government up until a year",
    ),
    "note_gives_a_fiscal_year": (
        {
            "B6": "The NLW has been set by the Government up until 2027\u201328. "
            "Figures beyond 2027 are OBR estimates."
        },
        "gives '2027\u201328', not one calendar year",
    ),
    "note_gives_a_spaced_range": (
        {
            "B6": "The NLW has been set by the Government up until 2027 - 28. "
            "Figures beyond 2027 are OBR estimates."
        },
        "gives '2027 - 28', not one calendar year",
    ),
    "note_gives_a_five_digit_year": (
        {
            "B6": "The NLW has been set by the Government up until 20270. "
            "Figures beyond 2027 are OBR estimates."
        },
        "gives '20270', not one calendar year",
    ),
}


@pytest.mark.parametrize(
    "edits, message", REAL_LAYOUT_CHANGES.values(), ids=REAL_LAYOUT_CHANGES.keys()
)
def test_a_changed_layout_of_the_real_table_is_refused(edits, message):
    """The importer refuses each change to the real Table 1.13 that could
    put another row, unit or year's figure into the series, or leave the
    OBR's note without one calendar year the government has set."""
    with pytest.raises(ValueError, match=message):
        compute_level_growth(edit_real_table_1_13(edits))


@pytest.mark.parametrize(
    "edits",
    [
        {"B5": "National Living Wage (NLW)1"},
        {"B5": "National Living Wage (NLW)\u00b9"},
        {"B2": "1.13 National Living Wage\u00b2", "C3": "£ per hour\u00b3"},
    ],
    ids=["label_digit", "label_superscript", "title_and_unit_superscript"],
)
def test_a_footnote_marker_is_read_past(edits):
    """The importer reads the same table when a digit or superscript
    footnote marker follows the label's closing bracket, the title or the
    unit."""
    assert compute_level_growth(edit_real_table_1_13(edits)) == compute_level_growth(
        REAL_TABLE_1_13
    )


@pytest.mark.parametrize(
    "note",
    [
        NLW_NOTE.format(set_until=2027, estimates_after=2027),
        "The NLW has been set by the Government up until 2027 inclusive. Figures "
        "beyond 2027 are OBR estimates.",
        "The NLW has been set by the Government up until 2027, following the "
        "LPC's recommendations. Figures beyond 2027 are OBR estimates.",
        "The NLW has been set by the Government up until 2027 Figures beyond "
        "2027 are OBR estimates",
    ],
    ids=["october_2026", "inclusive", "comma", "no_full_stop"],
)
def test_an_affirmative_note_names_the_year_set(note):
    """The importer reads 2027 from each wording that says the government
    has set the rate up until 2027, the real October 2026 note among them."""
    line = compute_level_growth(edit_real_table_1_13({"B6": note}))[NLW_PATH].line
    assert line.set_until == 2027


def test_the_real_table_reads_the_same_with_no_cell_changed():
    assert compute_level_growth(edit_real_table_1_13({})) == compute_level_growth(
        REAL_TABLE_1_13
    )


def test_the_labelled_row_is_read_not_the_row_below_the_years():
    """With another rate's row between the years and the national living
    wage, the levels still come from the row labelled for it."""
    edits = {
        "B5": "National Minimum Wage (18-20)",
        **{f"{column}5": 1.0 for column in NLW_COLUMNS},
        "B7": "National Living Wage (NLW)",
        **{
            f"{column}7": float(OCTOBER_2026_NLW[2020 + i])
            for i, column in enumerate(NLW_COLUMNS)
        },
    }
    assert (
        compute_level_growth(edit_real_table_1_13(edits))[NLW_PATH].values
        == OCTOBER_2026_NLW_GROWTH
    )


NLW_BLOCK = """  national_living_wage:
    description: National living wage growth.
    # The series' own comment stays.
    values:
      # From an older table
      2021-01-01: 0.0100
      # The government set the rates for 2024-2025: £10.00 in 2023 to £11.00 in 2025 (OBR EFO March 2026, economy Table 1.13 "National Living Wage (NLW)")
      2024-01-01: 0.0500
      2025-01-01: 0.047619
      # The OBR estimates the rates for 2026-2027: £11.00 in 2025 to £12.00 in 2027 (OBR EFO March 2026, economy Table 1.13 "National Living Wage (NLW)")
      2026-01-01: 0.0500
      2027-01-01: 0.038961
      # After the OBR forecast, the importer copies average_earnings year for year
      2028-01-01: 0.0000
      2031-01-01: 0.0200
    metadata:
      unit: /1
      reference:
        - title: OBR EFO March 2026 (detailed forecast tables, economy, Table 1.13)
          href: https://obr.uk/efo/economic-and-fiscal-outlook-march-2026/
        - title: Kept
          href: https://example.com/kept
"""


def render_nlw(content=YOY_GROWTH_FIXTURE, workbook=None, release=("March", 2026)):
    """Render the national living wage from ``workbook`` (by default
    nlw_rows' table) into a test file, from the rate its note implies
    (table_anchor), with the index fixture_index builds."""
    workbook = workbook or nlw_workbook()
    return render_level_series_yaml(
        content,
        compute_level_growth(workbook),
        release,
        {NLW_PATH: table_anchor(workbook)},
        fixture_index,
    )


def test_render_writes_set_rates_estimates_then_average_earnings():
    """The renderer keeps the years before the table's second year, labels
    the rates the government set and the OBR's estimates with their end
    levels, and then copies average_earnings as the fixture holds it after
    2027 (0% from 2026, 2% from 2031), year for year. It moves only the
    first reference to the release."""
    rendered = render_nlw()
    assert LEVEL_SERIES_FIXTURE in YOY_GROWTH_FIXTURE
    assert rendered == YOY_GROWTH_FIXTURE.replace(LEVEL_SERIES_FIXTURE, NLW_BLOCK)
    assert render_nlw(rendered) == rendered


def test_the_series_lists_every_average_earnings_year_after_the_table():
    flat = FLAT_SERIES_FIXTURE.format(key="average_earnings")
    content = YOY_GROWTH_FIXTURE.replace(
        flat,
        flat.replace(
            "      2031-01-01: 0.0200\n",
            "      2031-01-01: 0.0200\n      2032-01-01: 0.0200\n"
            "      2033-01-01: 0.0300\n",
        ),
    )
    assert content != YOY_GROWTH_FIXTURE
    values = _values(render_nlw(content), NLW_PATH)
    earnings = _values(content, ("average_earnings",))
    assert {y for y in values if y > 2027} == {2028} | {y for y in earnings if y > 2027}
    for year in range(2028, 2050):
        assert _in_effect(values, year) == _in_effect(earnings, year)


def test_average_earnings_years_starts_with_the_value_in_effect():
    content = YOY_GROWTH_FIXTURE
    assert average_earnings_years(content, 2027) == {2028: 0.0, 2031: 0.02}
    assert average_earnings_years(content, 2030) == {2031: 0.02}
    assert average_earnings_years(content, 2031) == {2032: 0.02}


def test_a_series_without_a_first_reference_is_refused():
    content = YOY_GROWTH_FIXTURE.replace(
        LEVEL_SERIES_FIXTURE,
        LEVEL_SERIES_FIXTURE.split("      reference:\n")[0] + "      reference: []\n",
    )
    with pytest.raises(ValueError, match="first reference of national_living_wage"):
        render_nlw(content)


def test_main_writes_the_national_living_wage_from_the_economy_tables(tmp_path, capsys):
    yoy, _ = write_tree(tmp_path)
    assert run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy)) == 0
    # 2028 takes the 2026 average earnings this run writes (3.33%).
    assert _values(yoy.read_text(), NLW_PATH) == {
        2021: 0.01,
        2024: 0.05,
        2025: 0.047619,
        2026: 0.05,
        2027: 0.038961,
        2028: 0.0333,
        2031: 0.02,
    }
    assert "the government has set rates up until 2025" in capsys.readouterr().out


@pytest.mark.parametrize(
    "workbook, message",
    [
        (
            rebuild_workbook(make_test_xlsx(), drop={"1.13"}),
            'Expected one "national living wage" table',
        ),
        (
            rebuild_workbook(
                make_test_xlsx(),
                drop={"1.13"},
                first={"1.13": nlw_sheet({**nlw_rows(), 3: {"C": "pence per hour"}})},
            ),
            "needs the unit '£ per hour', and no other",
        ),
    ],
    ids=["no_table", "unit_in_pence"],
)
def test_main_writes_nothing_without_a_readable_table(tmp_path, workbook, message):
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_text() for path in [yoy, *gap_dir.iterdir()]}
    with pytest.raises(ValueError, match=message):
        run_main(tmp_path, workbook, "--yaml-path", str(yoy))
    assert {path: path.read_text() for path in before} == before


def test_the_summary_marks_a_growth_that_keeps_the_penny(capsys):
    """The summary main prints marks a year whose growth differs from its
    levels' ratio: £13.525001 for 2028 after the £13.21 the parameter file
    sets for 2027."""
    workbook = nlw_workbook(nlw_rows((13.21, 13.525001000000001), 2027, 2027))
    growth = import_obr_forecasts.penny_preserving_level_growth(
        EARLY_EARNINGS_FIXTURE, compute_level_growth(workbook)
    )
    import_obr_forecasts.print_level_summary(growth)
    assert (
        "2028: 0.023848 (the importer moves it off the levels' ratio, which "
        "projects another penny)" in capsys.readouterr().out
    )


def test_main_can_leave_the_national_living_wage_alone(tmp_path):
    yoy, _ = write_tree(tmp_path)
    no_table = rebuild_workbook(make_test_xlsx(), drop={"1.13"})
    assert (
        run_main(
            tmp_path,
            no_table,
            "--yaml-path",
            str(yoy),
            "--skip-national-living-wage",
        )
        == 0
    )
    content = yoy.read_text()
    assert "2026-01-01: 0.0248" in content
    assert LEVEL_SERIES_FIXTURE in content


NLW_CHANGES = st.floats(min_value=-0.05, max_value=0.10, allow_nan=False)


def earnings_fixture(rate):
    """The fixture with average_earnings from 2010, so a table ending in any
    year has a long-run path after it, at ``rate`` where it holds 2%."""
    flat = FLAT_SERIES_FIXTURE.format(key="average_earnings")
    early = flat.replace("2024-01-01", "2010-01-01").replace("0.0200", f"{rate:.4f}")
    return YOY_GROWTH_FIXTURE.replace(flat, early)


EARLY_EARNINGS_FIXTURE = earnings_fixture(0.02)


@settings(max_examples=60, deadline=None, derandomize=True)
@given(
    first_level=st.floats(min_value=5, max_value=20, allow_nan=False),
    changes=st.lists(NLW_CHANGES, min_size=1, max_size=11),
    first_year=st.integers(2015, 2027),
    set_offset=st.integers(0, 11),
)
# £13.525001 for 2028: its ratio to the £13.21 set for 2027 projects £13.52.
@example(
    first_level=13.21,
    changes=[0.023845647236941714],
    first_year=2027,
    set_offset=0,
)
# Exactly £13.525 for 2028: policyengine-core rounds 1352.5 pennies to 1352.
@example(
    first_level=13.21,
    changes=[0.023845571536714447],
    first_year=2027,
    set_offset=0,
)
def test_the_model_projects_the_published_levels_to_the_penny(
    first_level, changes, first_year, set_offset
):
    """For generated tables like the national living wage's (£5 to £20 in
    the first year, from 2015 to 2027, then up to 11 more years, each
    changing by -5% to +10%), with the rate set in a year the series' index
    covers rounded to the penny as a parameter file holds it: the importer
    reads each year's growth as its level over the year before's, to six
    decimals; the years up to the one the note names fall under the rates
    set and the rest under the OBR's estimates; the index the model
    compounds from the written series exceeds zero; and from the rate set,
    the model projects every later level to its penny, as policyengine-core
    rounds it. The importer writes another growth only for an estimate whose
    ratio, after the years before as written, projects another penny.
    (test_a_table_needs_an_index_in_the_year_set covers a rate set before
    the index starts.)"""
    levels = [first_level]
    for change in changes:
        levels.append(levels[-1] * (1 + change))
    years = range(first_year, first_year + len(levels))
    published = dict(zip(years, levels))
    kept = _values(EARLY_EARNINGS_FIXTURE, NLW_PATH)
    start = min([year for year in kept if year < years[1]] + [years[1]])
    set_until = min(max(first_year, start) + set_offset, years[-1])
    workbook = nlw_workbook(nlw_rows(tuple(levels), first_year, set_until))
    growth = compute_level_growth(workbook)[NLW_PATH]
    assert growth.line.levels == published
    ratios = {
        year: round(published[year] / published[year - 1] - 1, 6) + 0.0
        for year in years[1:]
    }
    assert growth.values == ratios

    rendered = render_nlw(EARLY_EARNINGS_FIXTURE, workbook)
    values = _values(rendered, NLW_PATH)
    assert all(level > 0 for level in model_index(values).values())
    rate = table_anchor(workbook).rate
    wages = model_wages(values, set_until, rate)

    for year in years:
        if year > set_until:
            assert wages[year] == pytest.approx(penny(published[year]), abs=1e-9)
    for year in years[1:]:
        if values[year] != ratios[year]:
            event("an estimate's growth changed")
            assert year > set_until
            ratio_wages = model_wages({**values, year: ratios[year]}, set_until, rate)
            assert ratio_wages[year] != pytest.approx(penny(published[year]), abs=1e-9)

    kind = None
    block = rendered[rendered.index("  national_living_wage:") :]
    for line in block.split("\n")[: block.split("\n").index("    metadata:")]:
        if line.strip().startswith("# The government set the rates for"):
            kind = "set"
        elif line.strip().startswith("# The OBR estimates the rates for"):
            kind = "estimate"
        elif line.strip().startswith("# After the OBR forecast"):
            kind = None
        elif (match := import_obr_forecasts.VALUE_LINE_RE.match(line)) and int(
            match.group(1)
        ) in growth.values:
            year = int(match.group(1))
            assert kind == ("set" if year <= set_until else "estimate"), year


@settings(max_examples=40, deadline=None, derandomize=True)
@given(
    set_year=st.integers(2021, 2029),
    gap=st.integers(1, 3),
    pennies=st.integers(500, 2000),
    changes=st.lists(NLW_CHANGES, min_size=1, max_size=6),
    miss=st.sampled_from((0, 0, 1, -1)),
    jitter=st.floats(min_value=-0.0045, max_value=0.0045, allow_nan=False),
)
def test_a_table_after_the_rate_set_keeps_every_penny(
    set_year, gap, pennies, changes, miss, jitter
):
    """The test generates an anchor rate of £5 to £20 in a year from 2021
    to 2029, and a first table level 1 to 3 years later, followed by 1 to
    6 levels changing by -5% to +10%. The model carries the rate to the
    table's first year through the growth the importer keeps. The test
    puts the first level within 0.45p of the penny the model projects
    there, or a penny above or below it. The importer accepts the
    table only where the first level rounds to that penny, and the model
    then projects every later level to its penny too. Otherwise it refuses
    the table and names the table's first year."""
    anchor = LevelAnchor(date(set_year, 4, 1), pennies / 100, NLW_UPRATING)
    first_year = set_year + gap
    kept = {
        year: value
        for year, value in _values(EARLY_EARNINGS_FIXTURE, NLW_PATH).items()
        if year <= first_year
    }
    # The index to the table's first year depends only on the kept growth;
    # a 2039 entry runs it past the table on any builder.
    carried = uprated_wages(model_index({**kept, 2039: 0.0}), anchor)[first_year]
    levels = [carried + miss / 100 + jitter]
    for change in changes:
        levels.append(levels[-1] * (1 + change))
    workbook = nlw_workbook(nlw_rows(tuple(levels), first_year, first_year))
    render = partial(
        render_level_series_yaml,
        EARLY_EARNINGS_FIXTURE,
        compute_level_growth(workbook),
        ("March", 2026),
        {NLW_PATH: anchor},
        fixture_index,
    )
    if miss:
        event("refused: the first level")
        with pytest.raises(
            ValueError,
            match=f"the OBR publishes Table 1.13 from {first_year}, after {set_year}",
        ):
            render()
        return
    try:
        rendered = render()
    except ValueError as error:
        event("refused: a later level")
        assert "growth to six decimals" in str(error), error
        return
    event("written")
    wages = uprated_wages(fixture_index(rendered, NLW_PATH), anchor)
    for offset, level in enumerate(levels):
        assert wages[first_year + offset] == pytest.approx(penny(level), abs=1e-9), (
            first_year + offset
        )


def test_a_tail_that_rounds_the_level_index_to_zero_is_refused():
    """Growth through the table keeps the index above zero; the falling
    average_earnings tail then takes the index the builder writes to zero
    in 2031, so the importer refuses the render."""
    workbook = nlw_workbook(nlw_rows((10.0, 10.0, 0.0001), 2023, 2023))
    render_nlw(workbook=workbook)
    flat = FLAT_SERIES_FIXTURE.format(key="average_earnings")
    content = YOY_GROWTH_FIXTURE.replace(flat, flat.replace("0.0200", "-0.5100"))
    assert content != YOY_GROWTH_FIXTURE
    with pytest.raises(
        ValueError,
        match="^national_living_wage: the model's index reaches 0.0 in 2031 at five "
        "decimals, so from 2031 the model projects no rate above zero from an "
        "earlier year's rate$",
    ):
        render_nlw(content, workbook)


def falling_after_2028(content):
    """``content`` with average_earnings falling 51% a year after 2028."""
    lines = content.split("\n")
    start, end = import_obr_forecasts._series_block(lines, ("obr", "average_earnings"))
    first, last = import_obr_forecasts._yaml_block(lines, "values", 4, start, end)

    def falls(number, line):
        match = import_obr_forecasts.VALUE_LINE_RE.match(line)
        return first < number < last and match and int(match.group(1)) > 2028

    falling = "\n".join(
        line.split(":", 1)[0] + ": -0.5100" if falls(number, line) else line
        for number, line in enumerate(lines)
    )
    assert falling != content
    return falling


def test_the_index_guard_ends_where_the_builder_ends_the_index():
    """The importer computes growth of 0.02271 from £13.21 for 2027 and
    £13.51 for 2028. The test sets average_earnings to fall 51% a year
    after 2028. It compounds the finished series through 2074, where its
    index reaches zero in 2045. Where the model's builder ends the index before 2045 (in 2039 on this branch),
    the model's index stays above zero: the importer writes the series, and
    the model projects £13.51 for 2028. Where the builder runs the index
    to 2045 or later, the importer refuses the series and names 2045, the
    year the model's own index reaches zero."""
    content = falling_after_2028(get_yoy_growth_path().read_text())
    growth = compute_level_growth(nlw_workbook(nlw_rows((13.21, 13.51), 2027, 2027)))
    render = partial(render_level_series_yaml, content, growth, ("October", 2026))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            import_obr_forecasts, "check_level_index_in_model", lambda *_: None
        )
        unchecked = render()
    written = _values(unchecked, NLW_PATH)
    assert written[2028] == 0.02271
    to_2074 = compounded(written, 2074)
    assert min(year for year, value in to_2074.items() if value <= 0) == 2045
    model = build_model_index(unchecked, NLW_PATH)
    assert model == {year: to_2074[year] for year in model}
    if max(model) < 2045:
        assert all(value > 0 for value in model.values())
        assert render() == unchecked
        wages = uprated_wages(model, read_level_anchor(NLW_SPEC))
        assert wages[2028] == pytest.approx(13.51, abs=1e-9)
        return
    with pytest.raises(
        ValueError,
        match="^national_living_wage: the model's index reaches 0.0 in 2045 at five "
        "decimals, so from 2045 the model projects no rate above zero from an "
        "earlier year's rate$",
    ):
        render()


def test_a_finished_index_that_overflows_is_refused():
    """£0.00001 for 2027 and £1.7e303 for 2028 give finite growth, 1.7e308.
    In the committed file the kept years take the index above 1 by 2027, so
    that growth takes it to infinity in 2028: the importer refuses the
    table, and the check on the model's own index refuses the finished
    series it would write, where uprate_parameters could not round the
    2028 rate."""
    workbook = nlw_workbook(nlw_rows((1e-5, 1.7e303), 2027, 2027))
    growth = compute_level_growth(workbook)[NLW_PATH]
    assert math.isfinite(growth.values[2028]) and growth.values[2028] > 1e308
    committed = get_yoy_growth_path().read_text()
    finished = {
        **{
            date(year, 1, 1): value
            for year, value in _values(committed, NLW_PATH).items()
            if year < 2028
        },
        date(2028, 1, 1): growth.values[2028],
        **{
            date(year, 1, 1): value
            for year, value in average_earnings_years(committed, 2028).items()
        },
    }
    content = yaml.safe_load(committed)
    content["obr"]["national_living_wage"]["values"] = finished
    with pytest.raises(
        ValueError,
        match="^national_living_wage: the model's index reaches inf in 2028 at five "
        "decimals, so policyengine-core's uprate_parameters cannot round the "
        "rate it projects for 2028$",
    ):
        import_obr_forecasts.check_level_index_in_model(
            yaml.safe_dump(content, sort_keys=False), NLW_PATH, growth
        )
    with pytest.raises(
        ValueError,
        match=r"national_living_wage: 2028 growth of 1\.7e\+308 takes the index "
        "to inf",
    ):
        render_level_series_yaml(committed, {NLW_PATH: growth}, ("October", 2026))


def test_growth_past_every_float_is_refused():
    with pytest.raises(ValueError, match="growth of inf, which the importer cannot"):
        compute_level_growth(nlw_workbook(nlw_rows((1e-300, 1e300), 2023, 2023)))


# Levels whose ratios stay within a float: the index tracks each level over
# the first, at most 1e300, so only a fall can stop it.
TINY_TO_HUGE = st.one_of(
    st.floats(min_value=0.01, max_value=1, allow_nan=False),
    st.floats(min_value=1e-9, max_value=1e9, allow_nan=False),
    st.floats(min_value=1e-100, max_value=1e-50, allow_nan=False),
    st.floats(min_value=1e50, max_value=1e200, allow_nan=False),
)


@settings(max_examples=60, deadline=None, derandomize=True)
@given(
    levels=st.lists(TINY_TO_HUGE, min_size=2, max_size=8),
    earnings=st.sampled_from((0.02, -0.51)),
)
# A fall to a thousandth keeps the index above zero through the table; the
# falling tail then takes the finished index to zero in 2037.
@example(levels=[1.0, 0.001], earnings=-0.51)
# A flat table, then the falling tail: compounded to 2074, the finished
# index reaches zero in 2047, after the year this branch's builder ends it.
@example(levels=[1.0, 1.0], earnings=-0.51)
def test_a_written_level_series_keeps_every_index_positive(levels, earnings):
    """For generated positive levels (2 to 8 years from 2023, drawn from
    TINY_TO_HUGE) and an average_earnings tail rising 2% or falling 51% a
    year: the importer refuses the render exactly when the five-decimal
    index the model compounds through the written series (the years the
    importer keeps before the table, the table's six-decimal growth, then
    average_earnings) reaches zero or infinity by the year the builder ends
    the index. It names the table year where the index first does so, or
    the later year where the model's index does. When it writes the series,
    the model's index equals that index in every year the model builds. The
    property leaves the penny check out, as levels this far apart rarely
    round to a penny the index can reach."""
    content = earnings_fixture(earnings)
    workbook = nlw_workbook(nlw_rows(tuple(levels), 2023, 2023))
    values = {
        2023 + i: round(levels[i] / levels[i - 1] - 1, 6) + 0.0
        for i in range(1, len(levels))
    }
    assert compute_level_growth(workbook)[NLW_PATH].values == values
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            import_obr_forecasts,
            "penny_preserving_growth",
            lambda _, series, *__: series,
        )
        with pytest.MonkeyPatch.context() as unchecked_patch:
            for check in ("check_level_index", "check_level_index_in_model"):
                unchecked_patch.setattr(import_obr_forecasts, check, lambda *_: None)
            unchecked = render_nlw(content, workbook)
        written = _values(unchecked, NLW_PATH)
        finished = compounded(written, max(fixture_index(unchecked, NLW_PATH)))
        failed = [
            year
            for year, level in finished.items()
            if not (math.isfinite(level) and level > 0)
        ]
        try:
            rendered = render_nlw(content, workbook)
        except ValueError as error:
            assert failed, error
            if failed[0] in values:
                event("refused: table")
                assert f"{failed[0]} growth of {values[failed[0]]} takes the index" in (
                    str(error)
                )
            else:
                event("refused: finished series")
                assert (
                    f"the model's index reaches {finished[failed[0]]} in {failed[0]}"
                    in str(error)
                )
            return
    event("written")
    assert not failed
    assert rendered == unchecked
    model = model_index(written)
    assert {year: finished[year] for year in model} == model


# Alcohol and tobacco clearances per head (#2596): Tables 4.11 and 4.12 (3.11
# and 3.12 to March 2026), whose growth over ons.population growth projects
# the household quantity inputs.

CLEARANCE_SPECS = {spec.path[-1]: spec for spec in CLEARANCE_SERIES_SPECS}
# ons.population as POPULATION_FIXTURE holds it, in effect in each year.
FIXTURE_POPULATION = {2024: 0.01, 2025: 0.01, 2026: 0.02, 2027: 0.02, 2030: -0.005}


def test_clearance_lines_are_read_from_their_own_tables():
    """Each line comes from its clearance table, in its unit, not from the
    receipts table below Table 3.12 under the same labels."""
    current = read_workbook_sheets(make_receipts_xlsx())
    previous = read_workbook_sheets(make_previous_receipts_xlsx())
    for key, spec in CLEARANCE_SPECS.items():
        line = find_receipts_line(current, spec)
        before = find_receipts_line(previous, spec)
        table = "3.11" if "tobacco" in spec.path[1] else "3.12"
        assert (line.table, before.table) == (table, table)
        assert line.levels == dict(zip((2024, 2025, 2026), CLEARANCE_LEVELS[key]))
        assert before.levels[2023] == PREVIOUS_CLEARANCE_LEVELS[key][0]
        assert (line.outturn_years, before.outturn_years) == ({2024}, {2023})
    assert find_receipts_line(current, CLEARANCE_SPECS["wine"]).label == "Wine"


def test_clearance_growth_is_per_head_of_the_population_the_file_holds():
    """The importer writes each year's value as one plus the clearances'
    growth, over one plus that year's ons.population growth in the file it
    writes, minus one; after the forecast it holds the clearances flat and
    writes 1 / (1 + population) - 1."""
    rendered = render()
    for key, path in CLEARANCE_PATHS.items():
        published = {
            2023: PREVIOUS_CLEARANCE_LEVELS[key][0],
            **dict(zip((2024, 2025, 2026), CLEARANCE_LEVELS[key])),
        }
        expected = {
            year: round(
                published[year]
                / published[year - 1]
                / (1 + _in_effect(FIXTURE_POPULATION, year))
                - 1,
                6,
            )
            for year in (2024, 2025, 2026)
        }
        assert _values(rendered, path) == {
            2023: 0.0,
            **expected,
            2027: round(1 / 1.02 - 1, 6),
            2030: round(1 / 0.995 - 1, 6),
        }, key
    # Cigarettes fall 10% a year, 10.9% per head once population grows 1%.
    assert _values(rendered, CLEARANCE_PATHS["cigarettes"])[2025] == -0.108911


def test_clearance_comments_and_references_name_both_efos_and_the_population():
    rendered = render()
    block = rendered[rendered.index("      cigarettes:") :]
    block = block[: block.index("      hand_rolling_tobacco:")]
    assert (
        "          # Base year, which every run keeps\n"
        "          2023-01-01: 0.0000\n"
        "          # Outturn (2024-25 over 2023-24) from OBR EFO March 2026 over "
        'March 2025, receipts Table 3.11 "Cigarette clearances (million '
        'sticks)"; per head: clearance growth over one plus ons.population '
        "growth\n"
    ) in block
    assert (
        "          # Beyond the OBR forecast: clearances held flat: "
        "1 / (1 + ons.population growth) - 1\n"
        # Per head the series falls while population grows and rises once it
        # falls (2030 in the fixture).
        "          2027-01-01: -0.019608\n"
        "          2030-01-01: 0.005025\n"
    ) in block
    references = _series(yaml.safe_load(rendered), CLEARANCE_PATHS["wine"])["metadata"][
        "reference"
    ]
    assert [reference["title"] for reference in references] == [
        "OBR EFO March 2026 (detailed forecast tables, receipts, Table 3.12)",
        "OBR EFO March 2025 (detailed forecast tables, receipts, Table 3.12; "
        "2023-24 outturn)",
    ]


TOBACCO_TITLE = {"B": "4.11 Tobacco clearances"}
TOBACCO_HEADER = [
    {"C": "Outturn", "D": "Forecast"},
    {"C": "2025-26", "D": "2026-27"},
]


def test_a_cigarette_line_in_another_unit_is_not_read():
    # The OBR states the unit in the cigarette label, so a new unit renames
    # the row.
    rows = [TOBACCO_TITLE, *TOBACCO_HEADER]
    rows.append({"B": "Cigarette clearances (billion sticks)", "C": "12", "D": "11"})
    with pytest.raises(ValueError, match="found none"):
        find_receipts_line({"4.11": rows}, CLEARANCE_SPECS["cigarettes"])


def test_an_alcohol_table_in_another_unit_is_refused_before_any_write(tmp_path):
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_bytes() for path in [yoy, *gap_dir.iterdir()]}
    note = "Note: All clearances are in millions of litres of alcohol."
    receipts = make_receipts_xlsx(alcohol_note=note)
    with pytest.raises(ValueError, match=re.escape(f"not read: {note!r} in column B")):
        run_main(tmp_path, make_test_xlsx(), "--yaml-path", str(yoy), receipts=receipts)
    assert {path: path.read_bytes() for path in before} == before


def test_a_clearance_spec_needs_a_read_unit_cell_and_takes_no_rates_or_outturn():
    spec = CLEARANCE_SPECS["wine"]
    with pytest.raises(ValueError, match="needs the cell that states its unit"):
        ClearanceSeriesSpec(path=("per_capita", "x"), title=ALCOHOL_CLEARANCES, row="r")
    with pytest.raises(ValueError, match=r"texts lack '\(tonnes\)'"):
        replace(spec, unit_cell="(tonnes)")
    # Each table's list holds its own cells.
    with pytest.raises(ValueError, match="texts lack 'cigarette clearances"):
        replace(spec, unit_cell=CLEARANCE_SPECS["cigarettes"].unit_cell)
    with pytest.raises(ValueError, match="needs the cell that states its unit"):
        replace(spec, title="alcohol receipts forecasts")
    with pytest.raises(ValueError, match="takes no rates"):
        replace(spec, rates=GAMBLING_SPECS[0].rates)
    with pytest.raises(ValueError, match="takes no rates"):
        replace(spec, outturn=GAMBLING_SPECS[0].outturn)


def test_real_october_2026_clearance_series():
    """Check the committed series by hand: the real October 2026 Tables
    4.11 and 4.12 over the real March 2026 Tables 3.11 and 3.12, per head of
    the committed ons.population."""
    population = population_growth(get_yoy_growth_path().read_text())
    assert (population[2025], population[2026]) == (0.0033, 0.002)
    growth = compute_receipts_growth(
        REAL_OCTOBER_2026_RECEIPTS,
        REAL_RECEIPTS[2026],
        specs=CLEARANCE_SERIES_SPECS,
    )
    per_head = {
        path[-1]: per_head_growth(series, population).values
        for path, series in growth.items()
    }
    # Cigarettes: 2025-26 outturn (October 2026) over 2024-25 outturn (March
    # 2026), 10.0% fewer sticks, 10.3% fewer per head.
    assert per_head["cigarettes"][2025] == round(
        12224.568453264392 / 13578.199084269218 / 1.0033 - 1, 6
    )
    assert per_head["cigarettes"][2025] == -0.102653
    assert per_head["hand_rolling_tobacco"][2025] == -0.17412
    # Beer and cider: 2026-27 over 2025-26, both from October 2026.
    assert per_head["beer_and_cider"][2026] == round(
        2069.8474469367434 / 2108.7303043893562 / 1.002 - 1, 6
    )
    committed = get_yoy_growth_path().read_text()
    for key, values in per_head.items():
        assert sorted(values) == list(range(2025, 2032)), key
        stored = _values(committed, CLEARANCE_PATHS[key])
        assert stored[2024] == 0.0
        assert {year: stored[year] for year in values} == values, key


def test_a_population_change_moves_the_per_head_series_once_the_importer_reruns():
    """Editing ons.population leaves every per-head series as the importer
    wrote it for the old population, so from 2026 the weighted cigarette
    total runs 1.003 / 1.002 = 1.000998 times the clearances' path, and the
    byte-for-byte test fails until someone reruns the importer. Rerunning
    rewrites each per-head series' 2026 value, the six clearance series and
    the seven gambling bases alike, and nothing else."""
    committed = get_yoy_growth_path().read_text()
    edited = committed.replace(
        "      2026-01-01: 0.0020\n      2027-01-01: 0.0013\n",
        "      2026-01-01: 0.0030\n      2027-01-01: 0.0013\n",
    )
    assert population_growth(edited)[2026] == 0.003
    for path in ALL_RECEIPTS_PATHS.values():
        assert _values(edited, path) == _values(committed, path), path
    levels = [float(level) for level in OCTOBER_2026_CLEARANCES["cigarettes"]]
    cigarettes = _values(edited, CLEARANCE_PATHS["cigarettes"])[2026]
    weighted = (1 + cigarettes) * 1.003 / (levels[1] / levels[0])
    assert weighted == pytest.approx(1.003 / 1.002, abs=1e-6)
    assert round(1.003 / 1.002, 6) == 1.000998

    rendered = render(
        edited,
        current=REAL_OCTOBER_2026_RECEIPTS,
        previous=REAL_RECEIPTS[2026],
        **COMMITTED_RELEASES,
    )
    growth = compute_receipts_growth(REAL_OCTOBER_2026_RECEIPTS, REAL_RECEIPTS[2026])
    moved = set()
    for path in ALL_RECEIPTS_PATHS.values():
        before, after = _values(committed, path), _values(rendered, path)
        if growth[path].spec.per_head:
            assert after[2026] == round(growth[path].ratios[2026] / 1.003 - 1, 6)
            assert after[2026] != before[2026]
            assert {y: v for y, v in after.items() if y != 2026} == {
                y: v for y, v in before.items() if y != 2026
            }
            moved.add(path)
        else:
            assert after == before, path
    assert moved == set(CLEARANCE_PATHS.values()) | set(GAMBLING_PATHS.values())
    assert len(moved) == 13


CLEARANCE_LEVEL = st.floats(min_value=1, max_value=20_000, allow_nan=False)
# A year's clearances from half to twice the year before's, so the index stays
# well above the five decimals the model rounds it to.
CLEARANCE_GROWTH = st.floats(min_value=0.5, max_value=2, allow_nan=False)
POPULATION_GROWTH = st.floats(min_value=-0.02, max_value=0.03, allow_nan=False).map(
    lambda value: round(value, 4)
)


@settings(max_examples=40, deadline=None, derandomize=True)
@given(years=st.integers(2, 7), data=st.data())
def test_rendered_clearances_grow_the_weighted_total_with_the_clearances(years, data):
    """For any clearances and population growth: in every year the household
    quantity's growth times the household weight's growth equals the
    clearances' growth, to the series' six decimals, and equals 1 after the
    forecast; the series stays above -100%, so its index stays positive; a
    second run changes nothing."""
    base, levels = {}, {}
    for key in CLEARANCE_LEVELS:
        level = data.draw(CLEARANCE_LEVEL)
        base[key] = (level,)
        series = []
        for _ in range(years):
            level *= data.draw(CLEARANCE_GROWTH)
            series.append(level)
        levels[key] = tuple(series)
    population = {
        year: data.draw(POPULATION_GROWTH, label=f"population {year}")
        for year in range(2024, 2036)
    }
    content = YOY_GROWTH_FIXTURE.replace(
        POPULATION_FIXTURE,
        "ons:\n  population:\n    values:\n"
        + "".join(
            f"      {year}-01-01: {format_growth(value)}\n"
            for year, value in population.items()
        ),
    )
    current = make_receipts_xlsx(clearance_levels=levels)
    previous = make_previous_receipts_xlsx(clearance_levels=base)
    rendered = render(content, current=current, previous=previous)
    last = 2024 + years - 1
    for key, path in CLEARANCE_PATHS.items():
        values = _values(rendered, path)
        published = {
            2023: base[key][0],
            **dict(zip(range(2024, last + 1), levels[key])),
        }
        for year in range(2024, 2036):
            growth = _in_effect(values, year)
            assert growth > -1
            weighted = (1 + growth) * (1 + population[year])
            target = published[year] / published[year - 1] if year <= last else 1
            # Six-decimal rounding moves the product by at most 5e-7 times
            # one plus the population growth.
            assert abs(weighted - target) <= 5e-7 * (1 + population[year]) + 1e-12
        assert values[2023] == 0.0
    assert render(rendered, current=current, previous=previous) == rendered


# A unit beside a line must stop the run: the importer would otherwise read
# the line's values in the unit another cell states.


def mixed_unit_workbook(rows):
    """Build a one-sheet workbook of inline strings."""
    table = rows[0]["B"].split()[0]
    return make_workbook(
        {
            table: make_sheet(
                {
                    number: [
                        make_inline_cell(f"{column}{number}", str(value))
                        for column, value in row.items()
                    ]
                    for number, row in enumerate(rows, start=1)
                }
            )
        }
    )


def test_a_unit_beside_a_clearance_line_is_refused_not_borrowed():
    """The previous release holds other tobacco in thousand kg, the current
    one in kg in a cell beside the line, while its non-cigarette total still
    states thousand kg. Read as one unit, the line has growth of 999.0; the
    importer refuses it."""
    previous = mixed_unit_workbook(
        [
            {"B": "3.11 Tobacco clearances"},
            {"C": "Outturn"},
            {"C": "2024-25"},
            {"B": "Non-cigarette clearances ('000s kg)", "C": 4000},
            {"B": "of which:"},
            {"B": "Other tobacco products", "C": 600},
        ]
    )
    current = mixed_unit_workbook(
        [
            {"B": "4.11 Tobacco clearances"},
            {"D": "Outturn", "E": "Forecast"},
            {"D": "2025-26", "E": "2026-27"},
            {"B": "Non-cigarette clearances ('000s kg)", "D": 4000, "E": 3900},
            {"B": "of which:"},
            {"B": "Other tobacco products", "C": "kg", "D": 600000, "E": 570000},
        ]
    )
    spec = CLEARANCE_SPECS["other_tobacco_products"]
    with pytest.raises(ValueError, match="not read: 'kg' in column C"):
        compute_receipts_growth(current, previous, specs=(spec,))
    # Without the kg cell the same layout reads.
    reconciled = mixed_unit_workbook(
        [
            {"B": "4.11 Tobacco clearances"},
            {"D": "Outturn", "E": "Forecast"},
            {"D": "2025-26", "E": "2026-27"},
            {"B": "Non-cigarette clearances ('000s kg)", "D": 4000, "E": 3900},
            {"B": "of which:"},
            {"B": "Other tobacco products", "D": 600, "E": 570},
        ]
    )
    growth = compute_receipts_growth(reconciled, previous, specs=(spec,))[spec.path]
    assert growth.values == {2025: 0.0, 2026: -0.05}
    assert per_head_growth(growth, {2025: 0.01, 2026: 0.01}).values[2025] == round(
        1 / 1.01 - 1, 6
    )


def test_a_unit_note_beside_a_receipts_line_is_refused():
    """The importer refuses a cell beside a pound line's label and values too:
    a "£ million" cell there would put its values in another magnitude."""
    rows = [
        {"B": "4.7 Property transactions taxes: receipts by sector"},
        {"C": "£ billion"},
        {"C": "Outturn", "D": "Forecast"},
        {"C": "2025-26", "D": "2026-27"},
        {
            "B": "SDLT from residential property",
            "C": "11.5",
            "D": "12.0",
            "E": "£ million",
        },
    ]
    spec = next(spec for spec in RECEIPTS_SPECS if spec.path[-1] == "residential")
    with pytest.raises(ValueError, match=r"holds \{'E': '£ million'\} beside"):
        find_receipts_line({"4.7": rows}, spec)


def put_unit_beside_real_line(workbook, table, label, unit, scale=1000):
    """Shift the sheet's cells from column C, row 3, one column right, put
    ``unit`` in C beside the line labelled ``label`` and scale that line's
    values. Every other archive entry, including the shared strings, stays."""
    output = BytesIO()
    with ZipFile(BytesIO(workbook)) as source, ZipFile(output, "w") as dest:
        path = _sheet_paths(source)[table]
        strings = [
            "".join(node.itertext())
            for node in ET.fromstring(source.read("xl/sharedStrings.xml"))
        ]
        sheet = ET.fromstring(source.read(path))
        lines = 0
        for row in sheet.findall("m:sheetData/m:row", XLSX_NS):
            number = int(row.get("r"))
            text = row.find("m:c[@t='s']/m:v", XLSX_NS)
            line = text is not None and strings[int(text.text)] == label
            lines += line
            if number < 3:
                continue
            for cell in row.findall("m:c", XLSX_NS):
                column = cell.get("r").rstrip("0123456789")
                if len(column) == 1 and column >= "C":
                    cell.set("r", f"{chr(ord(column) + 1)}{number}")
                    value = cell.find("m:v", XLSX_NS)
                    if line and value is not None and cell.get("t") != "s":
                        value.text = repr(float(value.text) * scale)
            if line:
                cell = ET.SubElement(
                    row, f"{{{XLSX_MAIN}}}c", {"r": f"C{number}", "t": "inlineStr"}
                )
                ET.SubElement(
                    ET.SubElement(cell, f"{{{XLSX_MAIN}}}is"), f"{{{XLSX_MAIN}}}t"
                ).text = unit
        assert lines == 1, (table, label, lines)
        for entry in source.infolist():
            dest.writestr(
                entry,
                ET.tostring(sheet) if entry.filename == path else source.read(entry),
            )
    return output.getvalue()


def test_real_tables_with_a_kg_cell_beside_a_line_are_refused(tmp_path):
    """The helper writes other tobacco in kg beside its line in the real
    October 2026 Table 4.11 and multiplies its values by 1,000. Reading them
    in the total's thousand kg gives growth of 862.8112. The renderer refuses
    it, and a run on the real March 2026 tables, changed the same way, stops
    before it writes anything."""
    changed = put_unit_beside_real_line(
        REAL_OCTOBER_2026_RECEIPTS, "4.11", "Other tobacco products", "kg"
    )
    (line,) = [
        row
        for row in read_workbook_sheets(changed)["4.11"]
        if receipts_label(row.get("B")) == "other tobacco products"
    ]
    assert line["C"] == "kg"
    assert line["D"] == repr(
        float(OCTOBER_2026_CLEARANCES["other_tobacco_products"][0]) * 1000
    )
    with pytest.raises(ValueError, match="not read: 'kg' in column C"):
        render(
            get_yoy_growth_path().read_text(),
            current=changed,
            previous=REAL_RECEIPTS[2026],
            **COMMITTED_RELEASES,
        )
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_bytes() for path in [yoy, *gap_dir.iterdir()]}
    with pytest.raises(ValueError, match="not read: 'kg' in column C"):
        run_main(
            tmp_path,
            make_test_xlsx(),
            "--yaml-path",
            str(yoy),
            receipts=put_unit_beside_real_line(
                REAL_RECEIPTS[2026], "3.11", "Other tobacco products", "kg"
            ),
            previous_receipts=REAL_RECEIPTS[2025],
        )
    assert {path: path.read_bytes() for path in before} == before
    assert not list(yoy.parent.rglob("*.staged"))
    # Shifted without the kg cell, the real table reads as before.
    shifted = put_unit_beside_real_line(
        REAL_OCTOBER_2026_RECEIPTS, "4.11", "Other tobacco products", "", scale=1
    )
    path = CLEARANCE_SPECS["other_tobacco_products"].path
    assert (
        compute_receipts_growth(
            shifted, REAL_RECEIPTS[2026], specs=CLEARANCE_SERIES_SPECS
        )[path].values
        == compute_receipts_growth(
            REAL_OCTOBER_2026_RECEIPTS,
            REAL_RECEIPTS[2026],
            specs=CLEARANCE_SERIES_SPECS,
        )[path].values
    )


REAL_OCTOBER_2026_SHEETS = read_workbook_sheets(REAL_OCTOBER_2026_RECEIPTS)


def edit_real_table(workbook, table, cells=(), scale=(), notes=()):
    """Set each cell in ``cells`` to its text, number or, for None, nothing;
    a tuple of texts gives one string with a formatting run for each, and an
    element the inline string it holds. Add the cell and its row where the
    sheet lacks them. Multiply the cells in ``scale`` by their factors, then
    append ``notes`` in column B below the sheet's last row. Preserve every
    other archive entry, including the shared strings."""
    cells, scale = dict(cells), dict(scale)
    output = BytesIO()
    with ZipFile(BytesIO(workbook)) as source, ZipFile(output, "w") as dest:
        path = _sheet_paths(source)[table]
        sheet = ET.fromstring(source.read(path))
        data = sheet.find("m:sheetData", XLSX_NS)
        last = max(int(row.get("r")) for row in data)
        for offset, note in enumerate(notes, start=1):
            cells[f"B{last + offset}"] = note

        def cell(reference):
            number = int(reference.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
            rows = {int(row.get("r")): row for row in data}
            if number not in rows:
                rows[number] = ET.Element(f"{{{XLSX_MAIN}}}row", {"r": str(number)})
                data.insert(sum(other < number for other in rows), rows[number])
            found = rows[number].find(f"m:c[@r='{reference}']", XLSX_NS)
            if found is None:
                found = ET.SubElement(
                    rows[number], f"{{{XLSX_MAIN}}}c", {"r": reference}
                )
            return found

        for reference, factor in scale.items():
            target = cell(reference)
            assert target.get("t") is None, reference
            value = target.find("m:v", XLSX_NS)
            value.text = repr(float(value.text) * factor)
        for reference, value in cells.items():
            target = cell(reference)
            for child in list(target):
                target.remove(child)
            target.attrib.pop("t", None)
            if isinstance(value, str):
                target.set("t", "inlineStr")
                ET.SubElement(
                    ET.SubElement(target, f"{{{XLSX_MAIN}}}is"), f"{{{XLSX_MAIN}}}t"
                ).text = value
            elif isinstance(value, tuple):
                target.set("t", "inlineStr")
                target.append(formatting_runs("is", value))
            elif isinstance(value, ET.Element):
                target.set("t", "inlineStr")
                target.append(value)
            elif value is not None:
                ET.SubElement(target, f"{{{XLSX_MAIN}}}v").text = repr(float(value))
        for entry in source.infolist():
            dest.writestr(
                entry,
                ET.tostring(sheet) if entry.filename == path else source.read(entry),
            )
    return output.getvalue()


def formatting_runs(tag, texts, reading=None):
    """Build a ``tag`` string element, ``is`` or ``si``, with a formatting
    run for each of ``texts``, the later runs bold, and with ``reading``, a
    phonetic run (``<rPh>``) that holds it."""
    string = ET.Element(f"{{{XLSX_MAIN}}}{tag}")
    for index, part in enumerate(texts):
        run = ET.SubElement(string, f"{{{XLSX_MAIN}}}r")
        if index:
            ET.SubElement(
                ET.SubElement(run, f"{{{XLSX_MAIN}}}rPr"), f"{{{XLSX_MAIN}}}b"
            )
        ET.SubElement(
            run, f"{{{XLSX_MAIN}}}t", {f"{{{XML_NAMESPACE}}}space": "preserve"}
        ).text = part
    if reading is not None:
        string.append(phonetic_run(reading, len("".join(texts))))
    return string


def phonetic_run(reading, length):
    """Build a phonetic run (``<rPh>``) that holds ``reading`` over the
    first ``length`` characters of its string."""
    run = ET.Element(f"{{{XLSX_MAIN}}}rPh", {"sb": "0", "eb": str(length)})
    ET.SubElement(run, f"{{{XLSX_MAIN}}}t").text = reading
    return run


def real_levels(workbook, key):
    """Read the levels of ``key`` from its table alone in ``workbook``, and
    from the real October 2026 table."""
    spec = CLEARANCE_SPECS[key]
    table = "4.11" if spec.title == TOBACCO_CLEARANCES else "4.12"
    return (
        find_receipts_line({table: read_sheet_rows(workbook, table)}, spec).levels,
        find_receipts_line(REAL_OCTOBER_2026_SHEETS, spec).levels,
    )


# The importer interprets no words in a clearance table: each cell must hold a
# number, a fiscal year or a text someone has read (CLEARANCE_TABLE_TEXTS).

TOBACCO_LINES = ("cigarettes", "hand_rolling_tobacco", "other_tobacco_products")
ALCOHOL_LINES = ("beer_and_cider", "wine", "spirits")
REAL_CLEARANCE_TABLES = {
    (release, title): (workbook, f"{chapter}.{number}")
    for release, workbook, chapter in (
        ("March 2025", REAL_RECEIPTS[2025], 3),
        ("March 2026", REAL_RECEIPTS[2026], 3),
        ("October 2026", REAL_OCTOBER_2026_RECEIPTS, 4),
    )
    for title, number in ((TOBACCO_CLEARANCES, 11), (ALCOHOL_CLEARANCES, 12))
}


@lru_cache(maxsize=None)
def real_clearance_rows(release, title):
    """Read a real clearance table's sheet and find the table: its title's
    row, the row of the next table's title or the sheet's end, and that
    title in lower case without its number."""
    workbook, sheet = REAL_CLEARANCE_TABLES[release, title]
    rows = read_sheet_rows(workbook, sheet)
    titles = [" ".join(str(row.get("B") or "").split()) for row in rows]
    (start,) = [
        i for i, text in enumerate(titles) if text.lower() == f"{sheet} {title}"
    ]
    for end in range(start + 1, len(rows)):
        if re.match(r"\d+\.\d+ ", titles[end]):
            return rows, start, end, titles[end].split(" ", 1)[1].lower()
    return rows, start, len(rows), None


@pytest.fixture(scope="module", autouse=True)
def release_real_clearance_rows():
    # Drop the cached sheets once this module's tests are done, instead of
    # keeping them for the rest of the test process.
    yield
    real_clearance_rows.cache_clear()


def unread(table, title, *cells):
    """Write out the importer's refusal of real Table ``table`` for the
    unread ``cells``, each as (text, column)."""
    return (
        f"Table {table} (sheet {table}) holds text the importer has not read: "
        + "; ".join(f"{text!r} in column {column}" for text, column in cells)
        + ". Read each one. If it states another unit, convert the table's "
        "figures to the units the read texts state. Then add the text, as "
        f'receipts_label gives it, to CLEARANCE_TABLE_TEXTS["{title}"], or the '
        "title of a table that follows the clearances to CLEARANCE_TABLE_ENDS."
    )


def test_both_real_release_pairs_read_every_series():
    """The importer reads all 17 series, the six clearance lines among
    them, from each real pair: March 2026 over March 2025 and October 2026
    over March 2026."""
    for current, previous in (
        (REAL_RECEIPTS[2026], REAL_RECEIPTS[2025]),
        (REAL_OCTOBER_2026_RECEIPTS, REAL_RECEIPTS[2026]),
    ):
        growth = compute_receipts_growth(current, previous)
        assert len(growth) == len(RECEIPTS_SERIES_SPECS) == 17
        assert set(CLEARANCE_PATHS.values()) <= set(growth)


def test_the_read_texts_are_the_texts_of_the_three_releases():
    """Each clearance table's list holds the text of every cell in the three
    releases' tables, below the title and above the next table's title, but
    numbers and fiscal years, and nothing else. The list of ends holds the
    titles that follow them: the alcohol receipts forecasts, on Table 4.12's
    sheet (3.12's in March), and nothing on Table 4.11's."""
    texts = {title: set() for title in CLEARANCE_TABLE_TEXTS}
    ends = {title: set() for title in CLEARANCE_TABLE_TEXTS}
    for release, title in REAL_CLEARANCE_TABLES:
        rows, start, end, following = real_clearance_rows(release, title)
        assert [value for value in rows[start].values() if value][1:] == []
        if following is not None:
            ends[title].add(following)
        for row in rows[start + 1 : end]:
            for value in row.values():
                cell = " ".join(str(value or "").split())
                if not cell or re.fullmatch(r"\d{4}-\d{2}", cell):
                    continue
                try:
                    float(cell)
                except ValueError:
                    texts[title].add(receipts_label(cell))
    assert texts == {
        title: set(listed) for title, listed in CLEARANCE_TABLE_TEXTS.items()
    }
    assert ends == {
        title: set(listed) for title, listed in CLEARANCE_TABLE_ENDS.items()
    }
    assert ends[ALCOHOL_CLEARANCES] == {"alcohol receipts forecasts"}


# Each edit to the real October 2026 Table 4.11 or 4.12 below puts text no
# one has read in the table. Table 4.11 runs from row 2 to the sheet's end,
# so a note below the sheet's last row falls in it; Table 4.12's clearances
# run from row 2 to row 11, above the receipts forecasts' title.
OTHER_TOBACCO_NOTE = "Note: Other tobacco products {}"
FULL_NOTE = (
    "Note: Hand rolled tobacco clearances are in ('000s kg); other tobacco "
    "products are in kg."
)
UNREAD_EDITS = {
    # The OBR's cigarette forecasts in ten million sticks, and other tobacco
    # in kilotonnes, with the figures to match.
    "spelled-scale-real-release": (
        "4.11",
        {},
        {f"{column}5": 0.1 for column in "DEFGHI"},
        ["Note: Cigarette forecasts shown in ten million sticks."],
    ),
    "new-unit-real-release": (
        "4.11",
        {},
        {f"{column}9": 0.001 for column in "CDEFGHI"},
        [OTHER_TOBACCO_NOTE.format("shown in kilotonnes.")],
    ),
    **{
        f"unknown-note-{ending}": ("4.11", {}, {}, [OTHER_TOBACCO_NOTE.format(ending)])
        for ending in (
            "are in milligrams.",
            "are in (milligrams).",
            "shown in milligrams.",
            "(milligrams).",
            "shown in kilotonnes.",
            "shown in tens of thousands of kilograms.",
        )
    },
    "unknown-label-brackets": (
        "4.11",
        {"B6": "Non-cigarette clearances (milligrams)"},
        {},
        [],
    ),
    **{
        f"product-negation-{product}": (
            "4.11",
            {},
            {},
            [f"Note: {product} are in million sticks."],
        )
        for product in ("Non-cigarette products", "Non-cigarettes")
    },
    **{
        f"product-only-note-{product}": (
            "4.12",
            {
                "B8": f"Note: {product} clearances are in thousands of "
                "hectolitres of alcohol."
            },
            {},
            [],
        )
        for product in ("Wine", "Sake", "swine")
    },
    "full-note": (
        "4.11",
        {"B6": "Non-cigarette clearances (kg)"},
        {f"{column}{row}": 1000 for column in "CDEFGHI" for row in (6, 9)},
        [FULL_NOTE],
    ),
    "competing-cigarettes": (
        "4.11",
        {},
        {},
        [
            "Note: Outturn clearances use the unit in the label; forecasts are "
            "in thousand sticks."
        ],
    ),
    "competing-other-tobacco": (
        "4.11",
        {},
        {},
        [OTHER_TOBACCO_NOTE.format("are in kg.")],
    ),
    # The listed units spelt another way.
    "same-unit-thousand-kg": (
        "4.11",
        {"B6": "Non-cigarette clearances (thousand kg)"},
        {},
        [],
    ),
    "same-unit-000s-hectolitres": (
        "4.12",
        {"B8": "Note: All clearances are in '000s hectolitres of alcohol."},
        {},
        [],
    ),
    # A listed text with more words.
    "extra-words-label": (
        "4.11",
        {"B6": "Non-cigarette clearances ('000s kg) in tens"},
        {},
        [],
    ),
    "extra-words-note": (
        "4.12",
        {
            "B8": "Note: All clearances are in thousands of hectolitres of "
            "alcohol. Spirits are in litres."
        },
        {},
        [],
    ),
    # Units outside column B: in a new row, the "of which:" row, beside a
    # line after its years, and in the title, marker and year rows.
    "non-first-column-note": (
        "4.11",
        {"E40": "Note: Cigarette forecasts shown in ten million sticks."},
        {},
        [],
    ),
    "non-first-column-of-which": ("4.11", {"K7": "kg"}, {}, []),
    "after-the-years": ("4.11", {"J5": "ten million sticks"}, {}, []),
    "title-row": ("4.11", {"D2": "Cigarettes in ten million sticks"}, {}, []),
    "marker-row": ("4.11", {"K3": "Million sticks"}, {}, []),
    "year-row": ("4.11", {"J4": "Unit"}, {}, []),
    "alcohol-last-row": (
        "4.12",
        {"B11": "Note: Spirits clearances are in litres."},
        {},
        [],
    ),
    # New lines: a product neither list names, and wine in Table 4.11.
    "new-line-heated-tobacco": (
        "4.11",
        {"B10": "Heated tobacco clearances", **{f"{c}10": 50 for c in "CDEFGHI"}},
        {},
        [],
    ),
    "new-line-sake": (
        "4.12",
        {"B11": "Sake", **{f"{c}11": 10 for c in "CDEFGHI"}},
        {},
        [],
    ),
    "other-table-text": ("4.11", {"B10": "Wine"}, {}, []),
    # Text where a number belongs.
    "not-a-number": ("4.11", {"D5": "nan"}, {}, []),
    # A note shaped like a table's title, which sheet_tables reads as one.
    "title-shaped-note": (
        "4.11",
        {},
        {},
        ["1.1 Note: Cigarette forecasts shown in ten million sticks."],
    ),
}


@pytest.mark.parametrize("name", sorted(UNREAD_EDITS))
def test_text_no_one_has_read_stops_the_real_tables(name):
    """For each edit, the importer refuses every line of the edited table,
    naming each unread cell, and the run stops before it renders anything;
    the importer reads the other table's lines as before."""
    table, cells, scale, notes = UNREAD_EDITS[name]
    changed = edit_real_table(
        REAL_OCTOBER_2026_RECEIPTS, table, cells=cells, scale=scale, notes=notes
    )
    title = TOBACCO_CLEARANCES if table == "4.11" else ALCOHOL_CLEARANCES
    added = [(text, reference[0]) for reference, text in cells.items()]
    expected = unread(
        table,
        title,
        *[(text, column) for text, column in added if isinstance(text, str)],
        *[(note, "B") for note in notes],
    )
    sheets = {sheet: read_sheet_rows(changed, sheet) for sheet in ("4.11", "4.12")}
    for key, spec in CLEARANCE_SPECS.items():
        if spec.title != title:
            assert (
                find_receipts_line(sheets, spec).levels
                == find_receipts_line(REAL_OCTOBER_2026_SHEETS, spec).levels
            ), key
            continue
        with pytest.raises(ValueError) as refused:
            find_receipts_line(sheets, spec)
        assert str(refused.value) == expected, key
    with pytest.raises(ValueError) as refused:
        compute_receipts_growth(
            changed, REAL_RECEIPTS[2026], specs=CLEARANCE_SERIES_SPECS
        )
    assert str(refused.value) == expected


def test_the_scale_edits_change_the_growth_the_figures_give():
    """In the units the real tables state, the two rescaled tables' figures
    give cigarette clearances growth of -91.0% in 2026-27, where the
    published figures give -10.3%, and other tobacco growth of -99.9% in
    2025-26, where they give -13.6%."""

    def growth(levels, key):
        # 2025-26 over March 2026's 2024-25 outturn, then 2026-27 over 2025-26.
        before = float(MARCH_2026_CLEARANCES[key][0])
        return [round(levels[0] / before - 1, 6), round(levels[1] / levels[0] - 1, 6)]

    for name, key, year, scaled, real in (
        ("spelled-scale-real-release", "cigarettes", 1, -0.910322, -0.103219),
        ("new-unit-real-release", "other_tobacco_products", 0, -0.999136, -0.136189),
    ):
        table, _, scale, _ = UNREAD_EDITS[name]
        changed = edit_real_table(REAL_OCTOBER_2026_RECEIPTS, table, scale=scale)
        (line,) = [
            row
            for row in read_sheet_rows(changed, table)
            if receipts_label(row.get("B")) == CLEARANCE_SPECS[key].row
        ]
        levels = [float(line[column]) for column in "CD"]
        published = [float(level) for level in OCTOBER_2026_CLEARANCES[key][:2]]
        assert growth(levels, key)[year] == scaled, name
        assert growth(published, key)[year] == real, name


def test_a_real_table_without_its_unit_cell_refuses_the_lines_it_describes():
    """The helper clears the non-cigarette total's label and, separately,
    Table 4.12's note. Each leaves its lines, hand-rolled and other tobacco
    or the three alcohol lines, without the cell that states their unit,
    and the importer refuses them; it reads cigarettes as before."""
    for table, cell in (("4.11", "B6"), ("4.12", "B8")):
        changed = edit_real_table(REAL_OCTOBER_2026_RECEIPTS, table, cells={cell: None})
        for key, spec in CLEARANCE_SPECS.items():
            if spec.title != (
                TOBACCO_CLEARANCES if table == "4.11" else ALCOHOL_CLEARANCES
            ):
                continue
            if key == "cigarettes":
                read, real = real_levels(changed, key)
                assert read == real
                continue
            with pytest.raises(ValueError) as refused:
                real_levels(changed, key)
            assert str(refused.value) == (
                f"Table {table} (sheet {table}) lacks {spec.unit_cell!r}, the cell "
                f"in which the OBR states the unit of {'.'.join(spec.path)}"
            )


def in_year_row(table, heading, key):
    """Write out the importer's refusal of the ``key`` line of real Table
    ``table`` with ``heading`` in the fiscal-year row over the line."""
    return (
        f"Table {table} (sheet {table}) holds {heading} in the fiscal-year row "
        f"over the {'.'.join(CLEARANCE_SPECS[key].path)} line. A text beside "
        "the years could give the line another unit, so the importer refuses "
        "any text there."
    )


def not_under_total(table, key):
    """Write out the importer's refusal of the ``key`` line of real Table
    ``table``, a part that does not sit under its total."""
    spec = CLEARANCE_SPECS[key]
    return (
        f"Table {table} (sheet {table}) lacks the layout that gives the "
        f'{".".join(spec.path)} line its unit: an "of which:" row with no other '
        "cell directly above the line and the total's other parts, and directly "
        "above that row the non-cigarette total's row, which holds its label "
        f"({spec.unit_cell!r}, as receipts_label gives it), its figures and "
        "nothing else. The line takes its unit from that total's label, so the "
        "importer refuses any other layout."
    )


# A table of listed texts can still put a unit over the wrong lines. Each
# layout maps rows of the real October 2026 Table 4.11, columns B to I, to
# the real rows they take: "heading" for the cigarette label beside row 4's
# fiscal years, None for nothing. The helper halves the hand-rolled and
# other tobacco figures (real rows 8 and 9) wherever they land, so the two
# parts sit under the cigarette label's million sticks.
REAL_TOBACCO_ROWS = {row.number: row for row in REAL_OCTOBER_2026_SHEETS["4.11"]}
TOBACCO_LAYOUTS = {
    # The cigarette label heads a second row of years over the parts, in
    # place of "of which:", and the non-cigarette total moves below them.
    "cigarette-unit-year-header": ({6: None, 7: "heading", 10: 6}, "year row"),
    # The cigarette line moves directly above "of which:", and the
    # non-cigarette total below the parts.
    "cigarette-unit-of-which": ({5: None, 6: 5, 10: 6}, "total"),
    # A second row of years, which the cigarette label heads, sits over the
    # non-cigarette total, "of which:" and the parts, each a row lower.
    "cigarette-unit-second-year-row": (
        {6: "heading", 7: 6, 8: 7, 9: 8, 10: 9},
        "year row",
    ),
}


def tobacco_layout(name):
    """Rewrite the real October 2026 Table 4.11 in the layout ``name``."""
    layout, _ = TOBACCO_LAYOUTS[name]
    cells = {}
    for target, source in layout.items():
        for column in "BCDEFGHI":
            if source == "heading":
                value = REAL_TOBACCO_ROWS[5 if column == "B" else 4][column]
            elif source is None or REAL_TOBACCO_ROWS[source].get(column) is None:
                value = None
            elif column == "B":
                value = REAL_TOBACCO_ROWS[source][column]
            else:
                value = float(REAL_TOBACCO_ROWS[source][column])
                value /= 2 if source in (8, 9) else 1
            cells[f"{column}{target}"] = value
    halved = {
        f"{column}{row}": 0.5
        for row in (8, 9)
        if row not in layout
        for column in "CDEFGHI"
    }
    return edit_real_table(
        REAL_OCTOBER_2026_RECEIPTS, "4.11", cells=cells, scale=halved
    )


@pytest.mark.parametrize("name", sorted(TOBACCO_LAYOUTS))
def test_a_layout_that_puts_the_parts_under_another_unit_stops_the_run(name):
    """Each layout keeps every text on the list and the non-cigarette
    total's label in the table, but sets the hand-rolled and other tobacco
    lines under the cigarette label's million sticks. In thousand kg, the
    unit March 2026 states for them, the halved figures give 2025-26 growth
    of -58.6% for hand-rolled tobacco and -56.8% for other tobacco, and the
    published figures -17.1% and -13.6%. The importer reads cigarettes as
    before and refuses both parts. It names the fiscal-year row when that
    row holds the label, and the missing total otherwise. The run stops
    before it renders anything."""
    _, check = TOBACCO_LAYOUTS[name]
    changed = tobacco_layout(name)
    rows = read_sheet_rows(changed, "4.11")
    texts = {
        receipts_label(value)
        for row in rows[2:]
        for value in row.values()
        if receipts_label(value)
        and not re.fullmatch(r"\d{4}-\d{2}|[\d.]+", receipts_label(value))
    }
    assert texts <= CLEARANCE_TABLE_TEXTS[TOBACCO_CLEARANCES]
    assert CLEARANCE_SPECS["hand_rolling_tobacco"].unit_cell in texts
    for key, read, real in (
        ("hand_rolling_tobacco", -0.585697, -0.171394),
        ("other_tobacco_products", -0.568094, -0.136189),
    ):
        (line,) = [
            row
            for row in rows
            if receipts_label(row.get("B")) == CLEARANCE_SPECS[key].row
        ]
        before = float(MARCH_2026_CLEARANCES[key][0])
        assert round(float(line["C"]) / before - 1, 6) == read, key
        published = float(OCTOBER_2026_CLEARANCES[key][0])
        assert round(published / before - 1, 6) == real, key
    sheets = {"4.11": rows, "4.12": REAL_OCTOBER_2026_SHEETS["4.12"]}
    expected = {}
    for key in TOBACCO_LINES:
        if key == "cigarettes":
            assert (
                find_receipts_line(sheets, CLEARANCE_SPECS[key]).levels
                == find_receipts_line(
                    REAL_OCTOBER_2026_SHEETS, CLEARANCE_SPECS[key]
                ).levels
            )
            continue
        expected[key] = (
            in_year_row("4.11", {"B": REAL_TOBACCO_ROWS[5]["B"]}, key)
            if check == "year row"
            else not_under_total("4.11", key)
        )
        with pytest.raises(ValueError) as refused:
            find_receipts_line(sheets, CLEARANCE_SPECS[key])
        assert str(refused.value) == expected[key], key
    with pytest.raises(ValueError) as refused:
        render(
            get_yoy_growth_path().read_text(),
            current=changed,
            previous=REAL_RECEIPTS[2026],
            **COMMITTED_RELEASES,
        )
    assert str(refused.value) == expected["hand_rolling_tobacco"]


# Ways to change the rows over the parts of a real tobacco clearances table,
# each given the rows and the place of the "of which:" row. In all three
# releases, column N of the total's row and column C of the "of which:" row
# are empty, so each layout adds a text and overwrites none.
TOTAL_LAYOUTS = {
    # A row that holds the total's label and none of its figures.
    "label-without-figures": lambda rows, of_which: rows.insert(
        of_which, {"B": "Non-cigarette clearances ('000s kg)"}
    ),
    # The total's row holds another text after its figures.
    "text-on-total-row": lambda rows, of_which: rows[of_which - 1].update(
        {"N": "Cigarette clearances (million sticks)"}
    ),
    # The "of which:" row holds another cell.
    "text-on-of-which-row": lambda rows, of_which: rows[of_which].update(
        {"C": "Cigarette clearances (million sticks)"}
    ),
    "empty-row-above-of-which": lambda rows, of_which: rows.insert(of_which, {}),
    "empty-row-below-of-which": lambda rows, of_which: rows.insert(of_which + 1, {}),
}


@pytest.mark.parametrize("layout", sorted(TOTAL_LAYOUTS))
@pytest.mark.parametrize("release", ["March 2025", "March 2026", "October 2026"])
def test_a_part_needs_its_total_directly_above_of_which(release, layout):
    """Change the rows over the parts of the real tobacco clearances in one
    way. The importer refuses hand-rolled and other tobacco with the part
    check's message and reads cigarettes as before."""
    _, sheet = REAL_CLEARANCE_TABLES[release, TOBACCO_CLEARANCES]
    real, start, end, _ = real_clearance_rows(release, TOBACCO_CLEARANCES)
    (of_which,) = [
        i for i in range(start, end) if receipts_label(real[i].get("B")) == "of which:"
    ]
    rows = [dict(row) for row in real]
    TOTAL_LAYOUTS[layout](rows, of_which)
    for key in TOBACCO_LINES:
        spec = CLEARANCE_SPECS[key]
        if key == "cigarettes":
            assert (
                find_receipts_line({sheet: rows}, spec).levels
                == find_receipts_line({sheet: real}, spec).levels
            )
            continue
        with pytest.raises(ValueError) as refused:
            find_receipts_line({sheet: rows}, spec)
        assert str(refused.value) == not_under_total(sheet, key), key


def test_the_alcohol_receipts_table_stays_outside_the_clearance_table():
    """On the real October 2026 sheet 4.12 the OBR follows the alcohol
    clearances with the alcohol receipts forecasts, which hold "£ billion"
    and "Note: All taxes are on an accrued basis.". The importer ends the
    clearance table at their title. It reads the clearance lines with a note
    or "£ million" in the receipts table, and refuses them with the same
    note in the clearance table's last row, or under a receipts title
    CLEARANCE_TABLE_ENDS does not name, since the clearance table then runs
    to the sheet's end."""
    rows, start, end, following = real_clearance_rows(
        "October 2026", ALCOHOL_CLEARANCES
    )
    assert (start, end, following) == (1, 11, "alcohol receipts forecasts")
    assert rows[12]["C"] == "£ billion"
    assert rows[18]["B"] == "Note: All taxes are on an accrued basis."
    note = "Note: Spirits clearances are in litres."
    for cells in ({"B22": note}, {"J13": note}, {"C13": "£ million"}):
        changed = edit_real_table(REAL_OCTOBER_2026_RECEIPTS, "4.12", cells=cells)
        for key in ALCOHOL_LINES:
            read, real = real_levels(changed, key)
            assert read == real, (cells, key)
    changed = edit_real_table(REAL_OCTOBER_2026_RECEIPTS, "4.12", cells={"B11": note})
    with pytest.raises(ValueError) as refused:
        real_levels(changed, "wine")
    assert str(refused.value) == unread("4.12", ALCOHOL_CLEARANCES, (note, "B"))
    retitled = "4.12 Alcohol receipts forecasts (accrued)"
    changed = edit_real_table(
        REAL_OCTOBER_2026_RECEIPTS, "4.12", cells={"B12": retitled}
    )
    with pytest.raises(ValueError) as refused:
        real_levels(changed, "wine")
    assert str(refused.value) == unread(
        "4.12",
        ALCOHOL_CLEARANCES,
        (retitled, "B"),
        ("£ billion", "C"),
        ("Note: All taxes are on an accrued basis.", "B"),
    )


def unread_text(text, title):
    """Decide from the lists, without the importer, whether it must refuse
    ``text`` in a clearance table titled ``title``. The test leaves out
    blanks, numbers, fiscal years and table titles a list names."""
    label = receipts_label(text)
    if not label or label in CLEARANCE_TABLE_TEXTS[title]:
        return False
    if re.fullmatch(r"\d{4}-\d{2}", label):
        return False
    try:
        float(label)
        return False
    except ValueError:
        pass
    heading = re.match(r"(\d+\.\d+)\s+(.+)$", " ".join(text.split()))
    return not (
        heading
        and receipts_label(heading.group(2))
        in {*CLEARANCE_TABLE_ENDS[title], TOBACCO_CLEARANCES, ALCOHOL_CLEARANCES}
    )


UNIT_SHAPED = st.one_of(
    st.sampled_from(
        [
            "kg",
            "'000s kg",
            "(kg)",
            "(tonnes)",
            "Unit",
            "£ billion",
            "million sticks",
            "(million sticks)",
            "thousands of hectolitres of alcohol",
            "Of which: cigars",
            "Cigarette clearances (billion sticks)",
            "Non-cigarette clearances (thousand kg)",
            "Heated tobacco clearances",
            "Note: Non-cigarettes are in million sticks.",
            "Note: Sake clearances are in thousands of hectolitres of alcohol.",
            "Note: All clearances are in millions of litres of alcohol.",
            # Shaped like a table's title, so sheet_tables starts a table there.
            "1.1 Note: Cigarette forecasts shown in ten million sticks.",
            "4.13 Tobacco clearances in ten million sticks",
        ]
    ),
    st.builds(
        "{}{}{}{}".format,
        st.sampled_from(
            [
                "",
                "(",
                "Note: ",
                "Note: All clearances are in ",
                "Note: Cigarette forecasts shown in ",
                "Note: Other tobacco products are in ",
            ]
        ),
        st.sampled_from(["", "ten ", "tens of ", "thousand ", "'000s ", "million "]),
        st.sampled_from(
            [
                "kg",
                "sticks",
                "million sticks",
                "kilotonnes",
                "tonnes",
                "litres",
                "hectolitres of alcohol",
                "litres of product",
            ]
        ),
        st.sampled_from(["", ".", ")"]),
    ),
)


@settings(max_examples=200, deadline=None, derandomize=True)
@given(table=st.sampled_from(sorted(REAL_CLEARANCE_TABLES)), data=st.data())
def test_any_text_no_one_has_read_stops_a_real_clearance_table(table, data):
    """Put one text in a real table, in an empty cell of any row from its
    title through the table's end, in any column, or on a new row. Any text
    outside the table's list, from st.text() or shaped like a unit, stops
    every line of the table: the importer names the cell, or finds no line
    or table where the text took a label's or the title's place. A text from
    the list, other than a line's label or a marker, in a cell outside the
    lines, stops every line when it sits in the fiscal-year row, and a part
    of a total when it sits between the part and the total's row; the
    importer names the year row or the missing total. Anywhere else it
    changes nothing: the importer reads every line as before."""
    release, title = table
    _, sheet = REAL_CLEARANCE_TABLES[table]
    real, start, end, _ = real_clearance_rows(release, title)
    rows = [dict(row) for row in real]
    keys = [key for key, spec in CLEARANCE_SPECS.items() if spec.title == title]
    listed = data.draw(st.booleans(), label="listed")
    if listed:
        labels = {CLEARANCE_SPECS[key].row for key in keys} | {"outturn", "forecast"}
        text = data.draw(
            st.sampled_from(sorted(CLEARANCE_TABLE_TEXTS[title] - labels)), label="text"
        )
    else:
        text = data.draw(st.one_of(st.text(min_size=1, max_size=40), UNIT_SHAPED))
        assume(unread_text(text, title))
    year_row = next(
        i
        for i in range(start, end)
        if any(re.fullmatch(r"\d{4}-\d{2}", str(v or "")) for v in rows[i].values())
    )
    line_rows = {
        i
        for i in range(year_row + 1, end)
        if any(re.fullmatch(r"[\d.]+", str(v or "")) for v in rows[i].values())
    }
    column = data.draw(st.sampled_from("ABCDEFGHIJKLM"), label="column")
    if data.draw(st.booleans(), label="new row"):
        lowest = year_row + 1 if listed else start + 1
        place = data.draw(st.integers(lowest, end), label="row")
        rows.insert(place, {column: text})
    else:
        empty = [
            i for i in range(start, end) if not str(rows[i].get(column) or "").strip()
        ]
        if listed:
            empty = [
                i for i in empty if i not in line_rows and (i != start or column > "B")
            ]
        assume(empty)
        place = data.draw(st.sampled_from(empty), label="row")
        rows[place][column] = text
    # The real rows of each line and of the total that states a part's unit.
    # A new row at ``place`` sits above the real row there.
    real_row = {
        receipts_label(real[i].get("B")): i
        for i in range(start, end)
        if real[i].get("B")
    }
    for key in keys:
        spec = CLEARANCE_SPECS[key]
        if listed:
            if place == year_row:
                event("listed: fiscal-year row")
                expected = in_year_row(sheet, {column: text}, key)
            elif (
                spec.part_of_total
                and real_row[spec.unit_cell] < place <= real_row[spec.row]
            ):
                event("listed: between a part and its total")
                expected = not_under_total(sheet, key)
            else:
                event("listed: read")
                assert (
                    find_receipts_line({sheet: rows}, spec).levels
                    == find_receipts_line({sheet: real}, spec).levels
                )
                continue
            with pytest.raises(ValueError) as refused:
                find_receipts_line({sheet: rows}, spec)
            assert str(refused.value) == expected
            continue
        with pytest.raises(ValueError) as refused:
            find_receipts_line({sheet: rows}, spec)
        if str(refused.value).startswith(f'Expected one "{spec.row}" row'):
            event("unread: no line or table")
        else:
            event("unread: named")
            assert str(refused.value) == unread(sheet, title, (text, column))


# A spreadsheet can split a cell's text into formatting runs. The check must
# see the whole text: each first run below passes alone, as a listed text, a
# number or a fiscal year.
TEN_MILLION_STICKS = "Note: Cigarette forecasts shown in ten million sticks."
FIRST_RUNS = {
    "rich-listed-prefix": "of which:",
    "rich-numeric-prefix": "1",
    "rich-fiscal-year-prefix": "2026-27",
}


@pytest.mark.parametrize("name", sorted(FIRST_RUNS))
def test_the_check_reads_every_formatting_run_of_a_cell(name):
    """The helper divides the real October 2026 cigarette forecasts by ten
    and writes B10 of Table 4.11 as one inline string in two runs: the
    first ("of which:", "1" or "2026-27"), then " Note: Cigarette forecasts
    shown in ten million sticks." The reader returns both runs, and the
    importer refuses every tobacco line, naming the whole cell, and stops
    before it renders anything."""
    runs = (FIRST_RUNS[name], " " + TEN_MILLION_STICKS)
    changed = edit_real_table(
        REAL_OCTOBER_2026_RECEIPTS,
        "4.11",
        cells={"B10": runs},
        scale={f"{column}5": 0.1 for column in "DEFGHI"},
    )
    with ZipFile(BytesIO(changed)) as archive:
        sheet = ET.fromstring(archive.read(_sheet_paths(archive)["4.11"]))
    cell = sheet.find("m:sheetData/m:row/m:c[@r='B10']", XLSX_NS)
    assert [
        run.findtext("m:t", namespaces=XLSX_NS)
        for run in cell.findall("m:is/m:r", XLSX_NS)
    ] == list(runs)
    rows = read_sheet_rows(changed, "4.11")
    (note,) = [row["B"] for row in rows if row.number == 10]
    assert note == "".join(runs)
    expected = unread("4.11", TOBACCO_CLEARANCES, (note, "B"))
    for key in TOBACCO_LINES:
        with pytest.raises(ValueError) as refused:
            find_receipts_line({"4.11": rows}, CLEARANCE_SPECS[key])
        assert str(refused.value) == expected, key
    with pytest.raises(ValueError) as refused:
        render(
            get_yoy_growth_path().read_text(),
            current=changed,
            previous=REAL_RECEIPTS[2026],
            **COMMITTED_RELEASES,
        )
    assert str(refused.value) == expected


def runs_workbook(texts, reading=None):
    """Build a one-sheet workbook that holds ``texts`` in A1 as an inline
    string and in A2 as a shared string, each with a formatting run for each
    text, and their join in A3 as an inline string of one ``<t>``. With
    ``reading``, each string ends in a phonetic run that holds it."""
    sheet = make_sheet(
        {
            1: [
                '<c r="A1" t="inlineStr">'
                + ET.tostring(formatting_runs("is", texts, reading), encoding="unicode")
                + "</c>"
            ],
            2: ['<c r="A2" t="s"><v>0</v></c>'],
            3: [make_inline_cell("A3", "")],
        }
    )
    sheet = ET.fromstring(sheet)
    joined = sheet.find("m:sheetData/m:row/m:c[@r='A3']/m:is/m:t", XLSX_NS)
    joined.text = "".join(texts)
    if reading is not None:
        sheet.find("m:sheetData/m:row/m:c[@r='A3']/m:is", XLSX_NS).append(
            phonetic_run(reading, len(joined.text))
        )
    strings = ET.Element(f"{{{XLSX_MAIN}}}sst")
    strings.append(formatting_runs("si", texts, reading))
    output = BytesIO()
    with ZipFile(BytesIO(make_workbook({"1": ET.tostring(sheet)}))) as source:
        with ZipFile(output, "w") as dest:
            for entry in source.infolist():
                dest.writestr(entry, source.read(entry))
            dest.writestr("xl/sharedStrings.xml", ET.tostring(strings))
    return output.getvalue()


STRING_TEXT = st.text(st.characters(min_codepoint=0x20, max_codepoint=0xD7FF))


@settings(max_examples=100, deadline=None, derandomize=True)
@given(
    texts=st.lists(STRING_TEXT, min_size=1, max_size=4),
    reading=st.one_of(st.none(), STRING_TEXT),
)
def test_a_string_reads_whole_in_any_formatting_runs(texts, reading):
    """However a spreadsheet splits a text into formatting runs, the reader
    returns the whole text, from an inline string and from a shared string
    alike, as it does from one ``<t>``. It leaves out the text of any
    phonetic run (``<rPh>``) the string holds."""
    rows = read_sheet_rows(runs_workbook(texts, reading), "1")
    assert [(row.number, row["A"]) for row in rows] == [
        (number, "".join(texts)) for number in (1, 2, 3)
    ]


TEN_THOUSAND_HECTOLITRES = (
    "Note: Spirits forecasts shown in ten thousand hectolitres of alcohol."
)


def test_a_phonetic_run_cannot_end_a_clearance_table():
    """The helper writes B11 of the real October 2026 sheet 4.12, empty in
    the published sheet, as an inline string with no text of its own and a
    phonetic run that holds "4.12 Alcohol receipts forecasts". It puts a
    note in ten thousand hectolitres in C11 and divides the spirits
    forecasts by ten. A reader that kept the phonetic run would end the
    clearance table at B11, above the note, and the importer would read
    2026-27 spirits growth of -90.1% in place of -0.8%. This reader returns
    B11 empty, so the table runs to the real title in row 12, and the
    importer refuses every alcohol line and names the note."""
    changed = edit_real_table(
        REAL_OCTOBER_2026_RECEIPTS,
        "4.12",
        cells={
            "B11": formatting_runs("is", ("",), "4.12 Alcohol receipts forecasts"),
            "C11": TEN_THOUSAND_HECTOLITRES,
        },
        scale={f"{column}7": 0.1 for column in "DEFGHI"},
    )
    rows = read_sheet_rows(changed, "4.12")
    (row,) = [row for row in rows if row.number == 11]
    assert (row["B"], row["C"]) == ("", TEN_THOUSAND_HECTOLITRES)
    (spirits,) = [line for line in rows if line.number == 7]
    assert round(float(spirits["D"]) / float(spirits["C"]) - 1, 6) == -0.900793
    expected = unread("4.12", ALCOHOL_CLEARANCES, (TEN_THOUSAND_HECTOLITRES, "C"))
    for key in ALCOHOL_LINES:
        with pytest.raises(ValueError) as refused:
            find_receipts_line({"4.12": rows}, CLEARANCE_SPECS[key])
        assert str(refused.value) == expected, key
    with pytest.raises(ValueError) as refused:
        compute_receipts_growth(
            changed, REAL_RECEIPTS[2026], specs=CLEARANCE_SERIES_SPECS
        )
    assert str(refused.value) == expected


# A sheet that repeats a clearance table's heading must stop the run: the
# importer would check the text under one and could read a line under the
# other.
def repeat_alcohol_heading(workbook, sheet):
    """Clear the lines of the real alcohol clearance table on ``sheet``, rows
    5 to 7, and repeat its rows 2 to 10 below the sheet's last row, so a
    second copy of its heading follows the alcohol receipts forecasts.
    Divide the repeated spirits forecasts by ten and put a note in ten
    thousand hectolitres below the repeated rows. Return the workbook and
    the second heading's row."""
    rows = read_sheet_rows(workbook, sheet)
    shift = rows[-1].number + 1
    cells = {f"{column}{number}": None for column in "BCDEFGHI" for number in (5, 6, 7)}
    for row in rows:
        if not 2 <= row.number <= 10:
            continue
        for column, value in row.items():
            if not str(value or "").strip():
                continue
            try:
                value = float(value)
            except ValueError:
                pass
            else:
                if row.number == 7 and column > "C":
                    value /= 10
            cells[f"{column}{row.number + shift}"] = value
    cells[f"B{11 + shift}"] = TEN_THOUSAND_HECTOLITRES
    return edit_real_table(workbook, sheet, cells=cells), 2 + shift


def repeated(table, row):
    """Write out the importer's refusal of real Table ``table`` with its
    heading in rows 2 and ``row``."""
    return (
        f"Table {table} (sheet {table}) repeats its heading, in rows 2 and "
        f"{row}. The importer would check the text under one and could read a "
        "line under another, so keep one heading."
    )


def test_a_repeated_clearance_heading_stops_the_run(tmp_path):
    """The helper clears the lines of the real October 2026 Table 4.12 and
    repeats the table below the alcohol receipts forecasts, under a second
    "4.12 Alcohol clearance forecasts" heading in row 53. It divides the
    repeated spirits forecasts by ten and states ten thousand hectolitres in
    a note below them. Each line then sits once, under the second heading,
    and the first keeps the table's listed note. In thousand hectolitres,
    the repeated figures give 2026-27 spirits growth of -90.1%, and the
    published figures -0.8%. The importer refuses every alcohol line and
    names both headings' rows, and the renderer gets no growth. A run on the
    real March 2026 tables, changed the same way, stops before it writes
    anything. The importer reads the tobacco lines as before."""
    changed, row = repeat_alcohol_heading(REAL_OCTOBER_2026_RECEIPTS, "4.12")
    assert row == 53
    rows = read_sheet_rows(changed, "4.12")
    (spirits,) = [line for line in rows if line.number == 58]
    assert receipts_label(spirits["B"]) == "spirits"
    published = [float(level) for level in OCTOBER_2026_CLEARANCES["spirits"][:2]]
    assert round(float(spirits["D"]) / float(spirits["C"]) - 1, 6) == -0.900793
    assert round(published[1] / published[0] - 1, 6) == -0.007927
    sheets = {"4.11": REAL_OCTOBER_2026_SHEETS["4.11"], "4.12": rows}
    for key, spec in CLEARANCE_SPECS.items():
        if spec.title == TOBACCO_CLEARANCES:
            assert (
                find_receipts_line(sheets, spec).levels
                == find_receipts_line(REAL_OCTOBER_2026_SHEETS, spec).levels
            ), key
            continue
        with pytest.raises(ValueError) as refused:
            find_receipts_line(sheets, spec)
        assert str(refused.value) == repeated("4.12", 53), key
    # Rows built as plain dicts carry no number, so the refusal counts their
    # places: row 53 sits 47th among the rows the sheet stores.
    with pytest.raises(ValueError) as refused:
        find_receipts_line(
            {"4.12": [dict(line) for line in rows]}, CLEARANCE_SPECS["spirits"]
        )
    assert str(refused.value) == repeated("4.12", 47)
    with pytest.raises(ValueError) as refused:
        render(
            get_yoy_growth_path().read_text(),
            current=changed,
            previous=REAL_RECEIPTS[2026],
            **COMMITTED_RELEASES,
        )
    assert str(refused.value) == repeated("4.12", 53)
    march, row = repeat_alcohol_heading(REAL_RECEIPTS[2026], "3.12")
    yoy, gap_dir = write_tree(tmp_path)
    before = {path: path.read_bytes() for path in [yoy, *gap_dir.iterdir()]}
    with pytest.raises(ValueError) as refused:
        run_main(
            tmp_path,
            make_test_xlsx(),
            "--yaml-path",
            str(yoy),
            receipts=march,
            previous_receipts=REAL_RECEIPTS[2025],
        )
    assert str(refused.value) == repeated("3.12", row)
    assert row == 38
    assert {path: path.read_bytes() for path in before} == before
    assert not list(yoy.parent.rglob("*.staged"))


# per_head_growth divides each series' own growth, a duty's base for a line
# with rates, whether the importer links the line to the previous EFO or to
# its own outturn.

REMOTE_GAMING = next(
    spec for spec in RECEIPTS_SERIES_SPECS if spec.path[-1] == "remote_gaming"
)


def test_per_head_growth_divides_the_base_growth_the_series_holds():
    """Remote Gaming Duty receipts double and its base, receipts over the
    rate, grows 10%, while population grows 1%. per_head_growth returns
    1.10 / 1.01 - 1 for the base's growth per head, with or without a
    previous line, not 2 / 1.01 - 1 (receipts) or the growth the levels and
    the model's rates give."""
    line = ReceiptsLine(
        table="4.10",
        label="Remote Gaming Duty",
        levels={2025: 100.0, 2026: 200.0},
        outturn_years=frozenset(),
    )
    series = ReceiptsGrowth(
        values={2025: 0.0, 2026: 0.10},
        line=line,
        previous_line=None,
        spec=REMOTE_GAMING,
    )
    population = {2025: 0.01, 2026: 0.01}
    assert per_head_growth(series, population).values == {
        2025: round(1 / 1.01 - 1, 6),
        2026: 0.089109,
    }
    previous = ReceiptsLine(
        table="3.10",
        label="Remote Gaming Duty",
        levels={2024: 100.0},
        outturn_years=frozenset({2024}),
    )
    assert (
        per_head_growth(replace(series, previous_line=previous), population).values[
            2026
        ]
        == 0.089109
    )


def test_real_remote_gaming_base_per_head_rounds_once():
    """The real line has its own outturn and no previous line. Each year the
    importer divides one plus the base's growth before rounding by one plus
    population growth, subtracts one and rounds once, as the committed
    series holds it."""
    growth = compute_receipts_growth(
        REAL_OCTOBER_2026_RECEIPTS, REAL_RECEIPTS[2026], specs=(REMOTE_GAMING,)
    )[REMOTE_GAMING.path]
    assert growth.previous_line is None
    population = population_growth(get_yoy_growth_path().read_text())
    per_head = per_head_growth(growth, population)
    for year, ratio in growth.ratios.items():
        assert per_head.values[year] == round(
            ratio / (1 + growth_in_effect(population, year)) - 1, 6
        )
        assert per_head.ratios[year] == ratio / (1 + growth_in_effect(population, year))
    stored = _values(get_yoy_growth_path().read_text(), REMOTE_GAMING.path)
    assert {year: stored[year] for year in per_head.values} == per_head.values


@settings(max_examples=60, deadline=None, derandomize=True)
@given(
    ratios=st.lists(
        st.floats(min_value=0.5, max_value=2, allow_nan=False), min_size=1, max_size=8
    ),
    population=st.lists(POPULATION_GROWTH, min_size=8, max_size=8),
)
def test_per_head_growth_times_population_growth_is_the_series_growth(
    ratios, population
):
    """For any growth before rounding and any population growth,
    (1 + per-head growth) × (1 + population growth) matches one plus the
    aggregate growth to within the six-decimal rounding, 5e-7 ×
    (1 + population growth). The per-head series rounds its own ratios, and
    for a series without its ratios per_head_growth divides one plus its
    six-decimal values instead."""
    years = range(2025, 2025 + len(ratios))
    by_year = dict(zip(years, ratios))
    population_by_year = dict(zip(range(2025, 2033), population))
    values = {year: round(ratio - 1, 6) + 0.0 for year, ratio in by_year.items()}
    line = ReceiptsLine("4.12", "Wine", {}, frozenset())
    spec = CLEARANCE_SPECS["wine"]
    series = ReceiptsGrowth(values, line, None, spec, by_year)
    per_head = per_head_growth(series, population_by_year)
    for year, ratio in by_year.items():
        growth = 1 + population_by_year[year]
        assert (
            abs((1 + per_head.values[year]) * growth - ratio) <= 5e-7 * growth + 1e-12
        )
        assert per_head.values[year] == round(per_head.ratios[year] - 1, 6) + 0.0
    rounded = per_head_growth(replace(series, ratios=None), population_by_year)
    assert rounded.values == {
        year: round((1 + value) / (1 + population_by_year[year]) - 1, 6) + 0.0
        for year, value in values.items()
    }


def test_a_series_growth_before_rounding_must_round_to_its_values():
    line = ReceiptsLine("4.12", "Wine", {}, frozenset())
    with pytest.raises(ValueError, match="does not round to the growth"):
        ReceiptsGrowth({2025: 0.01}, line, None, CLEARANCE_SPECS["wine"], {2025: 1.02})
    with pytest.raises(ValueError, match="does not round to the growth"):
        ReceiptsGrowth(
            {2025: 0.01},
            line,
            None,
            CLEARANCE_SPECS["wine"],
            {2025: 1.01, 2026: 1.0},
        )


def test_population_growth_before_its_first_entry_is_that_entry():
    """The model backdates a parameter's first value, so a year before
    ons.population's first entry takes that entry, not zero: wine flat in
    2025 falls 1 / 1.02 - 1 per head when population grows 2% in its first
    entry, 2026."""
    assert growth_in_effect({2026: 0.02, 2030: -0.005}, 2025) == 0.02
    assert growth_in_effect({2026: 0.02, 2030: -0.005}, 2029) == 0.02
    assert growth_in_effect({2026: 0.02, 2030: -0.005}, 2031) == -0.005
    before = ReceiptsLine("3.12", "Wine", {2024: 100.0}, frozenset({2024}))
    current = ReceiptsLine("4.12", "Wine", {2025: 100.0}, frozenset({2025}))
    series = ReceiptsGrowth(
        {2025: 0.0}, current, before, CLEARANCE_SPECS["wine"], {2025: 1.0}
    )
    assert per_head_growth(series, {2026: 0.02}).values == {2025: -0.019608}


def test_per_head_growth_refuses_an_index_that_rounds_to_zero():
    """Clearances that fall from 1,000,000 to 4.55 leave a raw index of
    0.00001 at five decimals; divided by 1.03 for population, the per-head
    index rounds to zero, so the importer refuses the series."""
    before = ReceiptsLine("3.12", "Wine", {2024: 1e6}, frozenset({2024}))
    current = ReceiptsLine("4.12", "Wine", {2025: 4.55}, frozenset({2025}))
    ratio = 4.55 / 1e6
    series = ReceiptsGrowth(
        {2025: round(ratio - 1, 6) + 0.0},
        current,
        before,
        CLEARANCE_SPECS["wine"],
        {2025: ratio},
    )
    check_index("raw", series.values)
    assert round(1 + series.values[2025], 5) == 0.00001
    with pytest.raises(ValueError, match="too small to grow from"):
        per_head_growth(series, {2025: 0.03})
