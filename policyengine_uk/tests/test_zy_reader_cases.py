"""Named cases for a reader's comparison of two versions. Not for the pull request."""

import pytest


def test_reader_cases():
    from policyengine_core.reforms import Reform

    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    lines = []

    def run(label, people, outs, year=2026, region="LONDON", reform=None, unit=None):
        try:
            people = {n: {k: {year: v} for k, v in p.items() if k in system.variables} for n, p in people.items()}
            names = list(people)
            sim = Simulation(
                situation={
                    "people": people,
                    "benunits": {"b": {"members": names, **{k: {year: v} for k, v in (unit or {}).items()}}},
                    "households": {"h": {"members": names, "region": {year: region}}},
                },
                reform=reform,
            )
            lines.append(label + ": " + " ".join(f"{o}={float(sim.calculate(o, year).sum()):.2f}" for o in outs if o in system.variables))
        except Exception as e:
            lines.append(f"{label}: STOPS {type(e).__name__} {str(e)[:120]}")

    S = {"age": 60, "sda_reported": 1}
    # Years before, inside and long after the rates.
    for year in (1995, 2005, 2008, 2009, 2012, 2014, 2015, 2030, 2045, 2070):
        run(f"year {year}", {"p": {**S, "incapacity_benefit": 1000}}, ["sda", "household_net_income"], year)
        run(f"year {year} no sda", {"p": {"age": 30}}, ["sda", "household_net_income"], year)

    def neutral(*names):
        class r(Reform):
            def apply(self):
                for n in names:
                    if n in self.variables:
                        self.neutralize_variable(n)
        return r

    P = {"age": 75, "sda_reported": 1, "state_pension_reported": 9000}
    for names in (["state_pension"], ["overlapping_state_pension"], ["war_widows_pension"], ["sda_reported"], ["sda"], ["sda_pre_overlap"], ["sda_overlapping_benefit_weeks"], ["months_since_state_pension_age"], ["carers_allowance"]):
        run("neutral " + names[0], {"p": P}, ["sda", "pension_credit", "household_net_income"], reform=neutral(*names))
    for path, v in (("gov.dwp.sda.maximum", 0), ("gov.dwp.sda.maximum", 1e-30), ("gov.dwp.state_pension.basic_state_pension.amount", 1e-30), ("gov.contrib.policyengine.disable_simulated_benefits", True)):
        run(f"reform {path} {v}", {"p": P}, ["sda", "sda_pre_overlap", "household_net_income"], reform={path: {"2026": v}})
    W = lambda w, n, **k: {**S, "war_widows_pension": round(w * n, 2), **k}
    run("wwp 15 weeks entered", {"p": W(314.02, 15, war_widows_pension_weeks=15)}, ["sda"])
    run("wwp 15 no weeks", {"p": W(314.02, 15)}, ["sda"])
    run("wwp NI", {"p": W(314.02, 15, war_widows_pension_weeks=15)}, ["sda"], region="NORTHERN_IRELAND")
    run("wwp 80 all year", {"p": W(80, 52)}, ["sda"])
    for label, x in {
        "sp 241.30x20": {"age": 75, "state_pension_reported": 4826}, "sp 391.30x20": {"age": 75, "state_pension_reported": 7826},
        "ib 247.25x24": {"incapacity_benefit": 5934}, "ma 150x39": {"maternity_allowance": 5850},
    }.items():
        run(label, {"p": {**S, **x}}, ["sda"])
        run(label + " entered", {"p": {**S, **x, "sda_overlapping_benefit_weeks": {"sp": 20, "ib": 24, "ma": 39}[label[:2]]}}, ["sda"])
    run("ma then jsa 52", {"p": {**S, "maternity_allowance": 5850, "jsa_contrib": 95.55 * 13, "sda_overlapping_benefit_weeks": 52}}, ["sda"])
    run("wpa 5200", {"p": {**S, "widowed_parents_allowance": 5200}}, ["sda"])
    low = {"gov.dwp.sda.maximum": {"2026": 20}}
    run("low esa 10", {"p": {**S, "esa_contrib": 955.5}}, ["sda"], reform=low)
    run("low esa 10 entered", {"p": {**S, "esa_contrib": 955.5, "sda_overlapping_benefit_weeks": 10}}, ["sda"], reform=low)
    run("low scot carer", {"p": {**S, "care_hours": 40, "esa_contrib": 520}}, ["sda", "carer_support_payment"], region="SCOTLAND", reform=low)
    run("scot carer wwp 9000", {"p": {**S, "care_hours": 40, "war_widows_pension": 9000}}, ["sda", "carer_support_payment"], region="SCOTLAND")
    run("scot carer wwp no sda", {"p": {"age": 55, "care_hours": 40, "war_widows_pension": 1881.5, "war_widows_pension_weeks": 10}}, ["carer_support_payment"], region="SCOTLAND")
    run("scot carer neg wwp", {"p": {"age": 55, "care_hours": 40, "war_widows_pension": -1000}}, ["carer_support_payment"], region="SCOTLAND")
    run("worked", {"p": P}, ["sda", "pension_credit"])
    run("spa after 6 oct, reported", {"p": {**S, "age": 65, "date_of_birth": 19601206, "state_pension_reported": 2000}}, ["state_pension", "sda"])
    run("spa after 6 oct, entered", {"p": {**S, "age": 65, "date_of_birth": 19601206, "state_pension": 2000}}, ["state_pension", "sda"], year=2027)
    # Working Tax Credit partner exception, a couple in 2024-25.
    C = lambda **k: {"w": {"age": 40, "employment_income": 9000, "hours_worked": 17 * 52, "working_tax_credit_reported": 3000}, "s": {"age": 45, "sda_reported": 1, **k}, "c": {"age": 6, "child_tax_credit_reported": 3000}}
    run("wtc couple none", C(), ["sda", "working_tax_credit", "child_tax_credit"], year=2024)
    run("wtc couple war widow", C(war_widows_pension=9000), ["sda", "working_tax_credit", "child_tax_credit", "household_net_income"], year=2024)
    # England's free hours and Tax-Free Childcare beside a worker.
    F = lambda **k: {"w": {"age": 40, "employment_income": 40000}, "s": {"age": 45, "sda_reported": 1, **k}, "c": {"age": 3, "childcare_expenses": 6000}}
    for region in ("LONDON", "WALES"):
        for x in ({}, {"war_widows_pension": 9000}):
            run(f"childcare {region} {x}", F(**x), ["sda", "tax_free_childcare", "extended_childcare_entitlement", "is_child_receiving_extended_childcare", "childcare_offer_for_wales"], region=region, unit={"would_claim_tfc": True})
    # Two carers' dates: a value entered for one person only.
    run("sda entered for one", {"p": {"age": 50, "sda": 3000, "incapacity_benefit": 5000}, "q": {"age": 50, "sda_reported": 1}}, ["sda", "sda_pre_overlap"])
    pytest.fail("\n".join(["CASES", *["C " + x for x in lines]]), pytrace=False)
