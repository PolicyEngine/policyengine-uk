from policyengine_uk import Simulation

Y = 2024


def loan(parent_age, tenure, pay):
    f = lambda d: {k: {Y: v} for k, v in d.items()}
    home = {"region": "NORTH_WEST"}
    if tenure:
        home["tenure_type"] = tenure
    s = Simulation(situation={
        "people": {"p": f({"age": parent_age, "employment_income": 45000}), "s": f({"age": 20, "employment_income": pay, "in_HE": True, "is_in_full_time_education": True, "current_education": "TERTIARY"})},
        "benunits": {"a": {"members": ["p"]}, "b": {"members": ["s"]}},
        "households": {"h": {"members": ["p", "s"], **f(home)}},
    })
    return "sponsor=%.0f assessed=%.0f loan=%.0f" % (s.calculate("maintenance_loan_sponsor_income", Y)[1], s.calculate("maintenance_loan_household_income", Y)[1], s.calculate("maintenance_loan", Y)[1])


def test_print():
    raise AssertionError("\n" + "\n".join(f"ZZ parent {a} {t} pay {p}: {loan(a, t, p)}" for a in (50, 56, 60) for t in (None, "OWNED_OUTRIGHT", "RENT_PRIVATELY", "RENT_FROM_COUNCIL") for p in (0, 30000)))
