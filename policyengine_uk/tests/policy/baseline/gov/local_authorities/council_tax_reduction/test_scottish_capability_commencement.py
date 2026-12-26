"""Commencement of the Scottish working-age scheme and UC capability rules."""

import pytest
from policyengine_core.parameters import ParameterNode

from policyengine_uk.system import COUNTRY_DIR, system


SCOTTISH_WORKING_AGE_PARAMETERS = (
    COUNTRY_DIR
    / "parameters"
    / "gov/local_authorities/scotland/council_tax_reduction/working_age"
)


@pytest.mark.parametrize(
    "date, in_effect", [("2022-03-31", False), ("2022-04-01", True)]
)
def test_scottish_working_age_ctr_scheme_starts_on_1_april_2022(date, in_effect):
    raw = ParameterNode(
        "working_age", directory_path=str(SCOTTISH_WORKING_AGE_PARAMETERS)
    )(date)
    assert raw.in_effect is in_effect
    assert raw.earnings_disregard.uc_lcw_element_counts is in_effect


@pytest.mark.parametrize(
    "date, assessment_counts, element_counts",
    [("2022-06-19", False, True), ("2022-06-20", True, False)],
)
def test_scottish_ctr_uc_capability_changes_on_20_june_2022(
    date, assessment_counts, element_counts
):
    raw = ParameterNode(
        "working_age", directory_path=str(SCOTTISH_WORKING_AGE_PARAMETERS)
    )(date)
    assert (
        raw.uc_lcw_assessment_counts,
        raw.earnings_disregard.uc_lcw_element_counts,
    ) == (
        assessment_counts,
        element_counts,
    )


@pytest.mark.parametrize("year, assessment_counts", [(2022, False), (2023, True)])
def test_scottish_ctr_annual_uc_capability_uses_30_april(year, assessment_counts):
    parameters = system.parameters(
        str(year)
    ).gov.local_authorities.scotland.council_tax_reduction.working_age
    assert parameters.uc_lcw_assessment_counts is assessment_counts
    assert parameters.earnings_disregard.uc_lcw_element_counts is not assessment_counts
