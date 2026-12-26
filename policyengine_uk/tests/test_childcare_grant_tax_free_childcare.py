"""Childcare Grant for a student whose family uses Tax-Free Childcare.

A student gets no Childcare Grant "during any entitlement period for which A or
A's partner has made a valid declaration of eligibility under the Childcare
Payments Act 2014 in relation to any child" (SI 2011/1986 reg. 45(3B)). The
year's grant is multiplied by the days on which the student qualifies, over the
days of the year (reg. 47(2A) to (2BA)). So a declaration takes away the grant
while the scheme is open to the child, for all the children, and leaves the rest
of the year. One to three declaration periods have no dates, so for a family that
enters such a number any top-up takes away the grant of the whole year.
"""

import pytest

from policyengine_uk import Simulation

GRANT, TOP_UP = "childcare_grant", "tax_free_childcare"
STUDENT = dict(
    age=39,
    employment_income=14_000,
    hours_worked=1_900,
    is_parent=True,
    is_claimant_or_partner=True,
    childcare_grant_full_time_student=True,
    childcare_grant_student_finance_eligible=True,
)
CHILD = dict(
    age=13,
    date_of_birth=20130505,
    childcare_expenses=5_200,
    is_parent=False,
    is_claimant_or_partner=False,
)
ON_DLA = dict(CHILD, dla_sc_category="MIDDLE")
ENTERED_AS_DISABLED = dict(CHILD, is_disabled_for_benefits=True)
FIVE = dict(CHILD, age=5, date_of_birth=20210201)
ELEVEN = dict(CHILD, age=11, date_of_birth=20150505)


def family(*children, quarters=None, parent=STUDENT, year=2026, **benunit):
    """The family's Childcare Grant and Tax-Free Childcare. It claims no
    Universal Credit."""
    people = {
        f"person{i}": {name: {year: value} for name, value in inputs.items()}
        for i, inputs in enumerate((parent, *children))
    }
    members = list(people)
    inputs = dict(
        would_claim_uc=False,
        uc_childcare_element=0,
        WTC_childcare_element=0,
        **benunit,
    )
    if quarters is not None:
        inputs["tax_free_childcare_eligible_declaration_periods"] = quarters
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": members,
                    **{name: {year: value} for name, value in inputs.items()},
                }
            },
            "households": {"home": {"members": members, "region": {year: "LONDON"}}},
        }
    )
    return [float(simulation.calculate(name, year).sum()) for name in (GRANT, TOP_UP)]


@pytest.mark.parametrize(
    "child, quarters, grant, top_up",
    [
        # With one to three quarters the benefit does not count, so the child
        # has no top-up and the grant stays.
        (ON_DLA, 0, 4_420, 0),
        (ON_DLA, 1, 4_420, 0),
        (ON_DLA, 3, 4_420, 0),
        (ON_DLA, 4, 0, 1_040),
        (ON_DLA, None, 0, 1_040),
        (ENTERED_AS_DISABLED, 0, 4_420, 0),
        (ENTERED_AS_DISABLED, 1, 0, 260),
        (ENTERED_AS_DISABLED, 2, 0, 520),
        (ENTERED_AS_DISABLED, 3, 0, 780),
        (ENTERED_AS_DISABLED, 4, 0, 1_040),
        (ENTERED_AS_DISABLED, None, 0, 1_040),
    ],
)
def test_the_grant_and_the_quarters_entered(child, quarters, grant, top_up):
    """5,200 of childcare for one child: 85% is 4,420 over the year, and the
    top-up is 20%."""
    assert family(child, quarters=quarters) == pytest.approx([grant, top_up], abs=0.01)


def test_a_child_with_no_top_up_keeps_the_grant_for_the_year():
    """A child of 13 with no benefit has no account to declare for."""
    assert family(CHILD) == pytest.approx([4_420, 0], abs=0.01)


def test_a_declaration_for_one_child_covers_the_grant_for_all():
    """Two children, 10,400 of childcare: 8,840 of grant over the year. The
    scheme is open to the child of 5 only, all year. If it closes to the
    younger on 5 September 2026, after 153 days, the other 212 days keep the
    grant for both."""
    assert family(FIVE, CHILD) == pytest.approx([0, 1_040], abs=0.01)
    assert family(ELEVEN, CHILD) == pytest.approx(
        [8_840 * 212 / 365, 1_040 * 153 / 365], abs=0.02
    )


@pytest.mark.parametrize(
    "quarters, grant, top_up", [(None, 212, 153), (4, 212, 153), (2, 0, 76.5)]
)
def test_the_grant_returns_when_the_scheme_closes_to_the_last_child(
    quarters, grant, top_up
):
    """A child born on 5 May 2015 can have a declaration until 5 September
    2026, 153 days of 2026-27. Nobody can declare for them after that."""
    expected = [4_420 * grant / 365, 1_040 * top_up / 365]
    assert family(ELEVEN, quarters=quarters) == pytest.approx(expected, abs=0.02)


def test_the_weekly_limit_is_shared_out_too():
    """14,000 of childcare: 85% is 11,900, more than 52 weeks at the limit for
    one child. 212 of 365 days keep their share of the limit."""
    child = dict(ELEVEN, childcare_expenses=14_000)
    year_at_the_limit = family(child, quarters=0)[0]
    assert 5_000 < year_at_the_limit < 11_900
    assert family(child)[0] == pytest.approx(year_at_the_limit * 212 / 365, abs=0.02)


def test_support_that_ends_the_grant_for_the_year_still_does():
    """The childcare element of Universal Credit or Working Tax Credit (reg.
    45(3)) is not limited to a period."""
    for element in ("uc_childcare_element", "WTC_childcare_element"):
        people = {"parent": STUDENT, "child": ELEVEN}
        simulation = Simulation(
            situation={
                "people": {
                    name: {k: {2026: v} for k, v in inputs.items()}
                    for name, inputs in people.items()
                },
                "benunits": {
                    "family": {
                        "members": list(people),
                        "would_claim_uc": {2026: False},
                        "uc_childcare_element": {2026: 0},
                        "WTC_childcare_element": {2026: 0},
                        element: {2026: 1_000},
                    }
                },
                "households": {
                    "home": {"members": list(people), "region": {2026: "LONDON"}}
                },
            }
        )
        assert simulation.calculate(GRANT, 2026).sum() == 0
