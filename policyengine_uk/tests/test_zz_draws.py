import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_old.old_premium import old_ctr_premium

N = 1500
NAME = "council_tax_reduction_pensioner_severe_disability_premium"


@pytest.mark.parametrize("supplied", [False, True])
@pytest.mark.parametrize("year", [2021, 2022, 2024, 2026])
def test_draws(year, supplied):
    rng = np.random.default_rng(year * 2 + supplied)
    y = year
    s = {"people": {}, "benunits": {}, "households": {}}
    facts = {}
    for h in range(N):
        nation = rng.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        couple = rng.random() < 0.9
        n_res = rng.choice([0, 0, 1, 2])
        n = 1 + couple + n_res
        names = []
        for i in range(n):
            resident = i >= 1 + couple
            young = (not resident) and i == 1 and rng.random() < 0.15
            p = {
                "age": 19 if young else int(rng.integers(68, 90)) if not resident else int(rng.integers(18, 60)),
                "is_blind": bool(rng.random() < 0.1),
                "would_receive_aa_or_dla_care_but_for_hospital_stay": bool(rng.random() < 0.25),
                "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay": bool(rng.random() < 0.2),
                "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay": bool(rng.random() < 0.25),
                "receives_carers_allowance": bool(rng.random() < 0.2),
                "receives_carer_support_payment": bool(rng.random() < 0.2),
                "has_uc_award_with_carer_element": bool(rng.random() < 0.1),
                "aa_category": "NONE",
                "pip_dl_category": "NONE",
                "adp_daily_living": 0,
                "has_middle_or_higher_cdp_care_award": False,
                "is_claimant_or_partner": True,
            }
            k = rng.choice(["none", "aa", "pip", "adp", "cdp"], p=[0.25, 0.3, 0.2, 0.15, 0.1])
            if k == "aa":
                p["aa_category"] = "HIGHER"
            if k == "pip":
                p["pip_dl_category"] = "STANDARD"
            if k == "adp":
                p["adp_daily_living"] = 4000
            if k == "cdp":
                p["has_middle_or_higher_cdp_care_award"] = True
            if supplied:
                p["is_cared_for_by_carer_benefit_recipient"] = bool(rng.random() < 0.4)
            name = f"p{h}_{i}"
            names.append(name)
            s["people"][name] = {a: {y: b} for a, b in p.items()}
            facts[name] = {**p, "kind": k}
        fam = names[: 1 + couple]
        s["benunits"][f"b{h}"] = {"members": fam}
        for r in names[1 + couple :]:
            s["benunits"][f"r{r}"] = {"members": [r]}
        s["households"][f"h{h}"] = {
            "members": names,
            "country": {y: str(nation)},
            "region": {y: "SOUTH_EAST" if nation == "ENGLAND" else str(nation)},
        }
    sim = Simulation(situation=s)
    new = np.asarray(sim.calculate(NAME, y))
    if "old_ctr_premium" not in sim.tax_benefit_system.variables:
        sim.tax_benefit_system.add_variable(old_ctr_premium)
    before = np.asarray(sim.calculate("old_ctr_premium", y))
    units = list(s["benunits"])
    reasons = {"named": 0, "cdp": 0}
    other = []
    for u in np.flatnonzero(np.abs(new - before) > 0.005):
        unit = units[u]
        home = s["households"][f"h{unit[1:]}"] if unit[0] == "b" else None
        nation = home["country"][y] if home else "?"
        fam = [facts[m] for m in s["benunits"][unit]["members"]]
        everyone = [facts[m] for m in home["members"]] if home else fam
        cdp = nation == "SCOTLAND" and sum(f["kind"] == "cdp" for f in fam) >= 1
        unlisted = [
            f
            for f in everyone
            if f["receives_carer_support_payment"]
            and not f["receives_carers_allowance"]
            and not f["has_uc_award_with_carer_element"]
        ]
        named = (
            supplied
            and nation in ("WALES", "ENGLAND")
            and unlisted
            and any(f["is_cared_for_by_carer_benefit_recipient"] for f in fam)
            and new[u] > before[u]
        )
        if cdp:
            reasons["cdp"] += 1
        elif named:
            reasons["named"] += 1
        else:
            other.append((unit, nation, float(before[u]), float(new[u]), fam))
    print("DRAWS", year, supplied, reasons, len(other), float((new > 0).mean()))
    assert not other, other[:3]
    import warnings

    warnings.warn(f"DRAWS {year} {supplied} {reasons} changed of {len(units)} units, {int((new > 0).sum())} with a premium")
    if year == 2021 or (not supplied and year == 2022):
        return
    if supplied and year != 2026:
        assert reasons["named"] > 0
    if year >= 2022:
        assert reasons["cdp"] > 0, reasons
