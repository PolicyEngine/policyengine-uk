import base64, json, random, zlib
import numpy as np, pytest
from policyengine_uk import Simulation, parameters

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

PLACES = [("SOUTH_EAST", "MAIDSTONE"), ("WALES", "CARDIFF"), ("SCOTLAND", "LOTHIAN"), ("NORTHERN_IRELAND", "BELFAST")]


def esa_rates(y):
    try:
        c = parameters(f"{y}-04-30").gov.dwp.ESA.contrib
        return float(c.main_rate), float(c.support_component), float(c.work_related_activity_component)
    except Exception:
        return 73.1, 36.2, 29.05


def draw():
    r = random.Random(20270102)
    homes = []
    for i in range(380):
        y = 2013 + i % 18
        h = dict(i=i, y=y, place=r.choice([0, 0, 1, 2, 2, 3]), mode=r.choice([0, 1, 1, 1, 2]))
        t = r.random()
        h["kind"] = "social" if t < .72 else "private" if t < .86 else "owner" if t < .90 else "temp" if t < .95 else "pensioner"
        h["uc"] = r.random() < .5 and h["kind"] != "pensioner"
        h["couple"] = r.random() < .3
        h["age"] = r.randint(68, 82) if h["kind"] == "pensioner" else r.randint(25, 60)
        h["kids"] = []
        if r.random() < .5 and h["kind"] != "pensioner":
            n = r.choice([1, 1, 2])
            a = r.randint(1, 8)
            h["kids"] = [[a, True]] + ([[a + 1, True]] if n == 2 else [])
            h["kid_dla"] = n == 1 and r.random() < .35
        h["foster"] = r.choice(["none", "none", "approved", "approved", "approved", "placed"])
        h["placed_age"] = r.randint(3, 15)
        h["esa"] = r.choice(["none", "work", "work", "support"]) if h["kind"] != "pensioner" else "none"
        h["pay"] = r.choice([0, 0, r.randint(7, 24) * 1000]) if (h["esa"] == "none" or h["couple"]) else 0
        h["pension"] = r.choice([0, 0, r.randint(2, 9) * 1000])
        h["pip"] = r.random() < .25
        h["son"] = r.choice(["no"] * 6 + ["work", "idle", "esa"])
        h["base"] = 1 + (1 if h["kids"] else 0) + (1 if h["son"] != "no" else 0)
        h["spare"] = r.choice([0, 1, 1, 2, 3])
        h["rooms"] = h["base"] + h["spare"]
        h["count"] = r.choice([0, 0, 0, None, h["spare"]])
        h["rent"] = r.randint(50, 140) * 100
        h["ct"] = r.randint(9, 22) * 100
        homes.append(h)
    return homes


def situation(homes):
    s = dict(people={}, benunits={}, households={})
    for h in homes:
        y, k = h["y"], f"h{h['i']}"
        d = lambda v: {a: {y: b} for a, b in v.items()}
        main, sup, wrac = esa_rates(y)
        who = lambda **v: d({"is_male": True, "dla_sc_category": "NONE", "pip_m_category": "NONE", "esa_income_reported": 0,
                             "esa_contrib_reported": 0, "employment_income": 0, "private_pension_income": 0, "hours_worked": 0,
                             "housing_benefit_reported": 0, "is_looked_after_by_local_authority": False, "is_household_head": False,
                             "is_approved_foster_parent_without_placement": False,
                             "is_housing_benefit_approved_foster_parent_without_placement": False, **v})
        approved = h["foster"] == "approved"
        esa = {"none": 0, "work": main + (wrac if y < 2017 else 0), "support": main + sup}[h["esa"]] * 52
        a = dict(age=h["age"], is_household_head=True, esa_contrib_reported=round(esa, 2), private_pension_income=h["pension"],
                 pip_m_category="STANDARD" if h["pip"] else "NONE", housing_benefit_reported=0 if h["uc"] and h["kind"] != "temp" else 1,
                 is_approved_foster_parent_without_placement=approved,
                 is_housing_benefit_approved_foster_parent_without_placement=approved)
        pay = dict(employment_income=h["pay"], hours_worked=1000 if h["pay"] else 0)
        extra = {}
        if h["mode"] >= 1:
            extra["esa_includes_support_component"] = h["esa"] == "support"
        if h["mode"] == 2:
            extra["uc_limited_capability_for_work"] = h["esa"] != "none"
        off = {n: False for n in extra}
        if h["esa"] == "none" and not h["couple"]:
            a.update(pay)
        fam = [f"{k}a"]
        s["people"][f"{k}a"] = who(**a, **extra)
        if h["couple"]:
            fam.append(f"{k}b")
            s["people"][f"{k}b"] = who(age=h["age"], is_male=False, **pay, **off)
        for j, (age, male) in enumerate(h["kids"]):
            fam.append(f"{k}c{j}")
            s["people"][f"{k}c{j}"] = who(age=age, is_male=male, dla_sc_category="MIDDLE" if h.get("kid_dla") else "NONE", **off)
        if h["foster"] == "placed":
            fam.append(f"{k}f")
            s["people"][f"{k}f"] = who(age=h["placed_age"], is_looked_after_by_local_authority=True, **off)
        everyone = list(fam)
        s["benunits"][f"{k}u"] = dict(members=fam, **d(dict(would_claim_uc=h["uc"], in_specified_or_temporary_accommodation=h["kind"] == "temp", housing_benefit_shares_accommodation=False)))
        if h["son"] != "no":
            everyone.append(f"{k}s")
            s["people"][f"{k}s"] = who(age=23, employment_income=15000 if h["son"] == "work" else 0, hours_worked=1400 if h["son"] == "work" else 0,
                                       esa_income_reported=3000 if h["son"] == "esa" else 0, **off)
            s["benunits"][f"{k}v"] = dict(members=[f"{k}s"], **d(dict(would_claim_uc=False, in_specified_or_temporary_accommodation=False, housing_benefit_shares_accommodation=False)))
        region, brma = PLACES[h["place"]]
        tenure = {"social": "RENT_FROM_COUNCIL", "private": "RENT_PRIVATELY", "owner": "OWNED_WITH_MORTGAGE", "temp": "RENT_FROM_COUNCIL", "pensioner": "RENT_FROM_COUNCIL" if h["i"] % 2 else "RENT_PRIVATELY"}[h["kind"]]
        s["households"][f"{k}h"] = dict(members=everyone, **d(dict(region=region, brma=brma, tenure_type=tenure, rent=0 if h["kind"] == "owner" else h["rent"],
            num_bedrooms=h["rooms"], council_tax=h["ct"], housing_benefit_unused_bedrooms=-1 if h["count"] is None else h["count"])))
    return s


VARS = ["universal_credit", "universal_credit_pre_benefit_cap", "uc_housing_costs_element", "uc_maximum_amount", "uc_income_reduction", "uc_non_dep_deductions", "LHA_allowed_bedrooms",
        "uc_LCWRA_element", "uc_work_allowance", "uc_unearned_income", "uc_disability_elements",
        "housing_benefit", "housing_benefit_entitlement", "housing_benefit_applicable_amount", "housing_benefit_applicable_income", "housing_benefit_non_dep_deductions",
        "housing_benefit_LHA_additional_bedrooms", "housing_benefit_LHA_rate", "disability_premium", "housing_benefit_family_premium", "housing_benefit_child_disability_premiums", "uc_earned_income_before_work_allowance", "council_tax_reduction"]


def values(homes):
    sim = Simulation(situation=situation(homes))
    y = homes[0]["y"]
    names = list(sim.benunits.ids) if hasattr(sim, "benunits") else list(sim.populations["benunit"].ids)
    got = {}
    for v in VARS:
        try:
            got[v] = np.asarray(sim.calculate(v, y))
        except (TypeError, NameError):
            raise
        except Exception as e:
            got[v] = f"{type(e).__name__}"
    hh = np.asarray(sim.calculate("household_net_income", y)).tolist()
    out = {}
    for n, h in enumerate(homes):
        u = names.index(f"h{h['i']}u")
        out[h["i"]] = [(round(float(got[v][u]) * 100) if not isinstance(got[v], str) else got[v]) for v in VARS] + [round(hh[n] * 100)]
    return out


def compact(homes):
    res = {}
    for y in sorted({h["y"] for h in homes}):
        for mode in (0, 1, 2):
            batch = [h for h in homes if h["y"] == y and h["mode"] == mode]
            if not batch:
                continue
            try:
                res.update(values(batch))
            except Exception as e:
                for h in batch:
                    try:
                        res.update(values([h]))
                    except Exception as e1:
                        res[h["i"]] = f"STOP {type(e1).__name__} {str(e1)[:70]}"
    return res


def show(tag, data):
    z = base64.b64encode(zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)).decode()
    parts = [z[i:i + 372] for i in range(0, len(z), 372)]
    raise AssertionError("\n".join(f"DIAG {tag}{n:02d} {p}" for n, p in enumerate(parts)) + f"\nDIAG {tag}END {len(parts)}")


def test_first():
    show("a", compact([h for h in draw() if h["y"] <= 2021]))


def test_second():
    show("b", compact([h for h in draw() if h["y"] > 2021]))
