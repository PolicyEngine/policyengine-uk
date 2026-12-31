"""Family-only DOB eligibility and its inherited annual/input contracts.

SI 2002/2007 reg 7(2)(a), amended by SI 2017/387 reg 4(b), requires a
responsible child/QYP born strictly before 6 April 2017. The 2024 cash
oracles use child 3,455 and family 545, zero income and a reported
continuing claim. By the day, rounded up to the penny (SI 2002/2008 reg 8(3)),
they are 9.47 x 365 = 3,456.55 and 1.50 x 365 = 547.50.
"""

from pathlib import Path

import pytest

from policyengine_core.parameters.helpers import load_parameter_file
from policyengine_uk import CountryTaxBenefitSystem, Simulation

PREFIX = "gov.dwp.tax_credits.child_tax_credit.eligibility."


def situation(children, year=2024, parent=None, benunit_inputs=None):
    facts = {"parent": {"age": 35, "child_tax_credit_reported": 1}}
    facts["parent"].update(parent or {})
    facts.update(children)
    people = {
        name: {key: {year: value} for key, value in person.items()}
        for name, person in facts.items()
    }
    members = list(people)
    return {
        "people": people,
        "benunits": {
            "family": {
                "members": members,
                "would_claim_uc": {year: False},
                **{key: {year: value} for key, value in (benunit_inputs or {}).items()},
            }
        },
        "households": {"home": {"members": members}},
    }


def child(born=20170406, age=7, **other):
    return {"child": {"age": age, "date_of_birth": born, **other}}


def assert_cash(sim, expected, year=2024):
    assert sim.calculate("child_tax_credit", year)[0] == pytest.approx(
        expected, abs=0.01
    )
    assert sim.calculate("tax_credits", year)[0] == pytest.approx(expected, abs=0.01)


def test_raw_commencement_and_annual_mapping_preserve_prior_supported_years():
    root = Path(__file__).resolve().parents[1] / "parameters"
    applies = load_parameter_file(
        str(
            root
            / "gov/dwp/tax_credits/child_tax_credit/eligibility/family_element_birth_date_condition_applies.yaml"
        ),
        name="applies",
    )
    cutoff = load_parameter_file(
        str(
            root
            / "gov/dwp/tax_credits/child_tax_credit/eligibility/family_element_born_before.yaml"
        ),
        name="cutoff",
    )
    assert (
        applies("2015-01-01") is False
    )  # Existing coverage anchor, not legal commencement.
    assert applies("2017-04-05") is False
    assert applies("2017-04-06") is True
    assert cutoff.values_list[-1].instant_str == "2017-04-06"
    assert cutoff("2017-04-06") == 20170406
    system = CountryTaxBenefitSystem()
    for year, expected in [(2015, False), (2016, False), (2017, True), (2024, True)]:
        p = system.parameters(
            str(year)
        ).gov.dwp.tax_credits.child_tax_credit.eligibility
        assert p.family_element_birth_date_condition_applies == expected


# 545 / 366 is 1.49 a day in 2015-16, and 545 / 365 is 1.50 in 2016-17.
@pytest.mark.parametrize("year,amount", [(2015, 545.34), (2016, 547.50)])
def test_prior_supported_years_keep_the_existing_flat_family_element(year, amount):
    sim = Simulation(situation=situation(child((year - 1) * 10000 + 406, 1), year))
    assert sim.calculate("CTC_family_element", year)[0] == pytest.approx(amount)


def test_annual_2017_uses_the_qualified_april_condition():
    sim = Simulation(situation=situation(child(20170406, 0), 2017))
    assert_cash(sim, 2781.30, 2017)  # 2,780 / 365 is 7.62 a day; family 0.
    assert sim.calculate("CTC_family_element", 2017)[0] == 0


def test_a_genuine_qualifying_young_person_can_unlock_the_family_element():
    sim = Simulation(
        situation=situation(
            child(20060901, 18, current_education="UPPER_SECONDARY"), parent={"age": 45}
        )
    )
    assert sim.calculate(
        "is_child_or_qualifying_young_person_for_child_tax_credit", 2024
    ).tolist() == [False, True]
    assert_cash(sim, 4004.05)


def test_an_older_excluded_member_cannot_unlock_a_younger_childs_family_element():
    # Existing looked-after proxy excludes the older child; its wider legal
    # limitations are unchanged. Adult claimants are also outside the mask.
    sim = Simulation(
        situation=situation(
            {
                "older": {
                    "age": 10,
                    "date_of_birth": 20140405,
                    "is_looked_after_by_local_authority": True,
                },
                **child(),
            },
            parent={"age": 40},
        )
    )
    assert sim.calculate(
        "is_child_or_qualifying_young_person_for_child_tax_credit", 2024
    ).tolist() == [False, False, True]
    assert_cash(sim, 3456.55)
    assert sim.calculate("CTC_family_element", 2024)[0] == 0


def test_multiple_qualifying_children_receive_one_flat_family_amount():
    sim = Simulation(
        situation=situation(
            {
                "older": {"age": 10, "date_of_birth": 20140405},
                "younger": {"age": 8, "date_of_birth": 20160405},
            }
        )
    )
    assert_cash(sim, 7460.60)  # 2 * 3456.55 + one 547.50, not 547.50 per child.
    assert sim.calculate("CTC_family_element", 2024)[0] == 547.5


@pytest.mark.parametrize("months,expected", [(5, 3456.55), (6, 3456.55), (7, 4004.05)])
def test_partial_dob_inputs_retain_the_existing_annual_age_fallback(months, expected):
    sim = Simulation(
        situation=situation(
            child(0, 7, months_since_last_birthday=months),
            parent={"date_of_birth": 19890101},
        )
    )
    assert_cash(sim, expected)


def test_birth_year_override_does_not_replace_the_existing_dob_helper():
    sim = Simulation(situation=situation(child(0, 7, birth_year=2000)))
    assert_cash(sim, 3456.55)


@pytest.mark.parametrize(
    "born,cutoff,expected,individual_exempt",
    [(20170406, 20170407, 4004.05, False), (20170405, 20170405, 3456.55, True)],
)
def test_family_cutoff_reforms_do_not_move_the_individual_element_cutoff(
    born, cutoff, expected, individual_exempt
):
    sim = Simulation(
        situation=situation(child(born)),
        reform={PREFIX + "family_element_born_before": cutoff},
    )
    assert_cash(sim, expected)
    assert (
        bool(sim.calculate("is_CTC_child_limit_exempt", 2024)[1]) is individual_exempt
    )


def test_family_activation_is_independently_reformable():
    sim = Simulation(
        situation=situation(child()),
        reform={PREFIX + "family_element_birth_date_condition_applies": False},
    )
    assert_cash(sim, 4004.05)


def test_individual_element_exception_does_not_waive_the_family_condition():
    sim = Simulation(
        situation=situation(child()),
        reform={"gov.contrib.two_child_limit.age_exemption.child_tax_credit": 10},
    )
    assert bool(sim.calculate("is_CTC_child_limit_exempt", 2024)[1])
    assert_cash(sim, 3456.55)
    assert sim.calculate("CTC_family_element", 2024)[0] == 0


@pytest.mark.parametrize("reverse", [False, True])
def test_family_boundaries_are_local_across_units_member_and_request_order(reverse):
    people, benunits = {}, {}
    for name, born in [("before", 20170405), ("on", 20170406)]:
        inputs = situation(child(born))
        names = [name + "_parent", name + "_child"]
        people.update(
            {new: value for new, value in zip(names, inputs["people"].values())}
        )
        benunits[name] = {
            "members": names[::-1] if reverse else names,
            "would_claim_uc": {2024: False},
        }
    if reverse:
        people = dict(reversed(list(people.items())))
        benunits = dict(reversed(list(benunits.items())))
    sim = Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": {"shared": {"members": list(people)}},
        }
    )
    if reverse:
        sim.calculate("is_CTC_child_limit_exempt", 2024)
        sim.calculate("CTC_family_element", 2024)
    for variable in ["child_tax_credit", "tax_credits"]:
        values = dict(
            zip(sim.populations["benunit"].ids, sim.calculate(variable, 2024))
        )
        assert values == pytest.approx({"before": 4004.05, "on": 3456.55}, abs=0.01)


@pytest.mark.parametrize(
    "variable,amount", [("CTC_family_element", 123), ("child_tax_credit", 222)]
)
def test_explicit_amount_inputs_remain_overrides_not_entitlement_proof(
    variable, amount
):
    sim = Simulation(situation=situation(child(), benunit_inputs={variable: amount}))
    assert sim.calculate(variable, 2024)[0] == amount
    if variable == "CTC_family_element":
        assert_cash(sim, 3579.55)  # 3456.55 + explicitly supplied 123.


def test_scheme_closure_still_overrides_an_old_childs_family_qualification():
    sim = Simulation(situation=situation(child(20170405, 8), 2025))
    assert_cash(sim, 0, 2025)


# Historical maximum-component controls. These are nominal FY means, not
# SI 2002/2008's rounded daily cash or a historical paid-award certification.
def _historical_family_situation(year, births, *, eligible=True):
    from datetime import date

    people = {
        "parent": {
            "age": {year: 35},
            "child_tax_credit_reported": {year: 1},
            "is_child_or_qualifying_young_person_for_child_tax_credit": {year: False},
        }
    }
    reference = date(year, 10, 6)
    for index, born in enumerate(births):
        birthday = date.fromisoformat(born)
        # The existing DOB API measures age on 6 October. A not-yet-born
        # directed cohort member has negative reference age, rather than
        # bypassing the existing calendar/age validation.
        age = (
            reference.year
            - birthday.year
            - ((reference.month, reference.day) < (birthday.month, birthday.day))
        )
        people[f"child{index}"] = {
            "age": {year: age},
            "date_of_birth": {year: int(born.replace("-", ""))},
            "is_child_or_qualifying_young_person_for_child_tax_credit": {year: True},
        }
    members = list(people)
    return {
        "people": people,
        "benunits": {
            "family": {
                "members": members,
                "is_CTC_eligible": {year: eligible},
                "would_claim_uc": {year: False},
            }
        },
        "households": {"home": {"members": members}},
    }


@pytest.mark.parametrize(
    "name,year,births,expected",
    [
        ("full-leap-FY", 2007, ["2007-04-06"], 1090.0),
        ("first-birthday-inside-FY", 2008, ["2007-10-06"], 818.2465753424658),
        ("first-child-birth-inside-FY", 2008, ["2008-10-06"], 543.5068493150685),
        (
            "birth-with-older-qualified-child",
            2008,
            ["2000-01-01", "2008-10-06"],
            816.7534246575342,
        ),
        (
            "twins-one-family-rate",
            2008,
            ["2008-10-06", "2008-10-06"],
            543.5068493150685,
        ),
        (
            "disjoint-infant-intervals",
            2008,
            ["2007-04-07", "2009-04-04"],
            549.4794520547945,
        ),
        ("overlap-union-covers-FY", 2008, ["2007-10-06", "2008-10-01"], 1090.0),
        (
            "late-first-child-in-second-calendar-year",
            2010,
            ["2011-01-01"],
            283.6986301369863,
        ),
        (
            "late-birth-with-older-child",
            2010,
            ["2000-01-01", "2011-01-01"],
            686.8493150684932,
        ),
        ("leap-born-first-birthday-March1", 2008, ["2008-02-29"], 1036.2465753424658),
        ("baby-abolished-FY2011", 2011, ["2011-01-01"], 545.0),
        ("FY2011-first-child-midyear-ordinary-only", 2011, ["2011-10-06"], 272.5),
        ("first-birthday-on-April5", 2008, ["2008-04-05"], 1088.5068493150684),
        ("first-birthday-on-April6", 2008, ["2008-04-06"], 1090.0),
    ],
    ids=lambda value: value if isinstance(value, str) else None,
)
def test_historical_family_nominal_rate(name, year, births, expected):
    # Independent calendar/Fraction oracles: sum the union of qualifying
    # base days and the union of under-one days; never round either daily
    # component as money. Feb 29 first birthdays are March 1, not February 28.
    sim = Simulation(situation=_historical_family_situation(year, births))
    assert sim.calculate("CTC_family_element", year)[0] == pytest.approx(
        expected, abs=0.001
    )


def test_historical_parameter_commencement_and_baby_abolition():
    root = (
        Path(__file__).resolve().parents[1]
        / "parameters/gov/dwp/tax_credits/child_tax_credit"
    )
    family = load_parameter_file(
        str(root / "elements/family_element.yaml"), name="family"
    )
    baby = load_parameter_file(str(root / "elements/baby_addition.yaml"), name="baby")
    applies = load_parameter_file(
        str(root / "eligibility/family_element_birth_date_condition_applies.yaml"),
        name="applies",
    )
    assert family("2003-04-05") is None
    assert family("2003-04-06") == 545
    assert family("2010-04-06") == 545
    assert family("2024-04-06") == 545
    assert not family.metadata.get("uprating")
    assert baby("2003-04-05") is None
    assert baby("2003-04-06") == 545
    assert baby("2011-04-05") == 545
    assert baby("2011-04-06") == 0
    assert not baby.metadata.get("uprating")
    assert applies("2003-04-06") is False
    assert applies("2017-04-06") is True


@pytest.mark.parametrize("year", [2002, 2003, 2010, 2011, 2014])
def test_historical_no_qualifying_child_or_assessed_eligibility_pays_no_component(year):
    sim = Simulation(situation=_historical_family_situation(year, []))
    assert sim.calculate("CTC_family_element", year)[0] == 0
    sim = Simulation(
        situation=_historical_family_situation(year, [f"{year}-04-06"], eligible=False)
    )
    assert sim.calculate("CTC_family_element", year)[0] == 0


def test_2015_computed_family_rate_reaches_the_final_ctc_pipeline():
    # Declared continuing-claim/responsibility and non-family assessment
    # facts isolate plumbing within the existing 2015 parameter horizon.
    # The £1,000 non-family assessment is supplied, not a claimed historic
    # statutory child rate. No family/max/pre-minimum/paid CTC is supplied.
    # The entered elements keep the annual assessment. SI 2002/2008
    # reg 8 daily rate of £1.49 x 366 = £545.34, plus £1,000 supplied.
    facts = _historical_family_situation(2015, ["2015-10-06"])
    facts["benunits"]["family"].update(
        {
            "would_claim_CTC": {2015: True},
            "would_claim_WTC": {2015: False},
            "WTC_maximum_rate": {2015: 0},
            "CTC_child_element": {2015: 1000},
            "CTC_disabled_child_element": {2015: 0},
            "CTC_severely_disabled_child_element": {2015: 0},
            "tax_credits_applicable_income": {2015: 0},
        }
    )
    sim = Simulation(situation=facts)
    assert sim.calculate("CTC_family_element", 2015)[0] == pytest.approx(545.3400)
    assert sim.calculate("CTC_maximum_rate", 2015)[0] == pytest.approx(1545.3400)
    assert sim.calculate("tax_credits_reduction", 2015)[0] == 0
    for variable in [
        "child_tax_credit_pre_minimum",
        "tax_credits",
        "ctc_entitlement",
        "child_tax_credit",
    ]:
        assert sim.calculate(variable, 2015)[0] == pytest.approx(1545.3400)


def _historical_award_situation(year, births):
    # The income thresholds have no values before 2015, so the zero income
    # reduction is supplied with the other non-family assessment facts.
    facts = _historical_family_situation(year, births)
    facts["benunits"]["family"].update(
        {
            "would_claim_CTC": {year: True},
            "would_claim_WTC": {year: False},
            "WTC_maximum_rate": {year: 0},
            "CTC_child_element": {year: 1000},
            "CTC_disabled_child_element": {year: 0},
            "CTC_severely_disabled_child_element": {year: 0},
            "tax_credits_reduction": {year: 0},
        }
    )
    return facts


def test_2014_is_the_last_year_averaged_from_the_first_birth():
    # Fiscal year 2014 has 365 days; a first qualifying birth on 6 October
    # 2014 leaves 182 of them, so 545 * 182 / 365 = 271.7534. The baby rate
    # ended on 5 April 2011.
    sim = Simulation(situation=_historical_award_situation(2014, ["2014-10-06"]))
    assert sim.calculate("CTC_family_element", 2014)[0] == pytest.approx(
        271.7534, abs=0.001
    )
    assert sim.calculate("CTC_maximum_rate", 2014)[0] == pytest.approx(
        1271.7534, abs=0.001
    )
    # The award itself is in whole pence.
    for variable in [
        "child_tax_credit_pre_minimum",
        "tax_credits",
        "ctc_entitlement",
        "child_tax_credit",
    ]:
        assert sim.calculate(variable, 2014)[0] == pytest.approx(1271.75, abs=0.001)


def test_historical_snapshot_mask_excludes_unrelated_and_looked_after_children():
    facts = _historical_family_situation(2008, ["2000-01-01", "2008-10-06"])
    facts["people"]["child1"][
        "is_child_or_qualifying_young_person_for_child_tax_credit"
    ] = {2008: False}
    facts["people"]["child1"]["is_looked_after_by_local_authority"] = {2008: True}
    sim = Simulation(situation=facts)
    assert sim.calculate("CTC_family_element", 2008)[0] == 545


@pytest.mark.parametrize("reverse", [False, True])
def test_historical_union_and_dob_inputs_are_local_to_each_benefit_unit(reverse):
    people, units = {}, {}
    for name, births in [
        ("twins", ["2008-10-06", "2008-10-06"]),
        ("older", ["2000-01-01"]),
        ("future", ["2009-04-07"]),
    ]:
        facts = _historical_family_situation(2008, births)
        names = [name + "_" + x for x in facts["people"]]
        people.update(
            {new: value for new, value in zip(names, facts["people"].values())}
        )
        units[name] = {
            **facts["benunits"]["family"],
            "members": names[::-1] if reverse else names,
        }
    if reverse:
        people = dict(reversed(list(people.items())))
        units = dict(reversed(list(units.items())))
    sim = Simulation(
        situation={
            "people": people,
            "benunits": units,
            "households": {"shared": {"members": list(people)}},
        }
    )
    actual = dict(
        zip(sim.populations["benunit"].ids, sim.calculate("CTC_family_element", 2008))
    )
    assert actual == pytest.approx(
        {"twins": 1090 * 182 / 365, "older": 545, "future": 0}, abs=0.001
    )


def test_historical_interval_union_matches_an_independent_small_daily_oracle():
    import numpy as np
    from policyengine_uk.variables.gov.dwp.CTC_family_element import (
        _union_days_by_benunit,
    )

    rng = np.random.default_rng(2050)
    for _ in range(80):
        units = rng.integers(0, 7, 24)
        starts = rng.integers(0, 367, 24)
        ends = rng.integers(0, 367, 24)
        expected = [set() for _ in range(8)]
        for unit, start, end in zip(units, starts, ends):
            expected[int(unit)].update(range(int(start), int(end)))
        actual = _union_days_by_benunit(starts, ends, units, 8, 366)
        assert actual.tolist() == [len(days) for days in expected]
    assert _union_days_by_benunit(
        np.array([], dtype=int),
        np.array([], dtype=int),
        np.array([], dtype=int),
        3,
        365,
    ).tolist() == [0, 0, 0]


def test_historical_inputs_and_request_order_do_not_leak_between_years():
    import numpy as np

    facts = _historical_family_situation(2010, ["2010-10-06"])
    for member in facts["people"].values():
        for field, values in member.items():
            value = values[2010]
            values[2011] = value + 1 if field == "age" else value
    for values in facts["benunits"]["family"].values():
        if isinstance(values, dict):
            values[2011] = values[2010]
    sim = Simulation(situation=facts)
    assert sim.calculate("CTC_family_element", 2011)[0] == 545
    assert sim.calculate("CTC_family_element", 2010)[0] == pytest.approx(
        1090 * 182 / 365, abs=0.001
    )
    assert sim.calculate("CTC_family_element", 2011)[0] == 545
    sim.set_input("age", 2010, np.array([35, 1]))
    sim.set_input("date_of_birth", 2010, np.array([0, 20091006]))
    assert sim.calculate("CTC_family_element", 2010)[0] == pytest.approx(
        545 + 545 * 183 / 365, abs=0.001
    )
    sim.set_input("CTC_family_element", 2010, np.array([123.0]))
    assert sim.calculate("CTC_family_element", 2010)[0] == 123
    assert sim.calculate("CTC_family_element", 2011)[0] == 545


def test_2016_family_element_starts_on_the_day_of_birth():
    facts = _historical_family_situation(2016, ["2016-10-06"])
    # SI 2002/2008 reg 8: 182 days from 6 October at £1.50.
    assert Simulation(situation=facts).calculate("CTC_family_element", 2016)[0] == 273


def test_historical_fiscal_year_2003_reaches_the_commencement_rate():
    # FY2003 begins on the statutory 6 April 2003 commencement. Its 366 days
    # all have one responsible baby born that day: the nominal rate is 1090.
    sim = Simulation(situation=_historical_family_situation(2003, ["2003-04-06"]))
    assert sim.calculate("CTC_family_element", 2003)[0] == 1090


@pytest.mark.parametrize(
    "active,cutoff,expected_family",
    [
        (True, 20150101, 0),
        (True, 20151006, 0),
        # Entered elements keep 366 days at £1.49 (SI 2002/2008 reg 8).
        (False, 20150101, 545.3400),
        (True, 20151007, 545.3400),
    ],
    ids=["after-cutoff", "exact-cutoff", "condition-off", "before-cutoff"],
)
def test_historical_2015_family_condition_reform_reaches_final_credit(
    active, cutoff, expected_family
):
    # This supported dated reform is hypothetical, not the actual 2015 law.
    # Only non-family assessment facts are supplied; all six target outputs
    # are computed. The original condition is a whole-family qualification.
    facts = _historical_family_situation(2015, ["2015-10-06"])
    facts["benunits"]["family"].update(
        {
            "would_claim_CTC": {2015: True},
            "would_claim_WTC": {2015: False},
            "WTC_maximum_rate": {2015: 0},
            "CTC_child_element": {2015: 1000},
            "CTC_disabled_child_element": {2015: 0},
            "CTC_severely_disabled_child_element": {2015: 0},
            "tax_credits_applicable_income": {2015: 0},
        }
    )
    reform = {
        PREFIX + "family_element_birth_date_condition_applies": {"2015": active},
        PREFIX + "family_element_born_before": {"2015": cutoff},
    }
    sim = Simulation(situation=facts, reform=reform)
    eligibility = sim.tax_benefit_system.parameters(
        "2015-04-06"
    ).gov.dwp.tax_credits.child_tax_credit.eligibility
    assert eligibility.family_element_birth_date_condition_applies is active
    assert eligibility.family_element_born_before == cutoff
    assert sim.calculate("CTC_family_element", 2015)[0] == pytest.approx(
        expected_family
    )
    for variable in [
        "CTC_maximum_rate",
        "child_tax_credit_pre_minimum",
        "tax_credits",
        "ctc_entitlement",
        "child_tax_credit",
    ]:
        assert sim.calculate(variable, 2015)[0] == pytest.approx(1000 + expected_family)


@pytest.mark.parametrize(
    "active,cutoff,expected_family",
    [
        (True, 20100101, 0),
        (True, 20101006, 0),
        (False, 20100101, 543.5068),
        (True, 20101007, 543.5068),
    ],
    ids=["after-cutoff", "exact-cutoff", "condition-off", "before-cutoff"],
)
def test_historical_family_condition_reform_gates_the_averaged_rate(
    active, cutoff, expected_family
):
    # A hypothetical reform, not the law in 2010. The baby born on 6 October
    # 2010 is under one for the remaining 182 of the year's 365 days, so an
    # ungated family element is (545 + 545) * 182 / 365 = 543.5068.
    sim = Simulation(
        situation=_historical_award_situation(2010, ["2010-10-06"]),
        reform={
            PREFIX + "family_element_birth_date_condition_applies": {"2010": active},
            PREFIX + "family_element_born_before": {"2010": cutoff},
        },
    )
    assert sim.calculate("CTC_family_element", 2010)[0] == pytest.approx(
        expected_family, abs=0.001
    )
    # The award itself is in whole pence: 1,543.51.
    assert sim.calculate("child_tax_credit", 2010)[0] == pytest.approx(
        round(1000 + expected_family, 2), abs=0.001
    )


@pytest.mark.parametrize("baby_rate", [545, 1090])
def test_historical_older_qualifier_keeps_the_new_babys_reformed_uplift(baby_rate):
    # The pre-cutoff child qualifies the family. A later responsible baby's
    # exposure still counts; the cutoff must not filter individual babies.
    sim = Simulation(
        situation=_historical_family_situation(2010, ["2009-01-01", "2010-10-06"]),
        reform={
            PREFIX + "family_element_birth_date_condition_applies": {"2010": True},
            PREFIX + "family_element_born_before": {"2010": 20100101},
            "gov.dwp.tax_credits.child_tax_credit.elements.baby_addition": {
                "2010": baby_rate
            },
        },
    )
    assert sim.calculate("CTC_family_element", 2010)[0] == pytest.approx(
        545 + baby_rate * 182 / 365, abs=0.001
    )
