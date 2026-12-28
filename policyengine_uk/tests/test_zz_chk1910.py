"""Throwaway: random made-up homes. Fails on purpose to print."""

import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

NATIONS = ["NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "LONDON"]
YEARS = [2026, 2028]
P = "gov.dwp.housing_benefit.working_age_awards_payable"
KEEP = {
    f"{P}.{place}": {"2015-01-01.2040-12-31": 1}
    for place in ("great_britain", "northern_ireland")
}
MONEY = ["housing_benefit", "universal_credit", "esa_income", "pension_credit"]
WHOLE = ["household_net_income", "council_tax_benefit", "hbai_household_net_income"]


def draw_homes():
    r = random.Random(191028)
    homes = []

    def family(kind, ages, adults, **more):
        return dict(kind=kind, ages=ages, adults=adults, **more)

    def home(*families, nation=None, rent=None, tenure="RENT_FROM_COUNCIL", savings=0.0):
        homes.append(
            dict(
                families=families,
                nation=nation or r.choice(NATIONS),
                rent=round(r.uniform(2_000, 9_500), 2) if rent is None else rent,
                tenure=tenure,
                savings=savings,
            )
        )

    def people():
        shape = r.choice("1112233y")
        if shape == "1":
            return (r.randint(25, 62),), 1
        if shape == "y":
            return (r.randint(18, 24),), 1
        if shape == "2":
            return (r.randint(26, 62), r.randint(20, 62)), 2
        kids = tuple(r.randint(1, 15) for _ in range(r.randint(1, 3)))
        if r.random() < 0.5:
            return (r.randint(25, 45), *kids), 1
        return (r.randint(25, 45), r.randint(25, 45), *kids), 2

    def income():
        style = r.choice("0eop")
        if style == "e":
            return dict(earn=round(r.uniform(50, 12_000), 2))
        if style == "o":
            return dict(other=round(r.uniform(50, 12_500), 2))
        if style == "p":
            return dict(
                earn=round(r.uniform(50, 6_000), 2),
                other=round(r.uniform(50, 6_000), 2),
            )
        return {}

    def ordinary(kind, **unit):
        ages, adults = people()
        return family(kind, ages, adults, unit=unit, **income())

    for _ in range(150):
        home(ordinary("claims"))
    for _ in range(80):
        home(ordinary("does not claim", would_claim_uc_at_legacy_closure=False))
    for _ in range(40):
        home(ordinary("claims, private"), tenure="RENT_PRIVATELY")
    for _ in range(20):
        home(ordinary("claims, association"), tenure="RENT_FROM_HA")
    for i in range(40):  # an adult child in the home, without income or awards
        unit = {} if i % 2 else dict(would_claim_uc_at_legacy_closure=False)
        home(
            ordinary("with son, " + ("claims" if i % 2 else "none"), **unit),
            family("son", (r.randint(25, 40),), 1, hb=0.0),
        )
    for i in range(30):  # two families share the rent
        share = dict(liable_for_share_of_household_rent=True)
        home(
            ordinary("sharers", **share),
            ordinary("sharers", **share),
        )
    for value in (5_999.99, 6_000, 6_000.01, 6_250, 6_250.01, 15_999.99, 16_000, 16_000.01, -100.0):
        for nation in ("WALES", "NORTHERN_IRELAND"):
            for claim in (True, False):
                home(
                    family(
                        "savings limits",
                        (40,),
                        1,
                        unit=dict(would_claim_uc_at_legacy_closure=claim),
                        none=not claim,
                    ),
                    nation=nation,
                    savings=value,
                )
    for hb in (-5_000.0, -0.01, 0.0, 0.01, 1.0):
        for nation in ("WALES", "NORTHERN_IRELAND"):
            home(
                family("report zero or less" if hb <= 0 else "report of a penny", (40,), 1, hb=hb),
                nation=nation,
            )
    for other in (-3_000.0, -0.01):
        for nation in NATIONS:
            home(family("negative income", (45,), 1, other=other), nation=nation)
    for _ in range(25):
        home(ordinary("already on UC", would_claim_uc=True))
    for i in range(40):
        home(
            ordinary(
                "accommodation entered",
                would_claim_uc=bool(i % 2),
                in_specified_or_temporary_accommodation=True,
            )
        )
    for _ in range(30):
        home(ordinary("accommodation not entered"))
    for _ in range(25):
        a = r.randint(68, 95)
        ages = (a,) if r.random() < 0.5 else (a, r.randint(68, 90))
        home(family("pensioners", ages, len(ages), **income()))
    for age in (64, 65, 66, 67):
        for nation in ("SCOTLAND", "NORTHERN_IRELAND"):
            home(family("near pension age", (age,), 1), nation=nation)
    for age, who, kind in (
        (85, 0, "mixed-age, saved"),
        (79, 0, "mixed-age, saved"),
        (85, 1, "mixed-age, partner reports"),
        (69, 0, "mixed-age, unsaved"),
        (70, 0, "mixed-age, unsaved"),
    ):
        for nation in NATIONS:
            for claim in (True, False):
                home(
                    family(
                        kind,
                        (age, 50),
                        2,
                        reporter=who,
                        none=not claim,
                        unit=dict(would_claim_uc_at_legacy_closure=claim),
                    ),
                    nation=nation,
                )
    esa = dict(esa_income_reported=4_968.60, esa_income_appointee_saving=True)
    for nation in NATIONS:
        home(family("ESA saved", (45,), 1, people={0: esa}), nation=nation)
        home(family("ESA saved", (45, 44), 2, people={0: esa}), nation=nation)
        home(
            family(
                "ESA saved, both report",
                (45, 44),
                2,
                people={0: esa, 1: {**esa, "housing_benefit_reported": 1.0}},
            ),
            nation=nation,
        )
        home(
            family("ESA of the partner only", (45, 44), 2, people={1: esa}),
            nation=nation,
        )
        home(
            family(
                "ESA of the partner, confirmed",
                (45, 44),
                2,
                people={1: esa},
                unit=dict(housing_benefit_claimant_is_saved_esa_claimant=True),
            ),
            nation=nation,
        )
        home(
            family(
                "ESA without appointee",
                (45,),
                1,
                people={0: dict(esa_income_reported=4_968.60)},
            ),
            nation=nation,
        )
    for nation in ("WALES", "NORTHERN_IRELAND"):
        for pension in range(4_500, 10_501, 500):
            home(
                family("pension steps", (58,), 1, other=float(pension)),
                nation=nation,
                rent=7_800.0,
            )
    return homes


KEPT = {
    "already on UC", "accommodation entered", "pensioners", "mixed-age, saved",
    "ESA saved", "ESA saved, both report", "ESA of the partner, confirmed",
    "ESA without appointee", "report zero or less", "son",
}


def situation(homes, year, force=None):
    system_has = has_parameter()
    people, benunits, households, units = {}, {}, {}, []
    for i, home in enumerate(homes):
        everyone = []
        for k, fam in enumerate(home["families"]):
            names = []
            for j, age in enumerate(fam["ages"]):
                name = f"p{i}_{k}_{j}"
                person = dict(age=age, is_claimant_or_partner=j < fam["adults"])
                if j == 0:
                    person.update(
                        employment_income=fam.get("earn", 0.0),
                        private_pension_income=fam.get("other", 0.0),
                        weekly_hours=10 if fam.get("earn") else 0,
                    )
                if j == fam.get("reporter", 0):
                    person["housing_benefit_reported"] = fam.get("hb", 4_000.0)
                person.update(fam.get("people", {}).get(j, {}))
                people[name] = {key: {year: v} for key, v in person.items()}
                names.append(name)
            unit = dict(would_claim_uc=False)
            unit.update(fam.get("unit", {}))
            if not system_has:
                unit.pop("housing_benefit_claimant_is_saved_esa_claimant", None)
            if force and fam["kind"] not in KEPT:
                unit.update(force)
            benunits[f"b{i}_{k}"] = {
                "members": names,
                **{key: {year: v} for key, v in unit.items()},
            }
            units.append((i, fam))
            everyone += names
        households[f"h{i}"] = dict(
            members=everyone,
            rent={year: home["rent"]},
            savings={year: home["savings"]},
            tenure_type={year: home["tenure"]},
            region={year: home["nation"]},
        )
    return dict(people=people, benunits=benunits, households=households), units


SYSTEM = {}


def has_parameter():
    if "has" not in SYSTEM:
        dwp = CountryTaxBenefitSystem().parameters.gov.dwp
        SYSTEM["has"] = hasattr(dwp.housing_benefit, "working_age_awards_payable")
    return SYSTEM["has"]


def run(homes, year, keep=False, force=None):
    data, units = situation(homes, year, force)
    sim = Simulation(situation=data, reform=KEEP if keep and has_parameter() else None)
    parts = np.column_stack(
        [np.asarray(sim.calculate(n, year, map_to="benunit"), float) for n in MONEY]
    )
    whole = np.column_stack([np.asarray(sim.calculate(n, year, map_to="household"), float) for n in WHOLE])
    return parts, whole, units


def digest(*arrays):
    return hashlib.sha256(
        b"".join((np.round(a, 1) + 0.0).tobytes() for a in arrays)
    ).hexdigest()[:12]


def hand(fam, home):
    """Full-year Housing Benefit and Universal Credit from the 2026-27 rates."""
    ages, adults = fam["ages"], fam["adults"]
    kids = ages[adults:]
    earn, other, cap = fam.get("earn", 0), max(0, fam.get("other", 0)), home["savings"]
    sons = len(home["families"]) - 1
    allowance = 150.15 if adults == 2 else 75.65 if ages[0] < 25 and not kids else 95.55
    allowance += 87.88 * len(kids)
    disregard = 10 if adults == 2 else 25 if kids else 5
    steps = int(np.ceil(round(max(0, cap - 6_000) / 250, 6)))
    income = max(0, earn / 52 - disregard) + other / 52 + steps
    hb = home["rent"] / 52 - 20.40 * sons - 0.65 * max(0, income - allowance)
    hb = 0 if hb < 0.5 else hb * 52
    young = max(ages[:adults]) < 25
    standard = {(1, True): 338.58, (1, False): 424.90, (2, True): 528.34, (2, False): 666.97}
    children = 303.94 * len(kids)
    if any(age >= 11 for age in kids):  # born before 6 April 2017
        children += 351.88 - 303.94
    work = 427 if kids else 0
    uc = (
        standard[adults, young]
        + children
        + max(0, home["rent"] / 12 - 96.55 * sons)
        - 0.55 * max(0, earn / 12 - work)
        - other / 12
        - 4.35 * steps
    )
    if cap > 16_000:
        return 0, 0
    return hb, max(0, uc) * 12


@pytest.mark.parametrize("year", YEARS)
def test_homes(year):
    homes = draw_homes()
    out = [f"YEAR {year} homes {len(homes)}"]
    base, base_whole, units = run(homes, year, keep=True)
    on_uc, uc_whole, _ = run(homes, year, keep=True, force=dict(would_claim_uc=True))
    inside, _, _ = run(
        homes, year, keep=True, force=dict(in_specified_or_temporary_accommodation=True)
    )
    skip = [k for k, (_, f) in enumerate(units) if "confirmed" in f["kind"]]
    keep = np.ones(len(units), bool)
    keep[skip] = False
    homes_kept = np.ones(len(homes), bool)
    homes_kept[[units[k][0] for k in skip]] = False
    out.append(
        f"DIGEST {year} main {digest(base[keep], base_whole[homes_kept])} "
        f"uc {digest(on_uc[keep], uc_whole[homes_kept])} inside {digest(inside[keep])}"
    )
    if not has_parameter():
        raise AssertionError("\n".join(out))
    now, now_whole, _ = run(homes, year)
    # An income below zero counts as nil in a hand sum; London's cap differs.
    if year == 2026:
        worst = []
        for k, (i, fam) in enumerate(units):
            if fam["kind"].split(",")[0] not in ("claims", "does not claim", "with son", "savings limits", "pension steps"):
                continue
            if "private" in fam["kind"]:
                continue
            hb, uc = hand(fam, homes[i])
            worst.append((abs(base[k, 0] - hb), abs(on_uc[k, 1] - uc), k, hb, uc))
        for col, label in ((0, "HB"), (1, "UC")):
            bad = sorted((w for w in worst if w[col] > 0.06), key=lambda w: -w[col])
            out.append(f"HAND {label}: {len(worst)} checked, {len(bad)} differ")
            for w in bad[:5]:
                i, fam = units[w[2]]
                out.append(
                    f"  {fam['ages']}a{fam['adults']} e{fam.get('earn', 0)} o{fam.get('other', 0)}"
                    f" r{homes[i]['rent']} {homes[i]['nation'][:3]} hand {w[3]:.2f} {w[4]:.2f}"
                    f" model {base[w[2], 0]:.2f} {on_uc[w[2], 1]:.2f}"
                )
    total = lambda a: a.sum(axis=1)
    law = np.zeros(len(units))
    for k, (i, fam) in enumerate(units):
        kind = fam["kind"]
        days = {True: 178, False: 86}[homes[i]["nation"] == "NORTHERN_IRELAND"]
        old = days / 365 if year == 2026 else float(year < 2026)
        run_on = 14 / 365 if year == 2026 else 0
        if kind in KEPT:
            law[k] = total(base)[k]
        elif kind == "near pension age":
            law[k] = total(now)[k]
        elif kind == "accommodation not entered":
            law[k] = total(inside)[k]
        elif "none" in kind or "not claim" in kind or fam.get("none"):
            law[k] = total(base)[k] - base[k, 0] * (1 - old)
        else:
            law[k] = total(base)[k] * (old + run_on) + total(on_uc)[k] * (1 - old)
    was = np.abs(total(base) - law)
    is_ = np.abs(total(now) - law)
    moved = np.abs(now - base).max(axis=1) > 0.005
    step = was - is_
    moved_home = np.abs(now_whole - base_whole).max(axis=1) > 0.005
    out.append(f"moved families {moved.sum()} homes {moved_home.sum()} finite {np.isfinite(now).all()}")
    for kind in dict.fromkeys(f["kind"] for _, f in units):
        of = np.array([f["kind"] == kind for _, f in units])
        s = step[of]
        diff_uc = np.abs(now[of] - on_uc[of]).max()
        out.append(
            f"{kind}|n{of.sum()} mv{moved[of].sum()} near{(s > 0.05).sum()} far{(s < -0.05).sum()}"
            f" same{(np.abs(s) <= 0.05).sum()} best{s.max():.0f} worst{s.min():.0f}"
            f" off{is_[of].max():.2f} vsUC{diff_uc:.2f}"
        )
        if kind != "accommodation not entered":
            for k in sorted(np.flatnonzero(of & (step < -0.05)), key=lambda k: step[k])[: 2]:
                i, f = units[k]
                out.append(
                    f"  FAR {homes[i]['nation'][:5]}{f['ages']}a{f['adults']}e{f.get('earn', 0)}"
                    f"o{f.get('other', 0)}r{homes[i]['rent']} law{law[k]:.0f} was{total(base)[k]:.0f}"
                    f" now{total(now)[k]:.0f} hb{base[k, 0]:.0f} uc{on_uc[k, 1]:.0f}"
                )
    homes_kind = [set(f["kind"] for f in h["families"]) for h in homes]
    still = np.array([kinds <= KEPT for kinds in homes_kind])
    ni = np.array([homes[i]["nation"] == "NORTHERN_IRELAND" for i, _ in units])
    named = np.array([f["kind"] == "accommodation not entered" for _, f in units])
    for label, group in (("GB", ~ni & ~named), ("NI", ni & ~named)):
        far = group & (step < -0.05)
        out.append(f"{label} far {far.sum()} worst {step[group].min():.2f} least other {min([f.get('other', 0) for (_, f), x in zip(units, far) if x] or [0]):.0f}")
    out.append(f"KEPT homes {still.sum()} moved {(moved_home & still).sum()}")
    claims = np.array([kinds == {"claims"} for kinds in homes_kind])
    if year > 2026:
        gap = np.abs(now_whole - uc_whole)[claims].max(axis=0)
        out.append(f"claims against main's own UC claim, whole home: {gap.round(2)}")
    raise AssertionError("\n".join(out))
