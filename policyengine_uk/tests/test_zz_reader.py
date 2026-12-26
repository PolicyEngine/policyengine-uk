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

# Throwaway check, not for merging.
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


def fam(savings, old_entry, son_entry, son=None, year=2026, pension=9500, country="ENGLAND", child=None, **home):
    P = {n: {"age": a, "private_pension_income": pension} for n, a in (("m", 80), ("f", 71))}
    P["s"] = {"age": 40, "employment_income": 30000, **(son or {})}
    old = ["m", "f"]
    if child is not None:
        P["c"] = {"age": 10, **child}; old.append("c")
    B = {"p": {"members": old}, "s": {"members": ["s"]}}
    if old_entry is not None: B["p"]["benunit_reported_capital"] = old_entry
    if son_entry is not None: B["s"]["benunit_reported_capital"] = son_entry
    H = {"h": {"members": list(P), "country": country, "tenure_type": "RENT_FROM_COUNCIL", "rent": 7200, "savings": savings, **home}}
    return wrap(P, B, H, year)


def show(label, s, year=2026):
    a, b = sims(s)
    f = lambda x, v: [round(float(z), 2) for z in x.calculate(v, year)]
    print(f"{label} | cap {f(a, HB)} -> {f(b, HB)} | HB {f(a, 'housing_benefit')[0]} -> {f(b, 'housing_benefit')[0]} | aa {f(b, 'housing_benefit_applicable_amount')[0]} inc {f(a, 'housing_benefit_applicable_income')[0]} GC {b.calculate('in_receipt_of_guarantee_credit', year)[0]}")


def test_child():
    def home(savings, own, lodger, **kid):
        return wrap(
            {"t": {"age": 40, "housing_benefit_reported": 1, "employment_income": 9000}, "k": {"age": 10, **kid}, "l": {"age": 30, "employment_income": 15000}},
            {"x": {"members": ["t", "k"], "would_claim_uc": False, **({} if own is None else {"benunit_reported_capital": own})}, "y": {"members": ["l"], "would_claim_uc": False, "benunit_reported_capital": lodger}},
            {"h": {"members": ["t", "k", "l"], "tenure_type": "RENT_FROM_COUNCIL", "rent": 7200, "savings": savings}}, 2026)
    show("K child's 2000 in home's savings, tenant 14500 no entry, lodger 0 (law 14500)", home(16500, None, 0))
    show("K same, tenant's entry 14500", home(16500, 14500, 0))
    show("K child's 2000 left out of home's savings", home(14500, None, 0))
    show("K child's 2000 a cash ISA", home(14500, None, 0, cash_isa_balance=2000))
    show("L son's land 1000, parents 15500", fam(15500, None, 0, owned_land=1000))
    show("L son's land 10000, parents 10000", fam(10000, None, 0, owned_land=10000))
    assert False, "printed"
