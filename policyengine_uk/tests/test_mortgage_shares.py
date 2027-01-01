import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
LOAN = "support_for_mortgage_interest_loan"
ADDITION = "housing_costs_minimum_guarantee_addition"


def homes(year, debt, costs, pay, relative=None, reverse=False, sick_pay=0):
    people, families, households = {}, {}, {}
    for i in range(2):
        members = ["owner"]
        if relative:
            members.append(relative)
        if relative != "son":
            members.append("worker")
        if reverse:
            members[:2] = reversed(members[:2])
        names = []
        for role in members:
            name = f"{role}{i}"
            names.append(name)
            retired = role in ("owner", "sister")
            if retired:
                facts = dict(age=70, state_pension=10400 if relative else 5720)
                if role == "sister":
                    facts["pension_credit_non_dependant_exception"] = "CO_OWNER"
            else:
                facts = dict(
                    age=45 if role == "son" else 30 if relative else 25,
                    employment_income=pay,
                    weekly_hours=37.5 if role == "son" else 20,
                    current_education="NOT_IN_EDUCATION",
                    is_in_full_time_education=False,
                    statutory_sick_pay=sick_pay,
                )
            people[name] = {key: {year: value} for key, value in facts.items()}
            families[name] = {
                "members": [name],
                "claims_all_entitled_benefits": {year: retired},
                LOAN + "_capital": {year: debt if role != "worker" else 0},
                "pension_credit_eligible_housing_costs": {
                    year: costs if role == "owner" and not i else 0
                },
            }
        households[str(i)] = {
            "members": names,
            "region": {year: "LONDON"},
            "tenure_type": {year: "OWNED_WITH_MORTGAGE"},
        }
    return Simulation(
        situation={"people": people, "benunits": families, "households": households}
    )


@pytest.mark.parametrize(
    "year, debt, costs, pay, loan, addition",
    [
        # Even at 3.16%, interest plus costs is below £116.75 or £57.10.
        (2023, 96000, 3016, 28600, 0.0000, 0.0000),
        (2023, 77500, 520, 15600, 0.0000, 0.0000),
        # Reg 14 gives £40.37 of £50.30 to the loan for six days.
        # (£2114.10 - £40.37 × 52) and £0.07 × 52, each times 6/365.
        (2021, 81000, 520, 12480, 0.2400, 0.0598),
    ],
)
def test_rate_periods(year, debt, costs, pay, loan, addition):
    sim = homes(year, debt, costs, pay)
    assert sim.calculate(LOAN, year)[0] == pytest.approx(loan, abs=0.001)
    assert sim.calculate(ADDITION, year)[0] == pytest.approx(addition, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_sisters(reverse):
    sim = homes(2026, 100000, 520, 15600, "sister", reverse)
    owner = int(reverse)
    # Para 14(5) gives £64.35 × 4180/7840 = £34.31 for the first owner.
    # Reg 14 gives £30.04 of that to the loan. The other owner owes £30.04.
    total = sim.calculate("pension_credit_housing_costs_deduction", 2026)
    assert total[owner] == pytest.approx(1784.1200, abs=0.001)
    loans = sim.calculate(LOAN, 2026)
    assert loans[:2] == pytest.approx([2097.9200, 2097.9200], abs=0.001)
    # The other home has equal debts alone, so each bears £32.18.
    assert loans[3:5] == pytest.approx([1986.6400, 1986.6400], abs=0.001)
    pc = sim.calculate("pension_credit", 2026)
    assert sum(pc[:2] + loans[:2]) == pytest.approx(8445.8000, abs=0.001)


@pytest.mark.parametrize("sick_pay", [0, 120])
@pytest.mark.parametrize("reverse", [False, True])
def test_debt_identifies_son(reverse, sick_pay):
    # A co-owner's own week off sick changes nothing: he brings no deduction.
    sim = homes(2026, 100000, 520, 36400, "son", reverse, sick_pay)
    # Sch II para 1(7) excludes the son. (£238 - £200 + £10) × 52.
    owner = int(reverse)
    assert sim.calculate("pension_credit", 2026)[owner] == pytest.approx(
        2496.0000, abs=0.001
    )
    assert sim.calculate(LOAN, 2026)[owner] == pytest.approx(3660.0000, abs=0.001)
