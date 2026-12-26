"""Childcare Grant for a student whose family uses Tax-Free Childcare.

A student gets no Childcare Grant "during any entitlement period for which A or
A's partner has made a valid declaration of eligibility under the Childcare
Payments Act 2014 in relation to any child" (SI 2011/1986 reg. 45(3B)). The
year's grant is multiplied by the days on which the student qualifies, over the
days of the year (reg. 47(2A) to (2BA)). So a declaration takes away the grant
for its own quarter, for all the children, and leaves the rest of the year.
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


@pytest.mark.parametrize("child", [ON_DLA, ENTERED_AS_DISABLED], ids=["dla", "entered"])
@pytest.mark.parametrize(
    "quarters, grant, top_up",
    [
        (0, 4_420, 0),
        (1, 3_315, 260),
        (2, 2_210, 520),
        (3, 1_105, 780),
        (4, 0, 1_040),
        (None, 0, 1_040),
    ],
)
def test_the_grant_falls_only_for_the_quarters_declared(child, quarters, grant, top_up):
    """5,200 of childcare for one child: 85% is 4,420 over the year, and the
    top-up is 20%."""
    assert family(child, quarters=quarters) == pytest.approx([grant, top_up], abs=0.01)


def test_a_child_with_no_top_up_keeps_the_grant_for_the_year():
    """A child of 13 with no benefit has no account to declare for."""
    assert family(CHILD) == pytest.approx([4_420, 0], abs=0.01)


def test_a_declaration_for_one_child_covers_the_grant_for_all():
    """Two children, 10,400 of childcare: 8,840 of grant over the year. The
    scheme is open to the child of 5 only, and its two quarters take away half
    of the whole grant."""
    assert family(FIVE, CHILD, quarters=2) == pytest.approx([4_420, 520], abs=0.01)
    assert family(FIVE, CHILD) == pytest.approx([0, 1_040], abs=0.01)


@pytest.mark.parametrize("quarters, days", [(None, 153), (2, 153), (1, 91.25)])
def test_the_grant_returns_when_the_scheme_closes_to_the_last_child(quarters, days):
    """A child born on 5 May 2015 can have a declaration until 5 September
    2026, 153 days of 2026-27. Nobody can declare for them after that."""
    child = dict(CHILD, age=11, date_of_birth=20150505)
    expected = [4_420 * (1 - days / 365), 1_040 * days / 365]
    assert family(child, quarters=quarters) == pytest.approx(expected, abs=0.02)


def test_the_weekly_limit_is_shared_out_too():
    """14,000 of childcare: 85% is 11,900, more than 52 weeks at the limit for
    one child. A quarter of either is taken away."""
    child = dict(ON_DLA, childcare_expenses=14_000)
    year_at_the_limit = family(child, quarters=0)[0]
    assert 5_000 < year_at_the_limit < 11_900
    assert family(child, quarters=1)[0] == pytest.approx(
        year_at_the_limit * 3 / 4, abs=0.01
    )


def test_support_that_ends_the_grant_for_the_year_still_does():
    """The childcare element of Universal Credit or Working Tax Credit (reg.
    45(3)) is not limited to a period."""
    for element in ("uc_childcare_element", "WTC_childcare_element"):
        people = {"parent": STUDENT, "child": ON_DLA}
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
                        "tax_free_childcare_eligible_declaration_periods": {2026: 1},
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
