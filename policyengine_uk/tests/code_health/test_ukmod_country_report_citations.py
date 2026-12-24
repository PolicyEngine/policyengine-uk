"""Parameters cite official sources, not the UKMOD country report (#20).

The report describes another model. Legislation, DWP and HMRC publish the same
figures, so a parameter should cite them. The files listed here still cite the
report. Most of them hold a figure that the regulations do not give, so each
needs a decision on the figure before its citation can change. Do not add to
the list.
"""

from pathlib import Path

PARAMETERS_ROOT = Path(__file__).resolve().parents[2] / "parameters"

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


def test_no_other_parameter_cites_the_ukmod_country_report():
    paths = sorted(PARAMETERS_ROOT.rglob("*.yaml"))
    assert paths
    citing = {
        path.relative_to(PARAMETERS_ROOT).as_posix()
        for path in paths
        if "ukmod" in path.read_text(encoding="utf-8").lower()
    }
    assert not citing - STILL_CITE_THE_REPORT
