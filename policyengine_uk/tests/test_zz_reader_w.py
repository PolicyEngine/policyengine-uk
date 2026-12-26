"""Throwaway table for a review: not for merging."""
import numpy as np
import pytest

from policyengine_uk.tests.test_zz_reader_v import ON, VARIABLES, build

PAY = "domestic_rates_payable" if "domestic_rates_payable" in VARIABLES else "domestic_rates"


def bills(year, homes, v=PAY, reform=None):
    return [round(float(x), 2) for x in build(year, homes, reform).calculate(v, year)]


def uc(ages=(35,), pay=0.0, bill=1200, claim=True, ben=None, hh=None, person=None, **k):
    fam = [dict(age=a) for a in ages]
    fam[0]["employment_income"] = float(pay)
    for i, more in (person or {}).items():
        fam[i].update(more)
    return dict(bill=bill, families=[fam], ben={0: {"would_claim_uc": claim, **(ben or {})}}, hh=hh or {}, **k)


def test_history():
    from policyengine_uk.variables.contrib.policyengine.pre_budget_change_household_tax import PRE_BUDGET_CHANGE_HOUSEHOLD_TAX_VARIABLES as P
    from policyengine_uk.variables.gov.gov_tax import GOV_TAX_VARIABLES as G
    from policyengine_uk.variables.household.income.hbai_household_net_income import HBAI_HOUSEHOLD_NET_INCOME_ADDS as HA, HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS as HS

    homes = [uc((75,), claim=False), uc((35,)), uc((35, 10), person={0: {"council_tax_benefit_reported": 300.0}}), uc((40, 38), bill=-80),
             uc((45,), hh={"qualifies_for_domestic_rates_disabled_persons_allowance": True}), uc((35,), region="WALES")]
    lines = []
    for reform in (None, ON):
        for total, parts in (("gov_tax", G), ("pre_budget_change_household_tax", P), ("hbai_household_net_income", list(HA) + list(HS)),
                             ("hbai_household_net_income_before_reset_to_zero", list(HA) + list(HS)), ("household_tax", None)):
            row = []
            for year in list(range(1999, 2018)):
                try:
                    sim = build(year, homes, reform)
                    for v in parts if parts else sim.tax_benefit_system.variables["household_tax"].adds or []:
                        if v not in (PAY, "domestic_rates"):
                            n = len(sim.populations[sim.tax_benefit_system.variables[v].entity.key].ids)
                            sim.set_input(v, year, np.zeros(n))
                    row.append("/".join(f"{x:.0f}" for x in sim.calculate(total, year)))
                except Exception as e:
                    row.append(type(e).__name__[:9])
            packed, last = [], None
            for y, r in zip(range(1999, 2018), row):
                if r != last:
                    packed.append(f"{y}:{r}")
                last = r
            lines.append(f"H {'ON' if reform else 'off'} {total[:28]} " + " ".join(packed))
    pytest.fail("\n".join(x[:395] for x in lines), pytrace=False)


def test_named():
    L = []
    net = "uc_earned_income_before_work_allowance"
    L.append(f"three: {bills(2025, [uc((75,), claim=False), uc((35, 10)), uc((35, 10), ben={net: 14000.0})])}")
    L.append(f"979.53/840: {bills(2025, [uc((35, 10), 14000), uc((35, 10), 14000, person={0: dict(housing_benefit_reported=360.0, housing_benefit_report_is_rate_rebate_only=True)})])}")
    rich = [uc((75,), 30000, claim=False), uc((75,), 30000, claim=False, person={0: dict(housing_benefit_reported=360.0, housing_benefit_report_is_rate_rebate_only=True)})]
    for r in (None, ON):
        L.append(f"75 on 30k {'ON' if r else 'off'}: tax {bills(2025, rich, 'household_tax', r)} net {bills(2025, rich, 'household_net_income', r)} IT {bills(2025, rich, 'income_tax', r)} bill {bills(2025, rich, PAY, r)}")
    # roles
    both = {0: {"is_claimant_or_partner": True}, 1: {"is_claimant_or_partner": True}}
    adapted = {"qualifies_for_domestic_rates_disabled_persons_allowance": True}
    for name, person in (("omitted", {}), ("both", both)):
        L.append(f"35/55 {name}: {bills(2025, [uc((35, 55), 47410, 2400, person=person), uc((35, 55), 52081, 2112, person=person, hh=adapted), uc((35, 55), 0, 2400, person=person), uc((55, 35), 47410, 2400, person=person), uc((19, 36), 47410, 2400, person=person), uc((35, 55, 10), 47410, 2400, person=person)])}")
    one = {0: {"is_parent": False}, 1: {"is_parent": True}}
    two = {0: {"is_parent": True}, 1: {"is_parent": True}}
    L.append(f"35/55/10 parent flags older only | both: {bills(2025, [uc((35, 55, 10), 47410, 2400, person=one)])} {bills(2025, [uc((35, 55, 10), 47410, 2400, person=two)])} roles both {bills(2025, [uc((35, 55, 10), 47410, 2400, person={**both, 2: dict(is_claimant_or_partner=False)})])}")
    L.append(f"35/55 beside home with roles: {bills(2025, [uc((35, 55), 47410, 2400), uc((35, 33), 0, 2400, person=both), uc((35,), 0, 2400)])}")
    # a lone 35 with an adult child-gap older parent wrongly in one family
    # shares
    def shared(ben0=None, ben1=None, tenure="OWNED_OUTRIGHT", second=45, claims=False):
        h = uc((35,), 0, 2400, ben=ben0, tenure=tenure)
        h["families"].append([dict(age=second, employment_income=20000.0)])
        h["ben"][1] = {"would_claim_uc": claims, **(ben1 or {})}
        return h
    s = "share_of_domestic_rates"
    L.append(f"shared omitted|0|.25|1|only first given|renting omitted: {[bills(2025, [x])[0] for x in (shared(), shared({s: 0.0}, {s: 1.0}), shared({s: .25}, {s: .75}), shared({s: 1.0}, {s: 0.0}), shared({s: .25}), shared(tenure='RENT_PRIVATELY'), shared(dict(share_of_household_rent=.5), dict(share_of_household_rent=.5), 'RENT_PRIVATELY'))]}")
    L.append(f"share entered in another home: {bills(2025, [uc(), shared({s: .25}, {s: .75}), shared()])}")
    # claims
    L.append(f"claims: {bills(2025, [uc(bill=3650, ben=dict(would_claim_universal_credit_rate_relief=False)), uc(bill=3650), uc((75,), bill=3650, claim=False, hh=dict(would_claim_lone_pensioner_allowance=False)), uc((75,), bill=3650, claim=False)])}")
    # pay that changes in the year: monthly excess at the claim against the average
    a = "rate_relief_assessed_excess"
    L.append(f"pay 700x2: {bills(2025, [uc(pay=2400, bill=600), uc(pay=2400, bill=600, ben={a: 315.0}), uc(bill=600, ben={a: 0.0}), uc(pay=2400, bill=3650), uc(pay=2400, bill=3650, ben={a: 315.0})])}")
    fam = lambda pay, bill=3650, **ben: uc((35, 10, 11, 12), pay, bill, ben={"housing_costs": 0, **ben}, tenure="RENT_PRIVATELY")
    big = [fam(p) for p in (0, 3000, 6000, 8000, 12000, 36000, 48000)] + [fam(6000, **{a: 1900.0})]
    L.append(f"three children by yearly pay 0,3k,6k,8k,12k,36k,48k | 6k assessed 1900: {bills(2025, big)}")
    for v in ("uc_maximum_amount", "uc_work_allowance", net, "universal_credit"):
        L.append(f"   {v}: {bills(2025, big, v)}")
    # birthdays
    dob = lambda d, age, year=2025, bill=3650: uc((age,), 0, bill, claim=False, person={0: dict(date_of_birth=d)})
    L.append(f"dob 2025: {bills(2025, [dob(d, g) for d, g in ((19550401, 70), (19550402, 70), (19551006, 70), (19551007, 69), (19560331, 69), (19560401, 69), (19560229, 69))])}")
    L.append(f"dob 2027 (366 days): {bills(2027, [dob(d, g, 2027, 3660) for d, g in ((19570401, 70), (19571006, 70), (19580229 - 1, 69), (19580331, 69))])}")
    L.append(f"age only 69,70,71: {bills(2025, [uc((g,), 0, 3650, claim=False) for g in (69, 70, 71)])} beside a dob home: {bills(2025, [uc((70,), 0, 3650, claim=False), dob(19551006, 70), uc((69,), 0, 3650, claim=False)])}")
    for y in (2008, 2010, 2014):
        L.append(f"LPA {y}: {bills(y, [uc((75,), 0, 1200, claim=False)]) if PAY != 'domestic_rates' else ''}")
    L.append(f"GB: {bills(2025, [uc((75,), region=r, bill=b, claim=False) for r in ('LONDON', 'WALES', 'SCOTLAND') for b in (-80, 1200)])} ON {bills(2025, [uc((75,), region=r, bill=b, claim=False) for r in ('LONDON', 'WALES', 'SCOTLAND') for b in (-80, 1200)], PAY, ON)}")
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)
