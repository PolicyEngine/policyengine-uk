"""How much income tax the Council Tax Reduction figures work out again, on made-up households."""
import json, resource, sys, time
import numpy as np

N, YEAR = 24_000, 2026


def main(out):
    import policyengine_uk
    from policyengine_uk import Simulation
    from policyengine_uk.variables.gov.dwp.pension_credit import pension_credit_earnings_income_tax as module
    r = np.random.default_rng(1)
    pensioner = r.random(N) < 0.3; couple = r.random(N) < 0.55
    owner = np.repeat(np.arange(N), 1 + couple); count = len(owner)
    old = pensioner[owner]
    def some(share, low, high): return np.where(r.random(count) < share, np.round(r.uniform(low, high, count), 2), 0)
    def where(a, b): return np.where(old, a, b)
    columns = {"age": where(r.integers(67, 88, count), r.integers(22, 62, count)),
        "employment_income_before_lsr": where(some(.12, 500, 20_000), some(.75, 5_000, 80_000)),
        "self_employment_income": where(some(.03, 500, 9_000), some(.1, 1_000, 40_000)),
        "state_pension_reported": where(np.round(r.uniform(6_000, 13_000, count), 2), 0.0),
        "private_pension_income": where(some(.7, 500, 30_000), 0.0),
        "savings_interest_income": some(.6, 5, 2_500), "dividend_income": some(.12, 10, 8_000), "property_income": some(.06, 1_100, 9_000),
        "is_claimant_or_partner": np.ones(count, bool)}
    people = {f"p{i}": {} for i in range(count)}
    members = [[] for _ in range(N)]
    for i, o in enumerate(owner): members[o].append(f"p{i}")
    regions = ["NORTH_WEST", "SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
    area = r.integers(0, 5, N)
    situation = {"people": {f"p{i}": {k: {YEAR: v[i].item()} for k, v in columns.items()} for i in range(count)},
        "benunits": {f"b{i}": {"members": m, "is_married": {YEAR: bool(len(m) > 1)}} for i, m in enumerate(members)},
        "households": {f"h{i}": {"members": m, "region": {YEAR: regions[area[i]]}, "council_tax": {YEAR: 2_000.0}} for i, m in enumerate(members)}}
    sim = Simulation(situation=situation)
    for name in ("income_tax", "pension_credit", "housing_benefit"): sim.calculate(name, YEAR)
    formulas = sim.tax_benefit_system.variables[module.PRE_CHARGE_TAX].formulas
    [(start, original)] = formulas.items(); worked = []
    def counted(person, period, parameters):
        worked.append(person.count); return original(person, period, parameters)
    formulas[start] = counted
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    t = time.process_time(); import cProfile, pstats, io; pr = cProfile.Profile(); pr.enable(); total = float(np.sum(sim.calculate("council_tax_reduction", YEAR))); pr.disable(); t = time.process_time() - t
    text = io.StringIO(); st = pstats.Stats(pr, stream=text); st.sort_stats("tottime").print_stats(22); st.sort_stats("cumulative").print_stats("household_subset|other_counted|get_branch|drop_computed|with_inputs|adjusted_assess|release|clone|council_tax_reduction_tax_ded")
    open(out + ".prof", "w").write(text.getvalue())
    json.dump({"file": policyengine_uk.__file__, "seconds": round(t, 1), "tax calculations": len(worked), "whole populations of tax": round(sum(worked) / count, 2), "total": total, "peak MB before": before, "peak MB after": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}, open(out, "w"))


main(sys.argv[1])
