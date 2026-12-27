"""Throwaway law sheet: Schedule 4 and regulations 80A, 80B and 105 of SI 2011/1986. Not for merging."""
import math
PP, EP = "personal_pension_contributions", "employee_pension_contributions"
HOME, OUT, LON = "LIVING_WITH_PARENTS", "AWAY_OUTSIDE_LONDON", "AWAY_IN_LONDON"
def relief(d):
    # Finance Act 2004 s.190: up to relevant earnings, or 3,600 for relief at source. The trading allowance leaves profit less 1,000.
    if d["age"] >= 75: return 0
    E = d.get("employment_income", 0) + max(0, d.get("self_employment_income", 0) - 1000); pp, ep = d.get(PP, 0), d.get(EP, 0)
    return min(pp + ep, E + min(max(0, 3600 - E), pp))
def steps(x, lo, s): return math.floor(round(max(0, round(float(x) * 100) - lo * 100) / (100 * s), 6))
def loan(p, x, arr, special):
    a = {HOME: "living_with_parents", OUT: "away_outside_london", LON: "away_in_london"}[arr]; f = p.full_time
    if special: v = f.maximum_entitled_to_benefits[a] - steps(min(x, 42875), 25000, float(f.taper.entitled_to_benefits.first_stage[a])) - steps(x, 42875, float(f.taper.entitled_to_benefits.second_stage[a]))
    else: v = f.maximum[a] - steps(x, 25000, float(f.taper.not_entitled[a]))
    return max(v, f.minimum[a])
