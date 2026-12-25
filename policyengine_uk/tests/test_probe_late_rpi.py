from policyengine_uk import Simulation

RPI = "gov.economic_assumptions.yoy_growth.obr.rpi"
EARN = "gov.economic_assumptions.yoy_growth.obr.average_earnings"


def pay(reform):
    s = Simulation(
        situation={
            "people": {"p": {"age": {"2080": 40}, "employment_income_before_lsr": {"2080": 10_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        },
        reform=reform,
    )
    return [round(float(s.calculate("employment_income_before_lsr", y)[0]), 2) for y in (2079, 2080, 2081, 2082)]


def test_probe():
    for name, path in (("RPI", RPI), ("earnings", EARN)):
        for key in ("2078-01-01.2078-12-31", "2079-01-01.2079-12-31", "2080-01-01.2080-12-31"):
            try:
                print("ROW", name, key[:4], pay({path: {key: 0.03}}))
            except Exception as e:
                print("ROW", name, key[:4], type(e).__name__, str(e)[:120])
    print("ROW none", pay(None))
    assert False
