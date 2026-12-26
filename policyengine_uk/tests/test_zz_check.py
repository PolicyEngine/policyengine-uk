from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    round_to_penny,
    valued_capital,
    valued_person_capital,
)


class housing_benefit_assessable_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit assessable capital"
    documentation = (
        "Housing Benefit capital counted from the configured capital sources. "
        "The formula values each household source, less the ISA balances it "
        "counts in their holders' own benunits, at market value less 10% where a sale would incur "
        "expenses and less any debt secured on it (reg. 47 of SI 2006/213, "
        "reg. 45 of SI 2006/214), and values each "
        "such ISA balance as it values that household source. "
        "The "
        "formula counts person-level sources, such as a Lifetime ISA and the cash and "
        "stocks and shares ISAs, only in the holder's own benunit and only for its "
        "claimant or partner (is_claimant_or_partner), and excludes dependants' "
        "capital. It subtracts the ISA balances from the household capital before "
        "allocating the remainder. The formula allocates the unidentified household "
        "remainder by claimant and partner counts; children and young persons add no "
        "weight. For savings credit alone, it uses the Pension Credit capital "
        "assessment. For a family on Universal Credit, Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support Allowance "
        "(housing_benefit_on_passporting_benefit), and for a pension-age family "
        "receiving a guarantee credit (the guarantee credit passport), it returns "
        "zero."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/25",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/7/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/26",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/27",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/24",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/25",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        pension_age_regulations = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
        p = parameters(period).gov.dwp.housing_benefit.means_test.capital
        household_capital = valued_capital(benunit, period, parameters, p)
        claimant_or_partner = person("is_claimant_or_partner", period)
        person_capital = valued_person_capital(
            benunit, period, parameters, p, claimant_or_partner
        )
        benunit_claimants_and_partners = add(
            benunit, period, ["is_claimant_or_partner"]
        )
        household_claimants_and_partners = benunit.max(
            person.household.sum(person("is_claimant_or_partner", period))
        )
        claimant_partner_divisor = max_(1, household_claimants_and_partners)
        household_capital_proxy = where(
            household_claimants_and_partners > 0,
            household_capital
            * benunit_claimants_and_partners
            / claimant_partner_divisor,
            0,
        )
        # SI 2006/214 reg 27(6) (NI: SR 2006/406 reg 25(6)): where the award of
        # Pension Credit is savings credit only, the Secretary of State's
        # calculation of capital is used, and the £16,000 limit applies to it.
        # The recalculation when capital rises above £16,000 during an
        # assessed income period (reg 27(7) and (8)) is not modelled. That
        # regulation is in the pension-age regulations, so it applies only
        # where they do.
        savings_credit_only = pension_age_regulations & benunit(
            "in_receipt_of_savings_credit_only", period
        )
        capital = where(
            savings_credit_only,
            exact_amount(benunit("pension_credit_assessable_capital", period)),
            household_capital_proxy + person_capital,
        )
        # Guarantee Credit passport: SI 2006/214 reg 26 (NI: SR 2006/406
        # reg 24) disregards the whole of the capital and income of a
        # claimant in receipt, or whose partner is in receipt, of a
        # guarantee credit. By reg 2(5), receipt includes awards withheld
        # solely under SPC Regs 2002 reg 13 (small amounts), which the
        # model does not withhold. Entitlement without a claim is not receipt.
        passported = pension_age_regulations & benunit(
            "in_receipt_of_guarantee_credit", period
        )
        # SI 2006/213 Sch 6 para 5 (NI: SR 2006/405 Sch 7 para 5) disregards
        # "the whole of his capital" where a claimant is on universal credit,
        # income support, an income-based jobseeker's allowance or an
        # income-related employment and support allowance (para 6: a
        # joint-claim partner on income-based JSA). With no capital the tariff
        # income is nil and the capital limit is met. See
        # housing_benefit_applicable_income for the age and benefit cap points.
        on_passporting_benefit = benunit(
            "housing_benefit_on_passporting_benefit", period
        )
        # The model rounds its own assessment to the nearest penny where HB permits it.
        # See reg. 80 and pension-age reg. 61(7) as made, renumbered to reg. 61(6)
        # when the substitution in SI 2007/2869 applies.
        return round_to_penny(
            where(passported | on_passporting_benefit, 0, max_(0, capital)),
            p.round_down,
        )

"""Throwaway check: main's formula, the repaired one and hidden true ownership."""
import collections
import numpy as np
from policyengine_uk import Simulation

HB = "housing_benefit_assessable_capital"
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def sims(situation):
    a, b = Simulation(situation=situation), Simulation(situation=situation)
    a.tax_benefit_system.update_variable(housing_benefit_assessable_capital)
    return a, b


def wrap(P, B, H, year):
    w = lambda g: {k: {a: (v if a == "members" else {year: v}) for a, v in d.items()} for k, d in g.items()}
    return {"people": w(P), "benunits": w(B), "households": w(H)}


def two(old, savings, old_entry, son_entry, son=None, old_extra=None, year=2026, pension=9500, ages=(80, 71), home=None, country="ENGLAND"):
    P = {f"o{i}": {"age": a, "private_pension_income": pension} for i, a in enumerate(ages)}
    P["o0"].update(old_extra or {})
    P["s"] = {"age": 40, "employment_income": 30000, **(son or {})}
    B = {"p": {"members": [f"o{i}" for i in range(len(ages))]}, "s": {"members": ["s"]}}
    if old_entry is not None: B["p"]["benunit_reported_capital"] = old_entry
    if son_entry is not None: B["s"]["benunit_reported_capital"] = son_entry
    H = {"h": {"members": list(P), "country": country, "tenure_type": "RENT_FROM_COUNCIL", "rent": 7200, "savings": savings, **(home or {})}}
    return wrap(P, B, H, year)


def show(label, s, year=2026):
    a, b = sims(s)
    f = lambda x, v: [round(float(z), 2) for z in x.calculate(v, year)]
    print(f"{label} | cap {f(a, HB)} -> {f(b, HB)} | HB {f(a, 'housing_benefit')} -> {f(b, 'housing_benefit')} | UC cap {f(b, 'uc_assessable_capital')} PC cap {f(b, 'pension_credit_assessable_capital')}")


def test_households():
    show("issue", two(0, 20000, 20000, 0, pension=9000))
    show("16000", two(0, 16000, 16000, 0))
    show("16000.01", two(0, 16000.01, 16000.01, 0))
    show("6000/24000", two(0, 30000, 6000, 24000))
    lisa = {"lifetime_isa_balance": 26000}
    # law: parents hold all 26,000 of the savings; the son's Lifetime ISA pays out 19,500
    show("LISA son only entry, parents 26,000", two(0, 26000, None, 19500, son=lisa))
    show("LISA both entries, parents 26,000", two(0, 26000, 26000, 19500, son=lisa))
    show("LISA no entry, parents 26,000", two(0, 26000, None, None, son=lisa))
    show("LISA pensioner alone+son, 33,000", two(0, 33000, None, 19500, son=lisa, ages=(80,), pension=13000))
    show("small LISA 4000, parents 18,000", two(0, 18000, None, 3000, son={"lifetime_isa_balance": 4000}))
    show("small LISA 8000, parents 25,000", two(0, 25000, None, 9000, son={"lifetime_isa_balance": 12000}))
    show("shares son 30,000 full value, parents 17,000", two(0, 17000, None, 30000, home={"directly_held_shares": 30000}))
    show("shares son 30,000 less 10%, parents 17,000", two(0, 17000, None, 27000, home={"directly_held_shares": 30000}))
    for y in (2015, 2019, 2024, 2030):
        for c in NATIONS:
            show(f"{y} {c} 20,000 all parents", two(0, 20000, 20000, 0, year=y, country=c), y)
    assert False, "printed"


