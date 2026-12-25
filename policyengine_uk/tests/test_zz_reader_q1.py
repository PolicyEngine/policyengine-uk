import numpy as np, pytest
from policyengine_uk import Simulation

@pytest.mark.parametrize("year", [2025, 2026])
def test_half_year(year):
    grid = []
    for region in ("LONDON", "NORTH_EAST", "SCOTLAND"):
        for couple, kids, own, partner in ((0, 0, 0, 0), (0, 0, 2000, 0), (0, 0, 5000, 0), (0, 0, 8000, 0), (1, 0, 0, 0), (1, 0, 0, 5000), (1, 0, 0, 9500), (0, 2, 0, 0), (0, 2, 5000, 0), (1, 2, 0, 0), (1, 2, 0, 5000), (1, 2, 0, 9500)):
            for rent in (6000, 8000, 10000, 11000, 12000, 13000, 14000, 15000, 16000, 18000, 20000, 25000):
                for n in (26, 27): grid.append((region, couple, kids, own, partner, rent, n))
    def sim(kind, award=None):
        s = {"people": {}, "benunits": {}, "households": {}}
        for i, (region, couple, kids, own, partner, rent, n) in enumerate(grid):
            a = {"age": 40, "employment_income": own, "weekly_hours": 10 if own else 0}
            if kind != "none":
                a["esa_contrib_assessed_conditions_met"] = True
                a["esa_contrib_assessed_support_group_weeks"] = 52 if kind == "full" else n
                if kind in ("full", "on"): a["esa_contrib_use_assessed_award"] = True
                else: a["esa_contrib_reported"] = float(award[i])
            ps = [a] + ([{"age": 40, "employment_income": partner, "weekly_hours": 12 if partner else 0}] if couple else []) + [{"age": 6}] * kids
            names = [f"p{i}_{j}" for j in range(len(ps))]
            for m, p in zip(names, ps): s["people"][m] = {k: {year: v} for k, v in p.items()}
            s["benunits"][f"b{i}"] = {"members": names, "would_claim_uc": {year: True}, "is_married": {year: bool(couple)}}
            s["households"][f"h{i}"] = {"members": names, "region": {year: region}, "rent": {year: rent}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "council_tax": {year: 1500}}
        z = Simulation(situation=s)
        first = np.array([k.endswith("_0") for k in s["people"]])
        return (z.calculate("household_net_income", year).astype(float), z.calculate("esa_contrib", year)[first], z.calculate("uc_disability_elements", year).astype(float), z.calculate("universal_credit", year).astype(float), z.calculate("benefit_cap_reduction", year).astype(float), z.calculate("council_tax_benefit", year).astype(float), z.calculate("uc_work_allowance", year).astype(float))
    none, full, on = sim("none"), sim("full"), sim("on"); off = sim("off", on[1])
    w = np.array([g[-1] for g in grid]) / 52
    law = w * full[0] + (1 - w) * none[0]
    e_on, e_off = on[0] - law, off[0] - law
    added = np.abs(e_on) - np.abs(e_off); element = full[2] - none[2]
    order = np.argsort(-(added - element)); out = [f"{year}: {len(grid)} homes, element {element.min():.2f}..{element.max():.2f}, further than off: {(added > 1).sum()}, added more than one element by >£1: {(added > element + 1).sum()}, by >£100: {(added > element + 100).sum()}, >£500: {(added > element + 500).sum()}, max added {added.max():.2f}"]
    kinds = {}
    for i in np.where(added > element + 100)[0]:
        g = grid[i]; k = (g[1], g[2], g[3], g[4]); kinds[k] = kinds.get(k, 0) + 1
    kinds = {}
    for i, g in enumerate(grid):
        k = (g[0][:5],) + g[1:5]; kinds.setdefault(k, []).append(i)
    for k, ix in kinds.items():
        ix = np.array(ix); over = ix[added[ix] > element[ix] + 100]
        out.append(f"{k} homes {len(ix)} max added {added[ix].max():.2f} over element+100: {len(over)} from rent {min([grid[i][5] for i in over], default=0)}")
    for i in range(len(grid)):
        g = grid[i]
        if added[i] > element[i] + 100 and g[-1] == 26 and g[5] == min(grid[j][5] for j in kinds[(g[0][:5],) + g[1:5]] if added[j] > element[j] + 100):
            out.append(f"{g} law {law[i]:.2f} on {on[0][i]:.2f} off {off[0][i]:.2f} added {added[i]:.2f} | UC on/off {on[3][i]:.2f}/{off[3][i]:.2f} CTR {on[5][i]:.2f}/{off[5][i]:.2f} WA {on[6][i]:.0f}/{off[6][i]:.0f} cap n/f/on/off {none[4][i]:.0f}/{full[4][i]:.0f}/{on[4][i]:.0f}/{off[4][i]:.0f}")
    pytest.fail("\n".join(out))
