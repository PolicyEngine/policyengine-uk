"""A Newham student counts as part-time only by an entry of their own."""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2025


def homes(entries, entered_for=YEAR):
    """Homes of a pensioner and a student who share an £1,800 bill. Each entry
    is the student's ``is_in_full_time_education`` for the year ``entered_for``, or
    None to leave it out."""
    people, benunits, households = {}, {}, {}
    for i, full_time in enumerate(entries):
        student = {"age": 40, "in_HE": True, "private_pension_income": 7_000}
        if full_time is not None:
            student["is_in_full_time_education"] = {entered_for: full_time}
        people |= {
            f"pensioner_{i}": {"age": 75, "is_household_head": True},
            f"student_{i}": student,
        }
        benunits |= {
            f"pensioner_family_{i}": {
                "members": [f"pensioner_{i}"],
                "would_claim_uc": False,
                "would_claim_council_tax_reduction": True,
            },
            f"student_family_{i}": {
                "members": [f"student_{i}"],
                "liable_for_share_of_household_rent": True,
                "would_claim_uc": False,
                "would_claim_council_tax_reduction": True,
            },
        }
        households[f"home_{i}"] = {
            "members": [f"pensioner_{i}", f"student_{i}"],
            "region": "LONDON",
            "local_authority": "NEWHAM",
            "tenure_type": "RENT_PRIVATELY",
            "council_tax": 1_800,
            "savings": 0,
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def pensioners_reduction(simulation):
    return simulation.calculate("council_tax_benefit", YEAR)[::2]


@pytest.mark.parametrize("others", [[], [True], [False], [True, False]])
def test_somebody_elses_entry_changes_no_home(others):
    # Left out, the student counts as full-time: the pensioner has the bill.
    # Part-time, both are liable and the pensioner has half of it.
    expected = {None: 1_800, True: 1_800, False: 900}
    entries = [None, *others]
    np.testing.assert_allclose(
        pensioners_reduction(homes(entries)), [expected[e] for e in entries], atol=0.01
    )


def test_an_entry_for_the_year_before_holds_for_its_own_student_only():
    simulation = homes([None, False], entered_for=YEAR - 1)
    np.testing.assert_allclose(
        pensioners_reduction(simulation), [1_800, 900], atol=0.01
    )


def test_an_entry_that_starts_after_january_is_not_read_as_part_time():
    # The value for the year doesn't come from it, so it's as if it weren't there.
    simulation = homes([True, None], entered_for=f"{YEAR}-06")
    np.testing.assert_allclose(
        pensioners_reduction(simulation), [1_800, 1_800], atol=0.01
    )


def test_a_later_entry_for_everybody_counts():
    simulation = homes([None, True])
    simulation.set_input("is_in_full_time_education", YEAR, np.zeros(4, dtype=bool))
    np.testing.assert_allclose(pensioners_reduction(simulation), [900, 900], atol=0.01)
