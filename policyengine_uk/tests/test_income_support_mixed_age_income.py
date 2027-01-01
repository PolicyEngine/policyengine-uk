"""Income Support for a carer with a partner above qualifying age."""

import pytest

from policyengine_uk import Simulation


def couples(year, cases):
    people, families, homes = {}, {}, {}
    for country, claimant, partner in cases:
        younger = {
            "age": 60,
            "income_support_reported": 1,
            "is_carer_for_benefits": True,
            **claimant,
        }
        older = {"age": 70, **partner}
        for pair in [(younger, older), (older, younger)]:
            key = str(len(families))
            names = [key + "a", key + "b"]
            for name, facts in zip(names, pair):
                people[name] = {k: {year: v} for k, v in facts.items()}
            families[key] = {
                "members": names,
                "would_claim_pc": {year: False},
                "would_claim_uc": {year: False},
            }
            homes[key] = {"members": names, "country": {year: country}}
    return Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )


@pytest.mark.parametrize(
    "year, pay, report, pension, before_credit, after_credit",
    [
        # SI 2002/2008 regs 4 and 7 give a daily rate. SI 1987/1967 reg
        # 32(1)(b)(iii) counts seven days of it a week, 364 in 52 weeks.
        # £12,004.20 - £5,200 - 364 × (£5.36 + £5.50).
        (2015, 5720, 3970, 0, 6804.2000, 2851.1600),
        # £17,313.40 - £8,998.08 - pension - 364 × (£6.68 + £6.85).
        (2024, 9518.08, 4935, 3000, 5315.3200, 390.4000),
        (2024, 9518.08, 4935, 0, 8315.3200, 3390.4000),
    ],
)
def test_working_tax_credit(year, pay, report, pension, before_credit, after_credit):
    cases, expected = [], []
    for country in ("ENGLAND", "NORTHERN_IRELAND"):
        for hours in (15, 15.99, 16, 16.01):
            partner = {
                "employment_income": pay,
                "weekly_hours": hours,
                "state_pension": pension,
                "working_tax_credit_reported": report,
                "is_disabled_for_benefits": False,
            }
            cases.append((country, {"working_tax_credit_reported": 0}, partner))
            expected.extend([after_credit if hours >= 16 else before_credit] * 2)
    award = couples(year, cases).calculate("income_support", year)
    assert award.tolist() == pytest.approx(expected, abs=0.001)


def test_working_tax_credit_beside_armed_forces_payment():
    partner = {
        "employment_income": 5824,
        "weekly_hours": 16,
        "working_tax_credit_reported": 3970,
        "is_disabled_for_benefits": False,
        "afcs_reported": 2600,
    }
    sim = couples(2015, [("ENGLAND", {"working_tax_credit_reported": 0}, partner)])
    # £12,004.20 - (£5,824 - £520) - (£2,600 - £520) - 364 × £10.86.
    assert sim.calculate("income_support", 2015).tolist() == pytest.approx(
        [667.1600] * 2, abs=0.001
    )


def test_only_younger_adults_disability_raises_disregard():
    cases = []
    adp = {"has_transferred_to_adp": True, "adp_daily_living_category": "STANDARD"}
    for country, disability in [
        ("SCOTLAND", adp),
        ("ENGLAND", {"is_disabled_for_benefits": True}),
        ("SCOTLAND", {"child_disability_payment": 1}),
    ]:
        wages = {"employment_income": 1560, "weekly_hours": 2}
        payment = {"afcs_reported": 7815.60}
        cases.append((country, wages, {**payment, **disability}))
        cases.append((country, {**wages, **disability}, payment))
    # Sch 2 paras 11 and 12 and Sch 8 paras 4 and 6. £18,023.20 - £7,295.60
    # less £1,560 net of either £520 or £1,040. Child Disability Payment doesn't
    # bring the premium.
    sim = couples(2025, cases)
    assert sim.calculate("income_support", 2025).tolist() == pytest.approx(
        [9687.6000, 9687.6000, 10207.6000, 10207.6000] * 2 + [9687.6000] * 4,
        abs=0.001,
    )


def test_carer_stopped_by_a_hospital_stay():
    name = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
    cases = [
        (
            "ENGLAND",
            {"dla_sc_category": "MIDDLE"},
            {"aa_category": "LOWER", "income_support_reported": 0, name: stopped},
        )
        for stopped in (False, True)
    ]
    # Nobody cares for either: £346.60 + £165.80 a week. With the stopped carer
    # £82.90 a week is due (Sch 2 para 15(5)(b)(i)), which the model doesn't
    # work out yet (#4013). It keeps £144.65 + £61.65 + £165.80.
    award = couples(2025, cases).calculate("income_support", 2025)
    weekly = [amount / 52 for amount in award.tolist()]
    assert weekly == pytest.approx([512.4000] * 2 + [372.1000] * 2, abs=0.001)


def test_disregard_capped_at_earnings():
    cases, expected = [], []
    for younger, limit in [(False, 520.0000), (True, 1040.0000)]:
        for earnings in (limit - 0.01, limit, limit + 0.01):
            claimant = {
                "employment_income": earnings,
                "weekly_hours": 2,
                "is_disabled_for_benefits": younger,
            }
            partner = {"afcs_reported": 7815.60, "is_disabled_for_benefits": True}
            cases.append(("WALES", claimant, partner))
            expected.extend([round(min(limit, earnings), 4)] * 2)
    sim = couples(2025, cases)
    disregard = sim.calculate("income_support_earnings_disregard", 2025)
    assert disregard.tolist() == pytest.approx(expected, abs=0.001)
