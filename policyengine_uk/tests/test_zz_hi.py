from policyengine_uk import Simulation

Y = 2026


def run(a_pay, a_div, b_pay, b_div=0, claimant="a"):
    p = {"a": {"age": 45, "employment_income": a_pay, "dividend_income": a_div}, "b": {"age": 40, "employment_income": b_pay, "dividend_income": b_div}, "c": {"age": 6}}
    p[claimant]["child_benefit_reported"] = 1406
    s = Simulation(situation={"people": {k: {n: {Y: v} for n, v in q.items()} for k, q in p.items()}, "benunits": {"u": {"members": ["a", "b", "c"]}}, "households": {"h": {"members": ["a", "b", "c"]}}})
    g = lambda v: [round(float(x), 6) for x in s.calculate(v, Y)][:2]
    return f"ani={g('adjusted_net_income')} higher={g('is_higher_earner')} charge={g('CB_HITC')}"


def test_print():
    out = ["ZZ example " + run(30000, 40000.01, 70000.02)]
    for d in (0, 1, 2, 3, 5, 10):
        out.append(f"ZZ younger +{d}p " + run(30000, 40000.01, round(70000.01 + d / 100, 2)))
        out.append(f"ZZ younger +{d}p, whole pay " + run(70000.01, 0, round(70000.01 + d / 100, 2)))
    raise AssertionError("\n" + "\n".join(out))
