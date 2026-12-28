import pytest
from policyengine_uk import Simulation


@pytest.mark.parametrize("on", [False, True])
def test_example(on):
    out = []
    for people in (
        [(65, 30_000, {"is_benunit_head": True}), (35, 70_000, {})],
        [(57, 30_000, {"is_benunit_head": True}), (52, 85_000, {}), (81, 0, {})],
        [(49, 45_000, {"is_parent": True}), (23, 70_000, {})],
        [(20, 70_000, {}), (17, 20_000, {})],
    ):
        kids = 1 if people[0][0] == 49 else 3
        p = {f"a{i}": {"age": {2028: a}, "employment_income": {2028: w}, **{k: {2028: v} for k, v in e.items()}} for i, (a, w, e) in enumerate(people)}
        p |= {f"k{i}": {"age": {2028: i}} for i in range(kids)}
        m = list(p)
        s = Simulation(
            situation={"people": p, "benunits": {"b": {"members": m, "would_claim_child_benefit": {2028: True}, "child_benefit_opts_out": {2028: False}}}, "households": {"h": {"members": m}}},
            reform={"gov.contrib.conservatives.cb_hitc_household": {"2028": True}} if on else None,
        )
        out.append((s.calculate("CB_HITC", 2028).tolist(), float(s.calculate("child_benefit", 2028).sum())))
    pytest.fail(f"{on} {out}", pytrace=False)
