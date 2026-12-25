"""Throwaway reader's test: made-up homes and parameter tree walks."""
import copy
import hashlib
import json
import math
import operator
import pickle
from operator import attrgetter

import numpy as np
import pytest
from policyengine_core.model_api import YEAR, Reform, Variable, max_, min_
from policyengine_core.parameters import ParameterNode, ParameterNodeAtInstant

from policyengine_uk import CountryTaxBenefitSystem, Scenario, Simulation
from policyengine_uk.entities import Person
from policyengine_uk.system import system
from policyengine_uk.utils.parameters import REMOVED_PARAMETERS

MALE = "gov.dwp.state_pension.age.male"
PATHS = [p for p in REMOVED_PARAMETERS if p != MALE]


def show(lines):
    pytest.fail("\n".join([""] + lines), pytrace=False)


def h(x):
    return hashlib.sha256(repr(x).encode()).hexdigest()[:10]


def attempt(f):
    try:
        v = f()
        return f"ok:{type(v).__name__}"
    except Exception as e:
        return ("DIR" if "has been removed" in str(e) else "bare") + ":" + type(e).__name__


def w_isinstance(n, p=""):
    if isinstance(n, ParameterNodeAtInstant):
        for k in n:
            yield from w_isinstance(n[k], f"{p}.{k}")
    else:
        yield p, n


def w_children(n, p=""):
    if hasattr(n, "_children"):
        for k, c in n._children.items():
            yield from w_children(c, f"{p}.{k}")
    else:
        yield p, n


def w_getattr(n, p=""):
    if hasattr(n, "_children"):
        for k in list(n):
            yield from w_getattr(getattr(n, k), f"{p}.{k}")
    else:
        yield p, n


def w_iter_first(n, p=""):
    """A walker that asks whether the value can be iterated."""
    try:
        ks = list(iter(n)) if not isinstance(n, (str, list, np.ndarray)) else None
    except TypeError:
        ks = None
    if ks is None:
        yield p, n
    else:
        for k in ks:
            yield from w_iter_first(n[k] if hasattr(n, "__getitem__") else k, f"{p}.{k}")


def w_dict(n):
    return {k: w_dict(n[k]) if isinstance(n[k], ParameterNodeAtInstant) else str(n[k]) for k in n}


def w_truth(n, p=""):
    """A walker that skips empty nodes with `if not node`."""
    if isinstance(n, ParameterNodeAtInstant):
        if not n:
            return
        for k in n:
            yield from w_truth(n[k], f"{p}.{k}")
    else:
        yield p, n


def test_walks():
    lines = []
    leaf = lambda it: [(a, str(b)) for a, b in it]
    for d in ("1990-01-01", "2015", "2021-04-06", "2025", "2026-12-25", "2031", "2050"):
        t = system.parameters(d)
        row = []
        for w in (w_isinstance, w_children, w_getattr, w_iter_first, w_truth):
            try:
                x = leaf(w(t))
                row.append(f"{w.__name__} {len(x)} {h(x)}")
            except Exception as e:
                row.append(f"{w.__name__} {type(e).__name__} {str(e)[:60]}")
        row.append("json " + h(json.dumps(w_dict(t))) + " repr " + h(repr(t)))
        lines.append(d + " | " + " | ".join(row))
    ds = [c.name for c in system.parameters.get_descendants()]
    lines.append(f"undated {len(ds)} {h(ds)} yaml-ish {h([getattr(c, 'description', None) for c in system.parameters.get_descendants()])}")
    show(lines)


def test_copies():
    lines = []
    t = system.parameters("2025")
    n = len(list(w_isinstance(t)))
    c = "gov.dwp.carer_premium.couple"
    vs = {"copy": lambda: copy.copy(t), "deepcopy": lambda: copy.deepcopy(t)}
    for pr in range(0, pickle.HIGHEST_PROTOCOL + 1):
        vs[f"pickle{pr}"] = lambda pr=pr: pickle.loads(pickle.dumps(t, pr))
    vs["params.clone"] = lambda: system.parameters.clone()("2025")
    vs["params deepcopy"] = lambda: copy.deepcopy(system.parameters)("2025")
    vs["params pickle"] = lambda: pickle.loads(pickle.dumps(system.parameters))("2025")
    vs["system.clone"] = lambda: system.clone().parameters("2025")
    vs["node alone copy"] = lambda: copy.deepcopy(attrgetter(c)(t))
    vs["node alone pickle"] = lambda: pickle.loads(pickle.dumps(attrgetter(c)(t)))
    for k, f in vs.items():
        try:
            x = f()
            if "alone" in k:
                lines.append(f"{k}: {type(x).__name__} {attempt(lambda: x * 52)} name {x._name}")
                continue
            same = repr(x) == repr(t)
            m = sum(1 for _ in w_isinstance(x))
            lines.append(f"{k}: {m == n} repr {same} | " + " ".join(sorted({attempt(lambda: attrgetter(p)(x) * 52) for p in PATHS})) + f" male.age {attrgetter(MALE)(x).age}")
        except Exception as e:
            lines.append(f"{k}: {type(e).__name__} {str(e)[:150]}")
    show(lines)


A = np.array([1.0, 2.0])
B = np.array([True, False])
USES = {
    "x*52": lambda x: x * 52, "52*x": lambda x: 52 * x, "x+1": lambda x: x + 1, "-x": lambda x: -x, "x//2": lambda x: x // 2, "x**2": lambda x: x**2, "divmod": lambda x: divmod(x, 2),
    "A*x": lambda x: A * x, "x*A": lambda x: x * A, "A+x": lambda x: A + x, "A>x": lambda x: A > x, "x<=A": lambda x: x <= A, "A==x": lambda x: A == x, "A/x": lambda x: A / x,
    "+=": lambda x: operator.iadd(A.copy(), x), "np.add": lambda x: np.add(A, x), "np.maximum": lambda x: np.maximum(A, x), "max_": lambda x: max_(A, x), "min_": lambda x: min_(x, A),
    "np.where": lambda x: np.where(B, x, 0), "np.where num": lambda x: np.where(B, x, 0) * 1.0, "np.array": lambda x: np.array(x), "np.array float": lambda x: np.array(x, dtype=float), "np.full": lambda x: np.full(2, x), "np.float32": lambda x: np.float32(x),
    "float": float, "int": int, "bool": bool, "not": lambda x: not x, "if x is None": lambda x: x is None, "abs": abs, "round": round, "round1": lambda x: round(x, 1), "floor": math.floor, "ceil": math.ceil, "sqrt": math.sqrt, "trunc": math.trunc, "range": range,
    "==0": lambda x: x == 0, "!=0": lambda x: x != 0, "in [..]": lambda x: x in [1, 2], "max(x,1)": lambda x: max(x, 1), "sum([x])": lambda x: sum([x]),
    "len": len, "list": list, "'a' in x": lambda x: "a" in x, "sorted": sorted, "sum(x)": sum, "any": any, "tuple*": lambda x: [*x], "np.isin": lambda x: np.isin(A, x), "for v in x": lambda x: [v for v in x], "zip": lambda x: list(zip(x, x)),
    "x[0]": lambda x: x[0], "x['a']": lambda x: x["a"], "x[:]": lambda x: x[:], "x[B]": lambda x: x[B], "x[A]": lambda x: x[np.array(["a"])],
    "x&B": lambda x: x & B, "B&x": lambda x: B & x, "x|B": lambda x: x | B, "x and 1": lambda x: x and 1, "~x": lambda x: ~x, "logical_and": lambda x: np.logical_and(B, x), "logical_not": lambda x: np.logical_not(x), "x@A": lambda x: x @ A, "x<<1": lambda x: x << 1,
    ".amount": lambda x: x.amount, ".calc": lambda x: x.calc(A), ".rates": lambda x: x.rates, "x()": lambda x: x("2025"), "hasattr": lambda x: hasattr(x, "amount"), "getattr default": lambda x: getattr(x, "amount", None),
    "hash": hash, "set": lambda x: {x}, "dict key": lambda x: {x: 1}, "str": str, "repr": repr, "f'{x}'": lambda x: f"{x}", "f'{x:.2f}'": lambda x: f"{x:.2f}", "%f": lambda x: "%f" % x, "json": json.dumps, "x.items": lambda x: x.items(),
}


def test_uses():
    t = system.parameters("2025")
    res = {}
    for u, f in USES.items():
        res[u] = "/".join(sorted({attempt(lambda: f(attrgetter(p)(t))) for p in PATHS}))
    by = {}
    for u, r in res.items():
        by.setdefault(r, []).append(u)
    lines = [f"{r}: {' ; '.join(us)}" for r, us in by.items()]
    par = lambda f: attempt(lambda: f(t))
    lines.append("parents by array: carer_premium " + par(lambda t: t.gov.dwp.carer_premium[np.array(["single"])]) + " ESA.income " + par(lambda t: t.gov.dwp.ESA.income[np.array(["x"])]) + " fares " + par(lambda t: t.gov.dft.bus[np.array(["x"])]) + " lsr " + par(lambda t: t.gov.simulation.labour_supply_responses[np.array(["x"])]) + " male*52 " + par(lambda t: attrgetter(MALE)(t) * 52))
    show(lines)


def test_traced():
    class zz_reader(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "reader"

        def formula(person, period, parameters):
            return person("age", period) * 0 + attrgetter(zz_reader.path)(parameters(period)) * 52

    class add_zz(Reform):
        def apply(self):
            self.add_variable(zz_reader)

    lines = []
    sit = dict(people={"a": {"age": {2025: 40}}}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"]}})
    for trace in (False, True):
        for path in ("gov.dwp.carer_premium.couple", "gov.dft.bus.uncapped_single_fare", "gov.dwp.carer_premium.single"):
            zz_reader.path = path
            try:
                s = Simulation(situation=copy.deepcopy(sit), reform=add_zz, trace=trace)
                r = attempt(lambda: s.calculate("zz_reader", 2025))
                try:
                    s = Simulation(situation=copy.deepcopy(sit), reform=add_zz, trace=trace)
                    s.calculate("zz_reader", 2025)
                    m = "no error"
                except Exception as e:
                    m = str(e)[:130]
            except Exception as e:
                r, m = "build", str(e)[:130]
            lines.append(f"trace={trace} {path}: {r} | {m}")
    # A traced simulation of an ordinary home, and its log.
    s = Simulation(situation=copy.deepcopy(sit), trace=True)
    lines.append(f"traced net income {s.calculate('household_net_income', 2025)[0]:.2f} log lines {len(s.tracer.computation_log.lines())}")
    show(lines)


def test_reforms():
    lines = []
    sit = dict(people={"a": {"age": {2025: 40}}}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"]}})
    new = lambda **k: Simulation(situation=copy.deepcopy(sit), **k)
    forms = {
        "dict": lambda p: new(reform={p: {"2025-01-01.2030-12-31": 1}}),
        "dict bare": lambda p: new(reform={p: 1}),
        "dict empty": lambda p: new(reform={p: {}}),
        "dict second": lambda p: new(reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2025": 1}, p: {"2025": 1}}),
        "tuple": lambda p: new(reform=({"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2025": 1}}, {p: {"2025": 1}})),
        "from_dict": lambda p: new(reform=Reform.from_dict({p: {"2025-01-01.2030-12-31": 1}}, country_id="uk")),
        "scenario": lambda p: new(scenario=Scenario(parameter_changes={p: {"2025": 1}})),
        "scenario bare": lambda p: new(scenario=Scenario(parameter_changes={p: 1})),
        "baseline.": lambda p: new(reform={"baseline." + p: {"2025": 1}}),
        "get_child.update": lambda p: system.clone().parameters.get_child(p).update(period="year:2025:1", value=1),
        "attr.update": lambda p: attrgetter(p)(system.clone().parameters).update(period="year:2025:1", value=1),
        "attr.values_list": lambda p: attrgetter(p)(system.clone().parameters).values_list,
    }
    for k, f in forms.items():
        lines.append(f"{k}: " + " ".join(sorted({attempt(lambda: f(p)) for p in REMOVED_PARAMETERS})))
    lines.append("labor spelling: " + attempt(lambda: new(reform={"gov.simulation.labor_supply_responses.obr_elasticities": {"2025": True}})))
    s = new(reform={"gov.dwp.carer_premium.single": {"2025-01-01.2025-12-31": 50}})
    t = s.tax_benefit_system.parameters("2025-06-01").gov.dwp.carer_premium
    lines.append(f"sibling reform: single {t.single} couple {attempt(lambda: t.couple * 1)}")
    s = new(reform={MALE + ".age": {"2025-01-01.2025-12-31": 70}})
    lines.append(f"male.age reform: {attrgetter(MALE)(s.tax_benefit_system.parameters('2025-06-01')).age}")
    show(lines)


def draw(r):
    m = lambda a, b: float(np.round(r.uniform(a, b), 2))
    kind = r.choice(["single", "couple", "two", "carers", "pension", "esa"])
    f = [[{"age": 40, "employment_income": m(-5, 40000), "savings_interest_income": m(-50, 3000)}]]
    if kind in ("couple", "carers"):
        f[0].append({"age": 38, "employment_income": m(0, 30000)})
    if kind == "two":
        f.append([{"age": 24, "self_employment_income": m(-3000, 9000)}])
    if kind == "carers":
        for p in f[0]:
            p.update(care_hours=40.0, employment_income=m(0, 5000), carers_allowance_reported=1.0)
    if kind == "pension":
        f = [[{"age": 75, "state_pension": m(3000, 12000), "private_pension_income": m(0, 5000)}, {"age": 71, "state_pension": 5000.0}]]
    if kind == "esa":
        f[0][0].update(esa_income_reported=4000.0, employment_income=0.0)
    if r.random() < 0.5:
        f[0].append({"age": 7})
    return str(r.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])), f, {"rent": m(0, 12000), "tenure_type": str(r.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"]))}


def test_homes():
    lines = []
    from policyengine_uk.system import system as s0
    known = set(s0.variables)
    for year in range(2015, 2032):
        r = np.random.default_rng(year)
        pe, bu, hh = {}, {}, {}
        for i in range(60):
            reg, fams, house = draw(r)
            names = []
            for j, fam in enumerate(fams):
                mem = []
                for k, p in enumerate(fam):
                    n = f"p{i}_{j}_{k}"
                    pe[n] = {a: {year: b} for a, b in p.items() if a in known}
                    mem.append(n)
                bu[f"b{i}_{j}"] = {"members": mem}
                names += mem
            hh[f"h{i}"] = {"members": names, "region": {year: reg}, **{a: {year: b} for a, b in house.items()}}
        rf = {"gov.dwp.carer_premium.single": {f"{year}-01-01.{year}-12-31": 100}} if year % 5 == 1 else None
        s = Simulation(situation=dict(people=pe, benunits=bu, households=hh), reform=rf)
        v = [np.round(np.asarray(s.calculate(x, year), float), 2) for x in ("household_net_income", "income_tax", "household_benefits", "carer_premium", "marriage_allowance")]
        lines.append(f"{year} {h([list(map(float, a)) for a in v])} net {v[0].sum():.2f} carer premium {v[3].sum():.2f}")
    show(lines)
