import numpy as np
import pytest

from policyengine_uk import Simulation

FLAG = "council_tax_reduction_applicant_has_non_dep_exemption"
HOSP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
SMI = {"council_tax_liability_disregard_category": "SEVERELY_MENTALLY_IMPAIRED"}
CARER = {"has_other_council_tax_discount_disregard": True}


def home(year, country, area, people, units, ct=2000, reform=None, extra=None):
    P = {n: {k: {year: v} for k, v in d.items()} for n, d in people.items()}
    B = {u: {"members": m, "would_claim_uc": {year: False}, **({k: {year: v} for k, v in (extra or {}).get(u, {}).items()})}
         for u, m in units.items()}
    s = Simulation(situation={"people": P, "benunits": B, "households": {"h": {
        "members": list(P), "country": {year: country}, "local_authority": {year: area}, "council_tax": {year: ct}}}},
        **({"reform": reform} if reform else {}))
    return (float(s.calculate("council_tax_reduction", year)[0]),
            [bool(x) for x in s.calculate(FLAG, year)])


W = ("WALES", "CARDIFF")
S = ("SCOTLAND", "CITY_OF_EDINBURGH")
L = ("ENGLAND", "LEEDS")
K = ("ENGLAND", "KINGSTON_UPON_THAMES")
N = ("ENGLAND", "NEWHAM")
MER = ("ENGLAND", "MERTON")


def cases():
    app = lambda age, **k: {"age": age, "is_claimant_or_partner": True, **k}
    two = {"one": ["a"], "two": ["n"]}
    out = []

    def add(name, *a, **k):
        v, f = home(*a, **k)
        out.append(f"{name}: {v:.2f} {''.join('Y' if x else 'n' for x in f)}")

    for label, area, age, award in (("Wales70 ADP", W, 70, "adp_daily_living"), ("Wales40 ADP", W, 40, "adp_daily_living"),
                                    ("Leeds70 CDP", L, 70, "cdp_care"), ("Kingston40 ADP", K, 40, "adp_daily_living"),
                                    ("Newham40 ADP", N, 40, "adp_daily_living"), ("Merton40 CDP", MER, 40, "cdp_care"),
                                    ("Westminster40 ADP", ("ENGLAND", "WESTMINSTER"), 40, "adp_daily_living"),
                                    ("Leeds70 none", L, 70, None), ("Scotland70 none", S, 70, None)):
        for son, kw in (("plain", {}), ("SMI", SMI), ("carer", CARER)):
            aw = {award: 4000} if award else {}
            add(f"{label} son {son}", 2026, *area, {"a": app(age, **aw), "n": {"age": 40, **kw}}, two)
    # who holds the award
    for holder in ("a", "p", "n"):
        for area in (W, S, L, K):
            ppl = {"a": app(70 if area != K else 50), "p": app(68 if area != K else 48), "n": {"age": 40}}
            ppl[holder]["adp_daily_living"] = 4000
            add(f"{area[1]} ADP held by {holder}", 2026, *area, ppl, {"one": ["a", "p"], "two": ["n"]})
    # every rate, by category (Scotland and a contradictory England entry)
    for area in (S, L, W):
        for cat in ("STANDARD", "ENHANCED"):
            add(f"{area[1]} ADP cat {cat}", 2026, *area, {"a": app(45 if area != L else 70, adp_daily_living_category=cat, has_transferred_to_adp=True), "n": {"age": 40}}, two)
        for cat in ("LOWER", "MIDDLE", "HIGHER"):
            add(f"{area[1]} CDP cat {cat}", 2026, *area, {"a": app(70), "p": app(18, cdp_care_category=cat, has_transferred_to_cdp=True), "n": {"age": 40}}, {"one": ["a", "p"], "two": ["n"]})
    # hospital
    for area in (W, S, L, K):
        add(f"{area[1]} hospital flag", 2026, *area, {"a": app(70 if area != K else 50, adp_daily_living=0, **{HOSP: True}), "n": {"age": 40}}, two)
    # England pension age by year
    for year in (2021, 2022, 2023):
        add(f"Leeds70 ADP {year}", year, *L, {"a": app(70, adp_daily_living=4000), "n": {"age": 40}}, two)
        add(f"Scotland70 ADP {year}", year, *S, {"a": app(70, adp_daily_living=100), "n": {"age": 40}}, two)
    # mixed-age couple, two claiming families, ADP and CDP with PIP
    add("Leeds 70+40 ADP", 2026, *L, {"a": app(70, adp_daily_living=4000), "p": app(40), "n": {"age": 40}}, {"one": ["a", "p"], "two": ["n"]})
    share = {"two": {"liable_for_share_of_household_rent": True}}
    for h in ("a", "b"):
        ppl = {"a": app(70), "b": app(69), "n": {"age": 40}}
        ppl[h]["adp_daily_living"] = 4000
        for area in (W, S):
            add(f"{area[1]} two claims ADP {h}", 2026, *area, ppl, {"one": ["a"], "two": ["b"], "three": ["n"]}, extra=share)
    add("Wales ADP+PIP", 2026, *W, {"a": app(70, adp_daily_living=2000, pip_dl=2000), "n": {"age": 40}}, two)
    # reforms of the start dates
    path = "gov.social_security_scotland.{}_disability_payment.in_effect"
    for name, kind, year, on in (("adult", "adp_daily_living", 2020, True), ("child", "cdp_care", 2019, True), ("adult", "adp_daily_living", 2026, False)):
        add(f"reform {name} {year} {on}", year, *S, {"a": app(70, **{kind: 4000}), "n": {"age": 40}}, two,
            reform={path.format(name): {f"{year - 2}-01-01.2035-12-31": on}})
    return out


def test_cases():
    out = cases()
    pytest.fail("\n".join(" | ".join(out[i:i + 5]) for i in range(0, len(out), 5)))
