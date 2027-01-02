"""Annual UC evidence and tax-credit awards, SI 2014/1230 reg 8."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

DIRECT = "claims_universal_credit"
CLOSURE = "claims_uc_at_legacy_closure"
PAYMENT = "universal_credit"
REGIONS = ("NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND")


def family(year, child=False, region=REGIONS[0], capital=18_000, partner=None):
    worker = {
        "age": {year: 34},
        "weekly_hours": {year: 36},
        "self_employment_income": {year: 6_000},
        "working_tax_credit_reported": {2021: 1_800},
    }
    people = {"worker": worker}
    if child:
        worker["child_tax_credit_reported"] = {2021: 3_000}
        people["child"] = {"age": {year: 10}}
    if partner:
        people["partner"] = {"age": {year: partner}}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "b": {"members": list(people), "uc_reported_capital": {year: capital}}
            },
            "households": {
                "h": {
                    "members": list(people),
                    "region": {year: region},
                    "tenure_type": {year: "OWNED_OUTRIGHT"},
                    "council_tax": {year: 0 if region == REGIONS[3] else 1_200},
                }
            },
        }
    )


@pytest.mark.parametrize("year", [2023, 2024])
@pytest.mark.parametrize(
    "claim,child", [(CLOSURE, False), (CLOSURE, True), (DIRECT, True), (PAYMENT, True)]
)
def test_ended_awards(year, claim, child):
    sim = family(year, child)
    sim.set_input(claim, 2022, [100 if claim == PAYMENT else True])
    assert sim.calculate("working_tax_credit", year)[0] == 0
    assert sim.calculate("child_tax_credit", year)[0] == 0
    assert sim.calculate(PAYMENT, year)[0] == 0


@pytest.mark.parametrize("year", [2023, 2024])
@pytest.mark.parametrize("region", REGIONS)
def test_earlier_claim(year, region):
    sim = family(year, region=region)
    sim.set_input(DIRECT, 2021, [True])
    assert sim.calculate("working_tax_credit", year)[0] == 0


@pytest.mark.parametrize("capital", [15_999.99, 16_000, 16_000.01])
def test_earlier_financial_condition(capital):
    sim = family(2024, True)
    sim.set_input("would_claim_uc", 2021, [True])
    sim.set_input("uc_reported_capital", 2021, [capital])
    # SI 2014/1230 reg 8(2)(b) ends both awards even if UC pays nothing.
    assert not sim.calculate("is_WTC_eligible", 2024)[0]
    assert not sim.calculate("is_CTC_eligible", 2024)[0]


@pytest.mark.parametrize("year,amount", [(2023, 1124.8800), (2024, 1421.4000)])
@pytest.mark.parametrize("kind", ["trader", "employee", DIRECT, PAYMENT, CLOSURE])
def test_current_payment(year, amount, kind):
    # SI 2013/376 regs 22, 36, 54, 62-63. 12 * (368.74 or 393.45 - 500 * 55%).
    sim = family(year, capital=0)
    sim.set_input("uc_is_in_startup_period", year, [True])
    if kind != "trader":
        sim.set_input("weekly_hours", year, [10])
        sim.set_input("self_employment_income", year, [0])
        sim.set_input("employment_income", year, [6_000])
    if kind in (DIRECT, PAYMENT, CLOSURE):
        sim.set_input(kind, 2022, [100 if kind == PAYMENT else True])
    sim.set_input("universal_credit_reported", year, [amount])
    assert sim.calculate(PAYMENT, year)[0] == pytest.approx(amount, abs=0.001)
    assert sim.calculate("tax_credits", year)[0] == 0


@pytest.mark.parametrize("year,amount", [(2023, 5574.1800), (2024, 5956.8000)])
@pytest.mark.parametrize("explicit", [False, True])
def test_younger_worker(year, amount, explicit):
    # SI 2002/2005 Sch 2. Basic + 30 hours + couple, rounded up daily.
    sim = family(year, region=REGIONS[3], capital=0, partner=55)
    sim.set_input("self_employment_income", year, [4_244, 0])
    sim.set_input("working_tax_credit_reported", year, [amount, 0])
    if explicit:
        sim.set_input("is_couple", year, [True])
    assert sim.calculate("working_tax_credit", year)[0] == pytest.approx(
        amount if explicit else 0, abs=0.001
    )
    # Without a relationship the older adult counts alone and works no hours,
    # so Universal Credit's default stays: 12 x 368.74 and 12 x 393.45.
    alone = {2023: 4_424.8800, 2024: 4_721.4000}[year]
    assert sim.calculate(PAYMENT, year)[0] == pytest.approx(
        0 if explicit else alone, abs=0.001
    )


@pytest.mark.parametrize("year", [2023, 2024])
@pytest.mark.parametrize("child", [False, True])
def test_affirmative_entry_represents_a_filing(year, child):
    sim = family(year, child)
    sim.set_input("would_claim_uc", year, [True])
    assert sim.calculate("tax_credits", year)[0] == 0
    assert sim.calculate(PAYMENT, year)[0] == 0


@pytest.mark.parametrize("year,basic", [(2023, 2280.1800), (2024, 2438.2000)])
def test_no_current_claim_evidence(year, basic):
    # SI 2002/2008 reg 7. 6.23 * 366 or 6.68 * 365 for a 16-hour older worker.
    sim = family(year, capital=0)
    sim.set_input("age", year, [61])
    sim.set_input("weekly_hours", year, [16])
    sim.set_input("self_employment_income", year, [4_800])
    sim.set_input("uc_is_in_startup_period", year, [True])
    assert sim.calculate("working_tax_credit", year)[0] == pytest.approx(
        basic, abs=0.001
    )
    assert sim.calculate(PAYMENT, year)[0] == 0


@pytest.mark.parametrize("year, award", [(2023, 1_124.8800), (2024, 1_421.4000)])
@pytest.mark.parametrize("hours", [10, 16])
def test_past_payment_does_not_establish_current_receipt(year, award, hours):
    sim = family(year, capital=0)
    sim.set_input("weekly_hours", year, [hours])
    sim.set_input("self_employment_income", year, [0])
    sim.set_input("employment_income", year, [6_000])
    sim.set_input(PAYMENT, 2022, [100])
    assert sim.calculate("tax_credits", year)[0] == 0
    # The claim of 2022 left no award to keep, so the default claim stays:
    # 12 x (368.74 and 393.45 - 55% x £500).
    assert sim.calculate(PAYMENT, year)[0] == pytest.approx(award, abs=0.001)


@pytest.mark.parametrize("recipient", ["partner", "child", "other", "zero", "data"])
def test_payment_recipient(recipient):
    sim = family(2024, True, partner=35)
    sim.set_input("is_claimant_or_partner", 2024, [True, False, recipient != "other"])
    if recipient == "data":
        sim.built_from_dataset = True
    sim.set_input(
        "universal_credit_reported",
        2024,
        [0, int(recipient == "child"), int(recipient not in ("child", "zero"))],
    )
    assert sim.calculate(DIRECT, 2024)[0] == (recipient == "partner")


@pytest.mark.parametrize("fresh", ["working_tax_credit", "child_tax_credit", None])
def test_earlier_person_payment_and_fresh_award(fresh):
    sim = family(2024, True)
    sim.set_input("age", 2021, [31, 7])
    sim.set_input("universal_credit_reported", 2021, [100, 0])
    sim.set_input("uc_reported_capital", 2021, [18_000])
    if fresh:
        sim.set_input(f"{fresh}_reported", 2023, [1_000, 0])
    # Without a fresh report the payment ended both awards, so an omitted
    # answer keeps its ordinary default.
    assert sim.calculate(DIRECT, 2024)[0] == (fresh is None)
    assert sim.calculate("is_WTC_eligible", 2024)[0] == (fresh == "working_tax_credit")
    assert sim.calculate("is_CTC_eligible", 2024)[0] == (fresh == "child_tax_credit")


@pytest.mark.parametrize("payment", [-0.01, 0, 0.01])
def test_only_positive_receipt_overrides_negative_choice(payment):
    sim = family(2024)
    sim.set_input("would_claim_uc", 2024, [False])
    sim.set_input("universal_credit_reported", 2024, [payment])
    assert sim.calculate(DIRECT, 2024)[0] == (payment > 0)
    assert sim.calculate("is_WTC_eligible", 2024)[0] == (payment <= 0)


@pytest.mark.parametrize("year", [2015, 2018, 2021, 2022, 2023])
def test_claim_after_old_reports(year):
    sim = family(2024, True)
    sim.set_input("working_tax_credit_reported", 2015, [1_800, 0])
    sim.set_input("child_tax_credit_reported", 2015, [3_000, 0])
    sim.set_input("age", year, [34, 10])
    sim.set_input(DIRECT, year, [True])
    # The 2021 reports in family() supersede a claim in 2015 or 2018.
    assert sim.calculate("is_WTC_eligible", 2024)[0] == (year < 2021)
    assert sim.calculate("is_CTC_eligible", 2024)[0] == (year < 2021)


@pytest.mark.parametrize(
    "capital,ended",
    [
        # SI 2014/1230 reg 8(2)(b) applies whichever capital entry is given.
        ({"benunit_reported_capital": 18_000}, True),
        ({"benunit_reported_capital": 18_000, "uc_reported_capital": 0}, True),
        ({"uc_assessable_capital": 18_000, "uc_reported_capital": 0}, True),
    ],
)
def test_earlier_entered_capital_precedence(capital, ended):
    sim = family(2024, True)
    for name, value in capital.items():
        sim.set_input(name, 2021, [value])
    sim.set_input(DIRECT, 2021, [True])
    assert sim.calculate("wtc_report_closed", 2024)[0] == ended
    assert sim.calculate("is_CTC_eligible", 2024)[0] != ended


@pytest.mark.parametrize("claim_year", range(2018, 2023))
def test_claim_ends_both_credits_regardless_of_capital(claim_year):
    people, units, homes = {}, {}, {}
    for region, other in zip(REGIONS, [None, 34, 10, 10]):
        for capital in (None, 0, 15_999.99, 16_000, 16_000.01, 18_000):
            key = str(len(units))
            members = [key]
            people[key] = {
                "age": {claim_year: 32, 2023: 34, 2024: 35},
                "weekly_hours": {2023: 36, 2024: 36},
                "employment_income": {2023: 6_000, 2024: 6_000},
                "working_tax_credit_reported": {claim_year: 1_800},
            }
            if other:
                members.append(key + "b")
                people[members[1]] = {
                    "age": {claim_year: other - 3, 2023: other, 2024: other}
                }
            if other == 10:
                people[key]["child_tax_credit_reported"] = {claim_year: 3_000}
            units[key] = {"members": members, DIRECT: {claim_year: True}}
            if capital is not None:
                units[key]["uc_reported_capital"] = {claim_year: capital}
            homes[key] = {"members": members, "region": {claim_year: region}}

    sim = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    # SI 2014/1230 reg 8 and SR 2016/226 reg 6. A failed financial condition
    # leaves no continuing award of either credit, even before July 2022.
    for year in (2023, 2024):
        for credit in ("working_tax_credit", "child_tax_credit"):
            assert (sim.calculate(credit, year) == 0.0000).all()
