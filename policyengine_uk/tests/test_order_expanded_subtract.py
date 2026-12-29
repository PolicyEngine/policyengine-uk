"""Every order of calls, for every switch and three kinds of class. Prints one line per cell."""
import warnings

import pytest
from policyengine_core.model_api import Variable
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

CPS = "gov.contrib.cps.marriage_tax_reforms."
SWITCHES = {
    "expanded": {CPS + "expanded_ma.remove_income_condition": {"2027": True}},
    "rate": {CPS + "expanded_ma.ma_rate": {"2027": 0.5}},
    "neutral": {CPS + "marriage_neutral_it.neutralise_income_tax": {"2027": True}},
    "charge": {"gov.contrib.conservatives.cb_hitc_household": {"2027": True}},
    "bonus": {"gov.contrib.scotland.scottish_child_payment.in_effect": {"2027": True}},
}
OUT = ("income_tax", "CB_HITC", "scottish_child_payment", "allowances")


def home():
    return {
        "people": {
            "a": {"age": {2027: 40}, "employment_income": {2027: 82_000}},
            "b": {"age": {2027: 38}, "employment_income": {2027: 4_000}},
            "c": {"age": {2027: 0}},
        },
        "benunits": {
            "f": {
                "members": ["a", "b", "c"],
                "is_married": {2027: True},
                "universal_credit": {2027: 5_000},
            }
        },
        "households": {"h": {"members": ["a", "b", "c"], "region": {2027: "SCOTLAND"}}},
    }


def built(reform=None, scenario=None):
    return Simulation(situation=home(), reform=reform, scenario=scenario)


# The sums that the expanded Marriage Allowance replaces with a formula.
SUMMED = {
    "expanded": ["allowances", "income_tax_charges", "income_tax_pre_charges", "pension_contributions"],
}
SUMMED["rate"] = SUMMED["expanded"]
AMOUNT = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
CHANGED = []


def classes(switch):
    names = SUMMED.get(switch, [])
    plain = built().tax_benefit_system.variables
    key = {n: "adds" if plain[n].adds else "subtracts" for n in names}
    terms = {n: list(getattr(plain[n], key[n])) for n in names}
    assert all(terms.values())

    class Same(Reform):
        def apply(self):
            for n in names:
                CHANGED.append(n)
                self.update_variable(type(n, (Variable,), {key[n]: terms[n]}))

    class Read(Reform):
        def apply(self):
            for n in names:
                CHANGED.append(n)
                self.update_variable(type(n, (Variable,), {key[n]: [*getattr(self.variables[n], key[n])]}))

    class Longer(Reform):
        def apply(self):
            CHANGED.append("allowances")
            held = [*self.variables["allowances"].adds, AMOUNT]
            self.update_variable(type("allowances", (Variable,), {"adds": held}))

    class Append(Reform):
        def apply(self):
            CHANGED.append("allowances")
            self.variables["allowances"].adds.append(AMOUNT)

    class Replace(Reform):
        def apply(self):
            for n in names:
                CHANGED.append(n)
                self.replace_variable(plain[n].__class__)

    class Subtract(Reform):
        def apply(self):
            CHANGED.append("allowances")
            self.update_variable(type("allowances", (Variable,), {"subtracts": ["other_deductions"]}))

    class Clear(Reform):
        def apply(self):
            CHANGED.append("allowances")
            self.variables["allowances"].formulas.clear()

    class Label(Reform):
        def apply(self):
            for n in names or ["CB_HITC", "scottish_child_payment"]:
                CHANGED.append(n)
                self.update_variable(type(n, (Variable,), {"label": "other"}))

    return {"same": Same, "read": Read, "longer": Longer, "append": Append, "replace": Replace, "subtract": Subtract, "clear": Clear, "label": Label}


def calc(s):
    s.calculate("income_tax", 2027)


def routes(switch, cls):
    def late(*calls):
        def f():
            s = built()
            for c in calls:
                s.apply_reform(c)
            return s

        return f

    def modifier(steps, before=()):
        def f():
            s = built()
            for c in before:
                s.apply_reform(c)

            def m(sim):
                for x in steps:
                    x(sim) if x is calc else sim.apply_reform(x)

            Scenario(simulation_modifier=m).apply(s)
            return s

        return f

    def at_construction(steps):
        def m(sim):
            for x in steps:
                x(sim) if x is calc else sim.apply_reform(x)

        return lambda: built(scenario=Scenario(simulation_modifier=m))

    def copy(make):
        def f():
            s = built()
            s.apply_reform(switch)
            t = make(s)
            t.apply_reform(cls)
            return t

        return f

    def copy_first(make):
        def f():
            s = built()
            t = make(s)
            t.apply_reform(switch)
            s.apply_reform(cls)
            return s

        return f

    def parent_after(make):
        def f():
            s = built(switch)
            make(s).apply_reform(cls)
            s.apply_reform({"gov.hmrc.income_tax.rates.uk[0].rate": 0.2})
            return s

        return f

    shared = lambda s: s.get_branch("x")
    own = lambda s: s.get_branch("x", clone_system=True)
    cloned = lambda s: s.clone()
    return {
        "built (class)": lambda: built(cls),
        "built (switch, class)": lambda: built((switch, cls)),
        "built (class, switch)": lambda: built((cls, switch)),
        "one call: switch, class": late((switch, cls)),
        "one call: class, switch": late((cls, switch)),
        "two calls: switch, class": late(switch, cls),
        "two calls: class, switch": late(cls, switch),
        "three calls: switch, class, class": late(switch, cls, cls),
        "three calls: switch, class, switch": late(switch, cls, switch),
        "built switch, late class": lambda: (lambda s: (s.apply_reform(cls), s)[1])(built(switch)),
        "built class, late switch": lambda: (lambda s: (s.apply_reform(switch), s)[1])(built(cls)),
        "late modifier: switch, calc, class": modifier([switch, calc, cls]),
        "late modifier: calc, class after late switch": modifier([calc, cls], [switch]),
        "late modifier: class, calc, class after late switch": modifier([cls, calc, cls], [switch]),
        "late modifier: class, calc, switch": modifier([cls, calc, switch]),
        "constructor modifier: switch, class": at_construction([switch, cls]),
        "constructor modifier: switch, calc, class": at_construction([switch, calc, cls]),
        "constructor modifier: class, calc, switch": at_construction([cls, calc, switch]),
        "constructor modifier: tuple": at_construction([(switch, cls)]),
        "shared branch gets the class": copy(shared),
        "branch with its own system": copy(own),
        "clone": copy(cloned),
        "branch switched, then the parent's class": copy_first(shared),
        "own-system branch switched, then the parent's class": copy_first(own),
        "parent after a clone's class": parent_after(cloned),
        "parent after an own-system branch's class": parent_after(own),
    }


def test_matrix_subtract(capsys):
    name = "expanded"
    warnings.simplefilter("ignore")
    cls = classes(name)["subtract"]
    lines = []
    for route, make in routes(expandedES[name], cls).items():
        CHANGED.clear()
        try:
            s = make()
            got = [round(float(s.calculate(o, 2027).sum()), 2) for o in OUT]
        except Exception as e:
            got = f"STOP {type(e).__name__}: {str(e)[:90]}".replace("\n", " ")
        assert CHANGED, (name, route, "the class changed nothing")
        lines.append(f"MATRIX|{name}|subtract|{route}|{got}")
        with capsys.disabled():
            print("\n" + lines[-1], flush=True)
    pytest.fail("\n".join(lines))
