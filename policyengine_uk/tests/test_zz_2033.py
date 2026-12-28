from policyengine_uk import Simulation


def test_zz():
    out = []
    ys = range(2025, 2036)
    for new in (False, True):
        s = Simulation(
            situation={
                "people": {"p": {"age": {y: 40 for y in ys}, "uc_limited_capability_for_WRA": {y: True for y in ys}}},
                "benunits": {"b": {"members": ["p"], "uc_receives_new_claimant_health_element": {y: new for y in ys}}},
                "households": {"h": {"members": ["p"]}},
            }
        )
        out.append(f"ZZ new={new} " + ", ".join(f"{y}:{s.calculate('uc_LCWRA_element', y)[0]:.2f}" for y in ys))
    assert False, "\n" + "\n".join(out)
