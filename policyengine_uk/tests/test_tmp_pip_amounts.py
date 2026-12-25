from policyengine_uk.tests.test_pip_activity_descriptors import _simulation

VARS = ("pip_dl", "pip_m", "pip", "adp_daily_living", "receives_enhanced_pip_dl",
        "has_enhanced_pip_dl_award", "pip_dl_category", "pip_dl_activity_points")


def test_look():
    out = []
    for a in (
        {"pip_dl_communicating_verbally": {"2026": "E"}},
        {"pip_dl_points": {"2026": 12}},
        {"pip_dl_activity_points": {"2026": 12}},
    ):
        for region, amount in (("LONDON", "pip_dl"), ("SCOTLAND", "adp_daily_living")):
            s = _simulation({"a": a, "b": {amount: {"2026": 3988.4}}}, region)
            for y in (2026, 2027):
                out.append((list(a)[0], region, y, {v: list(s.calculate(v, y)) for v in VARS}))
    # A new descriptor after a total of zero for a year in between.
    s = _simulation({"a": {
        "pip_dl_communicating_verbally": {"2024": "E"},
        "pip_dl_points": {"2025": 0},
        "pip_dl_preparing_food": {"2026": "B"},
    }})
    out.append([(y, float(s.calculate("pip_dl_activity_points", y)[0]), str(s.calculate("pip_dl_category", y)[0])) for y in (2024, 2025, 2026)])
    assert not out, "\n".join(map(str, out))
