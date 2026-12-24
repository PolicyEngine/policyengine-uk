import pytest

from policyengine_uk.tests.test_current_education_order import (
    enrolment,
    expected_enrolment,
    household_simulation,
)

YEARS = range(2023, 2034)
BABY = ({year: 0 for year in YEARS}, {2024: "NOT_IN_EDUCATION"})


@pytest.mark.parametrize("start", [0, 3, 6, 10, 13, 15, 17, 19])
@pytest.mark.parametrize("target", [2024, 2025, 2026, 2028, 2032])
def test_a_neighbours_entry_leaves_a_childs_enrolment_to_their_own_age(start, target):
    child = ({year: start + year - 2023 for year in YEARS}, {})
    found = [str(x) for x in enrolment(household_simulation([BABY, child]), target)]
    assert found == [expected_enrolment(target, *p) for p in (BABY, child)]
