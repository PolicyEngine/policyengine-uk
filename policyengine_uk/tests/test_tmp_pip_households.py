from policyengine_uk import Simulation


def test_look():
    out = []
    for homes in ([["a"], ["b"]], [["a", "b"]]):
        for region in ("LONDON", "SCOTLAND"):
            s = Simulation(
                situation={
                    "people": {
                        "a": {"age": {"2026": 40}, "pip_dl_points": {"2026": 12}},
                        "b": {
                            "age": {"2026": 40},
                            "pip_dl_category": {"2026": "STANDARD"},
                        },
                    },
                    "benunits": {n: {"members": [n]} for n in "ab"},
                    "households": {
                        f"h{i}": {"members": m, "region": {"2026": region}}
                        for i, m in enumerate(homes)
                    },
                }
            )
            v = "pip_dl" if region == "LONDON" else "adp_daily_living"
            out.append(
                (len(homes), region, [s.calculate(v, y).tolist() for y in (2026, 2027)])
            )
    raise AssertionError("LOOK " + repr(out))
