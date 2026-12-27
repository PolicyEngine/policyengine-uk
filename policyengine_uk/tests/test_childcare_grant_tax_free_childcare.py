"""Childcare Grant for a student whose family uses Tax-Free Childcare.

A student gets no Childcare Grant "during any entitlement period for which A or
A's partner has made a valid declaration of eligibility under the Childcare
Payments Act 2014 in relation to any child" (SI 2011/1986 reg. 45(3B)). The
year's grant is multiplied by the days on which the student qualifies, over the
days of the year (reg. 47(2A) to (2BA)). So a declaration takes away the grant
for all the children, and leaves the rest of the year.

The last declared period lasts three months, HMRC can add two (SI 2015/522 reg.
5(1A)), and it can start on any day until the scheme closes to the child. So it
runs on for nought to five months. The model does not hold the day it ends, and the
grant returns four months after the scheme closes to the family's last child. One to three declaration periods have no dates, so for a family that
enters such a number any top-up takes away the grant of the whole year.
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.dfe.childcare_grant._tax_free_childcare import (
    LAST_PERIOD_RUNS_ON,
)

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
# The scheme closes to the child of 11 on 5 September 2026, after 153 days. Four
# months later, 212 days less a third of the year are left for the grant.
LEFT = 212 / 365 - 1 / 3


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
        # has no top-up and the grant stays. With no entry the family is taken
        # to keep the grant: it is worth more, and a declaration would end it.
        (ON_DLA, 0, 4_420, 0),
        (ON_DLA, 1, 4_420, 0),
        (ON_DLA, 3, 4_420, 0),
        (ON_DLA, 4, 0, 1_040),
        (ON_DLA, None, 4_420, 0),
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


def test_a_benefit_counts_where_the_grant_is_lost_anyway():
    """A child of 5 has an account all year, which ends the grant for both children.
    The child of 13 on Disability Living Allowance then gets a top-up too."""
    assert family(FIVE, ON_DLA) == pytest.approx([0, 2_080], abs=0.01)
    # An account for the child of 11 ends in September, and so would the top-up.
    assert family(ELEVEN, ON_DLA) == pytest.approx(
        [8_840 * LEFT, 1_040 * 153 / 365], abs=0.02
    )


def test_a_child_with_no_top_up_keeps_the_grant_for_the_year():
    """A child of 13 with no benefit has no account to declare for."""
    assert family(CHILD) == pytest.approx([4_420, 0], abs=0.01)


def test_a_declaration_for_one_child_covers_the_grant_for_all():
    """Two children, 10,400 of childcare: 8,840 of grant over the year. The
    scheme is open to the child of 5 only, all year. If the younger is 11, the
    end of the year keeps the grant for both."""
    assert family(FIVE, CHILD) == pytest.approx([0, 1_040], abs=0.01)
    assert family(ELEVEN, CHILD) == pytest.approx(
        [8_840 * LEFT, 1_040 * 153 / 365], abs=0.02
    )


def test_an_account_can_be_open_for_a_child_with_no_top_up():
    """The family pays for childcare for the child of 11 only, or uses no
    account for the child of 5. It can still declare for the child of 5 all
    year, so the grant does not return in either case. The family of a child
    of 5 with no childcare and a child of 13 has no top-up and keeps it."""
    no_childcare = dict(FIVE, childcare_expenses=0)
    no_account = dict(FIVE, tax_free_childcare_spend_routed_share=0)
    top_up = 1_040 * 153 / 365
    for quarters in (None, 4):
        assert family(ELEVEN, no_childcare, quarters=quarters) == pytest.approx(
            [0, top_up], abs=0.02
        )
    eleven = dict(ELEVEN, tax_free_childcare_spend_routed_share=1)
    assert family(eleven, no_account) == pytest.approx([0, top_up], abs=0.02)
    assert family(CHILD, no_childcare) == pytest.approx([4_420, 0], abs=0.02)


def test_a_top_up_that_rests_on_a_benefit():
    """A child of 16 on Disability Living Allowance with special educational
    needs stops on 5 September 2026. The family also has a child of 5 with no
    childcare, and may have declared for the older only. With no entry the family
    keeps the grant. With four periods entered, by law the grant is 727 to 2,567, or none if it declared for both. 1,093.90 is nearer to
    each than the whole 4,420. For a child entered as disabled the family is
    taken to declare for both, and has no grant."""
    no_childcare = dict(FIVE, childcare_expenses=0)
    sixteen = dict(
        CHILD,
        age=16,
        date_of_birth=20100505,
        childcare_grant_child_has_special_educational_needs=True,
    )
    top_up = 1_040 * 153 / 365
    on_dla = dict(sixteen, dla_sc_category="MIDDLE")
    for quarters, expected in ((None, [4_420, 0]), (4, [4_420 * LEFT, top_up])):
        result = family(on_dla, no_childcare, quarters=quarters)
        assert result == pytest.approx(expected, abs=0.02)
    assert family(
        dict(sixteen, is_disabled_for_benefits=True), no_childcare
    ) == pytest.approx([0, top_up], abs=0.02)


@pytest.mark.parametrize(
    "quarters, grant, top_up", [(None, LEFT, 153), (4, LEFT, 153), (2, 0, 76.5)]
)
def test_the_grant_returns_when_the_scheme_closes_to_the_last_child(
    quarters, grant, top_up
):
    """A child born on 5 May 2015 can have a declaration until 5 September
    2026, 153 days of 2026-27. The grant of a year is 4,420, and 1,093.90
    is left. By law it is 2,567 for 212 days if the last period ends on 5
    September, 1,477 for 122 days if it starts then and lasts three months, and
    727 for 60 days if it lasts five."""
    expected = [4_420 * grant, 1_040 * top_up / 365]
    assert family(ELEVEN, quarters=quarters) == pytest.approx(expected, abs=0.02)


def test_the_weekly_limit_is_shared_out_too():
    """14,000 of childcare: 85% is 11,900, more than 52 weeks at the limit for
    one child. The end of the year keeps its share of the limit."""
    child = dict(ELEVEN, childcare_expenses=14_000)
    year_at_the_limit = family(child, quarters=0)[0]
    assert 5_000 < year_at_the_limit < 11_900
    assert family(child)[0] == pytest.approx(year_at_the_limit * LEFT, abs=0.02)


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


def test_the_grant_is_nearer_to_the_law_than_none_or_a_whole_years():
    """The scheme closes to a child on a day from 1 to 7 September, and the last
    period ends on that day or up to 152 days later."""
    for left in range(210, 217):
        grant = left - 365 * LAST_PERIOD_RUNS_ON
        for by_law in range(left - 152, left + 1):
            assert abs(grant - by_law) <= min(by_law, 365 - by_law)
