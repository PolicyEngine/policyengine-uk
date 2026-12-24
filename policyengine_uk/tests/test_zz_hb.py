from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

Y = 2028


def change(kind, name):
    class Change(Reform):
        def apply(self):
            if kind == "neutralize":
                self.neutralize_variable(name)
                return
            gov = self.parameters.gov
            gov.add_child("abolitions", ParameterNode("gov.abolitions", data={}))
            gov.abolitions.add_child(
                name,
                Parameter(f"gov.abolitions.{name}", data={"values": {"2028-01-01": True}}),
            )

    return Change


def test_look():
    lines = []
    for balance, counted in [
        ("cash_isa_balance", "cash_isa"),
        ("lifetime_isa_balance", "lifetime_isa_countable_capital"),
    ]:
        for kind in ("none", "abolish", "neutralize"):
            sim = Simulation(
                situation={
                    "people": {"a": {"age": {Y: 50}, balance: {Y: 30_000}}},
                    "benunits": {"b": {"members": ["a"]}},
                    "households": {
                        "h": {
                            "members": ["a"],
                            "region": {Y: "LONDON"},
                            "tenure_type": {Y: "RENT_PRIVATELY"},
                            "rent": {Y: 9_000},
                        }
                    },
                },
                reform=None if kind == "none" else change(kind, counted),
            )
            got = {
                v: float(sim.calculate(v, Y)[0])
                for v in (
                    counted,
                    "housing_benefit_assessable_capital",
                    "uc_assessable_capital",
                    "pension_credit_assessable_capital",
                    "income_support_assessable_capital",
                )
            }
            lines.append(f"LOOK {kind} {got}")
    raise AssertionError("\n".join(lines))
