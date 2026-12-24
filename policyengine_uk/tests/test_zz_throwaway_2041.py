"""Throwaway look at households. Not for merging."""

import warnings

from policyengine_uk import Simulation

UC = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"


def run(people, year, units=None, reform=None, claim=None, **home):
    names = list(people)
    units = units or [names]
    home = {"country": "SCOTLAND", **home}
    return Simulation(
        situation={
            "people": {
                n: {k: {year: v} for k, v in p.items()} for n, p in people.items()
            },
            "benunits": {
                f"b{i}": {
                    "members": m,
                    **({"would_claim_uc": {year: claim}} if claim is not None else {}),
                }
                for i, m in enumerate(units)
            },
            "households": {
                "h": {"members": names, **{k: {year: v} for k, v in home.items()}}
            },
        },
        reform=reform,
    )


def show(rows):
    warnings.warn("\n" + "\n".join("FIG " + r for r in rows))


def vals(sim, variable, year):
    return [round(float(x), 2) for x in sim.calculate(variable, year)]


def test_example():
    out = []
    homes = {
        "SCOTLAND": ("SCOTLAND", "GLASGOW_CITY"),
        "ENGLAND": ("SOUTH_EAST", "MAIDSTONE"),
        "WALES": ("WALES", "CARDIFF"),
    }
    couple = {"is_claimant_or_partner": True}
    son = {
        "age": 40,
        "current_education": "NOT_IN_EDUCATION",
        "employment_income": 20_000,
        "weekly_hours": 35,
        "is_claimant_or_partner": True,
    }
    awards = {
        "amount": {"cdp_care": 1575.60},
        "category": {"has_transferred_to_cdp": True, "cdp_care_category": "LOWER"},
        "none": {},
    }
    for name, award in awards.items():
        for country, (region, authority) in homes.items():
            sim = run(
                {
                    "p": {"age": 70, **couple},
                    "q": {"age": 18, **couple, **award},
                    "son": son,
                },
                2026,
                units=[["p", "q"], ["son"]],
                claim=False,
                country=country,
                region=region,
                local_authority=authority,
                council_tax=2_000,
                tenure_type="OWNED_OUTRIGHT",
                savings=0,
            )
            out.append(
                f"CTR {name} {country}"
                f" {vals(sim, 'council_tax_reduction_applicant_has_non_dep_exemption', 2026)}"
                f" {vals(sim, 'council_tax_reduction_non_dep_deductions', 2026)}"
                f" CTR {vals(sim, 'council_tax_reduction', 2026)}"
            )
    lcw = {"uc_limited_capability_for_work": True}
    people = {
        "none": {"age": 25, **lcw},
        "adp_mob": {"age": 25, "adp_mobility_category": "STANDARD", **lcw},
        "cdp_low": {
            "age": 18,
            "has_transferred_to_cdp": True,
            "cdp_care_category": "LOWER",
            **lcw,
        },
        "adult_dla": {"age": 50, "dla_sc_category": "LOWER", **lcw},
        "padp": {"age": 70, "aa_category": "LOWER", **lcw},
    }
    sim = run(people, 2026, units=[[n] for n in people])
    out.append(
        f"EDU {list(people)} {vals(sim, 'uc_is_excepted_from_education_condition', 2026)}"
    )
    show(out)
