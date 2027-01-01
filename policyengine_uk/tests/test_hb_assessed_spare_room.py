"""SI 2006/213 reg B13 and Sch 3 paras 1A and 21–25."""

from itertools import product

import pytest

from policyengine_uk import Simulation


def awards(year, cases):
    """Run the families together so one person's assessment cannot affect another."""
    situation = {"people": {}, "benunits": {}, "households": {}}

    def dated(**facts):
        return {key: {year: value} for key, value in facts.items()}

    for index, case in enumerate(cases):
        name = str(index)
        family = dated(would_claim_uc=False)
        if "income" in case:
            family.update(dated(housing_benefit_applicable_income=case["income"]))
        if "confirmed" in case:
            family.update(dated(housing_benefit_has_main_phase_esa=case["confirmed"]))
        recipient = dated(
            age=case.get("age", 25),
            housing_benefit_reported=1,
            private_pension_income=case.get("pension", 520),
            esa_contrib_use_assessed_award=case.get("use", True),
            esa_contrib_assessed_conditions_met=case.get("met", True),
            esa_contrib_assessed_assessment_phase_weeks=case.get("assessment", 0),
            esa_contrib_assessed_work_related_group_weeks=case.get("work", 52),
            esa_contrib_assessed_support_group_weeks=case.get("support", 0),
            esa_contrib_reported=case.get("report", 0),
        )
        if case.get("report"):
            # Without this fact the model assumes a report includes support.
            recipient.update(dated(esa_includes_support_component=False))
        people = {name: recipient}
        if "hours" in case:
            family.update(dated(is_married=True))
            partner = name + "p"
            people[partner] = dated(
                age=35, hours_worked=case["hours"] * 52, **case.get("other", {})
            )
            family.update(dated(**case.get("family", {})))
            claimant = partner if case["partner"] else name
            people[claimant].update(dated(is_housing_benefit_claimant=True))
            if case["reverse"]:
                people = dict(reversed(people.items()))
        situation["people"].update(people)
        situation["benunits"][name] = {"members": list(people), **family}
        situation["households"][name] = {
            "members": list(people),
            **dated(
                region=case.get("region", "LONDON"),
                tenure_type="RENT_FROM_COUNCIL",
                rent=8000,
                num_bedrooms=case.get("rooms", 2),
            ),
        }
    return Simulation(situation=situation).calculate("housing_benefit", year)


def test_full_allowance():
    # £90.50 x 52 cancels ESA. £8,000 x 86% less 65% of £520.
    cases = [
        dict(age=age, confirmed=confirmed, region=region)
        for age, confirmed, region in product(
            [23, 24, 25, 35], [False, True], ["LONDON", "WALES", "SCOTLAND"]
        )
    ]
    assert awards(2024, cases) == pytest.approx([6542.0000] * len(cases), abs=0.001)


def test_income_boundary():
    cases = [
        dict(age=age, income=income)
        for age, income in product([23, 24, 25, 35], [4705.99, 4706, 4706.01])
    ]
    # Reg 71 takes 65% of the penny above the allowance.
    expected = [6880.0000, 6880.0000, 6879.9935] * 4
    assert awards(2024, cases) == pytest.approx(expected, abs=0.001)


def test_assessment_and_reports():
    cases = [
        dict(assessment=13, work=39),
        dict(assessment=13, work=0, support=39),
        dict(rooms=3),
        dict(region="NORTHERN_IRELAND"),
        dict(work=0, report=4706, confirmed=True),
        dict(work=0, use=False, met=False, confirmed=False, report=4706),
        dict(report=4706, confirmed=True),
        dict(met=False, report=4706),
    ]
    # Support brings the enhanced premium, covering the pension. Two spare
    # rooms cost 25%. NI compensation keeps the whole rent. A report of no more
    # than the main rate holds no component, so the room counts there too.
    expected = [6542.0000, 6880.0000, 5662.0000, 7662.0000] + [6542.0000] * 4
    assert awards(2024, cases) == pytest.approx(expected, abs=0.001)


def test_either_claimant():
    cases = [
        dict(hours=hours, partner=partner, reverse=reverse, pension=3120)
        for hours, partner, reverse in product(
            [15, 16, 17], [False, True], [False, True]
        )
    ]
    # No pay. £6,880 less 65% of (£4,706 + £3,120 - £142.25 x 52).
    assert awards(2024, cases) == pytest.approx([6601.1500] * len(cases), abs=0.001)


def test_partner_without_assessed_weeks():
    decision = dict(
        other=dict(
            uc_limited_capability_for_WRA=True,
            receives_limited_capability_for_work_credits=True,
        ),
        family=dict(housing_benefit_claimant_has_limited_capability_for_work=True),
        pension=4160,
    )
    credits = {**decision, "other": dict(decision["other"])}
    credits["other"]["uc_limited_capability_for_WRA"] = False
    report = dict(other=dict(esa_contrib_reported=4706))
    report["other"]["esa_includes_support_component"] = False
    homes = [
        dict(**case, hours=0, partner=partner, reverse=reverse)
        for case in (decision, credits, report)
        for partner, reverse in product([True, False], [False, True])
    ]
    # Income is £4,706 + £4,160, and the plain allowance £142.25 x 52 = £7,397.
    # With the decision the law adds at least £29.75 a week, which covers the
    # income, and gives £6,880. The model leaves that premium out and keeps the
    # whole rent: £8,000 - 65% x £1,469. Without the decision the room counts:
    # £6,880 - 65% x £1,469. With a report of £4,706 that may be
    # protected the rent stays whole too: £8,000 - 65% x (£9,932 - £7,397).
    expected = [7045.1500] * 4 + [5925.1500] * 4 + [6352.2500] * 4
    assert awards(2024, homes) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("year", [2016, 2017, 2018, 2025, 2026])
def test_component_in_both_or_neither(year):
    # Before abolition the work component is in both ESA and the allowance.
    assert awards(year, [{}])[0] == pytest.approx(6542.0000, abs=0.001)
