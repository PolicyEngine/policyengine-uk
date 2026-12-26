"""Parameters cite official sources, not the UKMOD country report (#20).

The report describes another model. Legislation, DWP and HMRC publish the
figures in force, so a parameter should cite them. (Four tax credit rows for
April 2025 have no official figure, because tax credits had ended.) The files listed here still cite the
report. Most of them hold a figure that the regulations do not give, so each
needs a decision on the figure before its citation can change. Do not add to
the list.

The test is for a citation that someone adds in good faith. It does not try to
stop a link that is hidden on purpose.
"""

import re
from pathlib import Path
from urllib.parse import unquote

import pytest
import yaml

PARAMETERS_ROOT = Path(__file__).resolve().parents[2] / "parameters"

# The report's names, its series, and the addresses of the institute that
# published it and of that institute's microsimulation centre: one edition's
# link, .../working-papers/cempa/cempa7-20.pdf, names neither model.
MARKS_OF_THE_REPORT = (
    "ukmod",
    "euromod",
    "cempa",
    "iser.essex.ac.uk",
    "microsimulation.ac.uk",
)

# PolicyEngine Core loads both extensions as parameters.
PARAMETER_EXTENSIONS = (".yaml", ".yml")

# Leaves every value as text. The C version is faster, where it is installed.
YAML_LOADER = getattr(yaml, "CBaseLoader", yaml.BaseLoader)

STILL_CITE_THE_REPORT = {
    "gov/dwp/ESA/income/earn_disregard.yaml",
    "gov/dwp/ESA/income/income_disregard_lone_parent.yaml",
    "gov/dwp/ESA/income/income_disregard_single.yaml",
    "gov/dwp/ESA/income/pension_disregard.yaml",
    "gov/dwp/LHA/means_test/income_disregard_lone.yaml",
    "gov/dwp/LHA/means_test/income_disregard_lone_parent.yaml",
    "gov/dwp/LHA/means_test/pension_disregard.yaml",
    "gov/dwp/income_support/means_test/pension_disregard.yaml",
    "gov/dwp/universal_credit/rollout_rate.yaml",
}


def files_citing_the_report(root):
    """The parameter files under root that mention the report.

    Reads each file twice: as plain text, for its comments, and as YAML, string
    by string, for text that YAML escapes or breaks across lines. A browser
    drops tabs and line ends inside a link, so they are dropped from each
    string. All of it is then read again with percent escapes decoded: %69ser
    is iser. A shortened link, or one that redirects to the report from another
    address, is not found, because nothing in the file shows it.
    """
    citing = set()
    for path in sorted(root.rglob("*")):
        if path.suffix not in PARAMETER_EXTENSIONS:
            continue
        text = path.read_text(encoding="utf-8")
        strings = [
            re.sub(r"[\t\r\n]", "", event.value)
            for event in yaml.parse(text, Loader=YAML_LOADER)
            if isinstance(event, yaml.ScalarEvent)
        ]
        text = "\n".join([text, *strings])
        text = f"{text}\n{unquote(text)}"
        if any(mark in text.lower() for mark in MARKS_OF_THE_REPORT):
            citing.add(path.relative_to(root).as_posix())
    return citing


def test_no_other_parameter_cites_the_ukmod_country_report():
    assert PARAMETERS_ROOT.is_dir()
    citing = files_citing_the_report(PARAMETERS_ROOT)
    assert not citing - STILL_CITE_THE_REPORT


@pytest.mark.parametrize(
    "name, reference",
    [
        ("name.yaml", "UKMOD country report (EUROMOD), page 38"),
        ("other_extension.yml", "UKMOD country report"),
        (
            "link_without_the_name.yaml",
            "https://www.iser.essex.ac.uk/research/publications/working-papers/"
            "cempa/cempa7-20.pdf#page=54",
        ),
        ("centre.yaml", "https://www.microsimulation.ac.uk/publications/"),
        ("escaped_letter.yaml", '"UK\\u004dOD country report"'),
        (
            "percent_escapes.yaml",
            "https://www.%69ser.essex.ac.uk/research/publications/working-papers/"
            "%63empa/%63empa7-20.pdf#page=54",
        ),
        (
            "capital_percent_escapes.yaml",
            "https://www.%49SER.essex.ac.uk/files/projects/%55KMOD/report.pdf",
        ),
        (
            "yaml_and_percent_escapes.yaml",
            '"https://www.\\x2569ser.essex.ac.uk/files/projects/report.pdf"',
        ),
        (
            "line_ends_in_a_quoted_link.yaml",
            '"https://www.is\\ner.essex.ac.uk/files/UK\\tMOD/EURO\\r\\nMOD.pdf#page=38"',
        ),
        (
            "line_end_in_a_block.yaml",
            "|\n    https://www.is\n    er.essex.ac.uk/files/projects/report.pdf",
        ),
        (
            "blank_lines_in_a_folded_block.yaml",
            ">-\n    https://www.is\n\n    er.essex.ac.uk/files/projects/UK\n\n"
            "    MOD/EURO\n\n    MOD_country_report.pdf#page=38",
        ),
        (
            "tabs_in_a_quoted_link.yaml",
            '"https://www.is\ter.essex.ac.uk/files/projects/UK\tMOD/EURO\t'
            'MOD_country_report.pdf#page=38"',
        ),
        (
            "blank_lines_in_a_plain_link.yaml",
            "https://www.is\n\n    er.essex.ac.uk/files/projects/UK\n\n"
            "    MOD/EURO\n\n    MOD_country_report.pdf#page=38",
        ),
    ],
)
def test_each_way_of_citing_the_report_is_found(tmp_path, name, reference):
    folder = tmp_path / "gov"
    folder.mkdir()
    body = "values:\n  2015-04-01: 5\nmetadata:\n  reference: {}\n"
    (folder / name).write_text(body.format(reference), encoding="utf-8")
    official = "https://www.legislation.gov.uk/uksi/1996/207/%73chedule/6"
    (folder / "official.yaml").write_text(body.format(official), encoding="utf-8")
    assert files_citing_the_report(tmp_path) == {f"gov/{name}"}
