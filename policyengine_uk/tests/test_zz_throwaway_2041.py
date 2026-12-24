"""Throwaway look at households. Not for merging."""

import warnings

from policyengine_uk import Simulation

UC = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"


def run(people, year, units=None, reform=None, **home):
    names = list(people)
    units = units or [names]
    home = {"country": "SCOTLAND", **home}
    return Simulation(
        situation={
            "people": {
                n: {k: {year: v} for k, v in p.items()} for n, p in people.items()
            },
            "benunits": {f"b{i}": {"members": m} for i, m in enumerate(units)},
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


def test_cost_of_living():
    out = []
    adp = {"age": 35, "has_transferred_to_adp": True}
    cdp = {"age": 10, "has_transferred_to_cdp": True}
    cases = {
        "adp_dl": {"a": {**adp, "adp_daily_living_category": "STANDARD"}},
        "cdp_low_with_parent": {
            "p": {"age": 40},
            "c": {**cdp, "cdp_care_category": "LOWER"},
        },
        "cdp_mob": {"p": {"age": 40}, "c": {**cdp, "cdp_mobility_category": "LOWER"}},
        "not_transferred": {"a": {"age": 35, "adp_daily_living_category": "STANDARD"}},
        "adp_and_pip": {
            "a": {**adp, "adp_daily_living_category": "STANDARD", "pip": 100}
        },
        "zero_amount": {"a": {**adp, "adult_disability_payment": 0}},
        "one_penny": {"a": {**adp, "adult_disability_payment": 0.01}},
        "aa": {"a": {"age": 70, "aa_category": "LOWER"}},
        "adult_dla": {"a": {"age": 50, "dla_sc_category": "LOWER"}},
    }
    for name, people in cases.items():
        for country in ("SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND"):
            row = []
            for year in (2021, 2022, 2023, 2024):
                sim = run(people, year, country=country)
                row.append(
                    (
                        vals(sim, "cost_of_living_disability_payment", year),
                        vals(sim, "cost_of_living_support_payment", year)[0],
                    )
                )
            out.append(f"COL {name} {country} 2021-24 {row}")
    path = "gov.treasury.cost_of_living_support.disabled."
    people = cases["adp_dl"]
    for reform in (
        {path + "amount": {"2022": 200}},
        {path + "qualifying_benefits": {"2022": ["pip", "dla"]}},
    ):
        sim = run(people, 2022, reform=reform)
        out.append(
            f"COL reform {reform} {vals(sim, 'cost_of_living_disability_payment', 2022)}"
        )
    show(out)


def test_council_tax_reduction():
    out = []
    son = {
        "age": 40,
        "current_education": "NOT_IN_EDUCATION",
        "employment_income": 20_000,
        "weekly_hours": 35,
    }
    homes = {
        "SCOTLAND": ("SCOTLAND", "GLASGOW_CITY"),
        "ENGLAND": ("SOUTH_EAST", "MAIDSTONE"),
        "WALES": ("WALES", "CARDIFF"),
    }
    parents = {
        "hospital60": {"p": {"age": 60, UC: True}},
        "hospital70": {"p": {"age": 70, UC: True}},
        "cdp_partner_category": {
            "p": {"age": 70},
            "q": {
                "age": 18,
                "has_transferred_to_cdp": True,
                "cdp_care_category": "LOWER",
            },
        },
        "cdp_partner_amount": {
            "p": {"age": 70},
            "q": {"age": 18, "cdp_care": 1575.60},
        },
        "adp_amount": {"p": {"age": 70, "adp_daily_living": 3988.40}},
        "nothing": {"p": {"age": 70}},
    }
    for name, parent in parents.items():
        for country, (region, authority) in homes.items():
            sim = run(
                {**parent, "son": son},
                2026,
                units=[list(parent), ["son"]],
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
                f" uc_renter_exempt {vals(sim, 'uc_non_dep_deductions_renter_exempt', 2026)}"
            )
    show(out)


def test_education():
    out = []
    lcw = {"uc_limited_capability_for_work": True}
    people = {
        "adp_mob": {"age": 25, "adp_mobility_category": "STANDARD", **lcw},
        "cdp_low": {
            "age": 18,
            "has_transferred_to_cdp": True,
            "cdp_care_category": "LOWER",
            **lcw,
        },
        "none": {"age": 25, **lcw},
        "adp_without_lcw": {
            "age": 25,
            "adp_mobility_category": "STANDARD",
            "uc_limited_capability_for_work": False,
        },
        "adult_dla_amount": {"age": 50, "dla": 1500, **lcw},
        "padp_amount": {"age": 70, "attendance_allowance": 3000, **lcw},
        "adp_zero": {"age": 25, "adult_disability_payment": 0, **lcw},
    }
    for country in ("SCOTLAND", "ENGLAND"):
        for together in (True, False):
            groups = [people] if together else [{n: p} for n, p in people.items()]
            row = []
            for group in groups:
                sim = run(group, 2026, units=[[n] for n in group], country=country)
                row += vals(sim, "uc_is_excepted_from_education_condition", 2026)
            out.append(f"EDU {country} together={together} {list(people)} {row}")
    show(out)


def test_bedrooms():
    out = []
    share = {"cannot_reasonably_share_bedroom_due_to_disability": True}
    for name, award in {
        "daily_living": {"adp_daily_living_category": "STANDARD"},
        "mobility": {"adp_mobility_category": "STANDARD"},
    }.items():
        sim = run(
            {"a": {"age": 40, **award, **share}, "b": {"age": 40}},
            2026,
            tenure_type="RENT_PRIVATELY",
        )
        out.append(
            f"BED couple {name} allowed {vals(sim, 'LHA_allowed_bedrooms', 2026)}"
            f" adp {vals(sim, 'adult_disability_payment', 2026)}"
        )
    for year in (2021, 2022):
        child = {
            "age": 10,
            "has_transferred_to_cdp": True,
            "cdp_care_category": "MIDDLE",
            "has_non_resident_overnight_carer": True,
            **share,
        }
        sim = run({"p": {"age": 40}, "c": child}, year)
        out.append(
            f"BED child {year} cdp_care {vals(sim, 'cdp_care', year)}"
            f" own room {vals(sim, 'is_child_who_cannot_share_bedroom', year)}"
            f" overnight {vals(sim, 'meets_lha_overnight_care_condition', year)}"
            f" carer {vals(sim, 'is_severely_disabled_for_carers_allowance', year)}"
        )
    base = {
        "age": 30,
        "has_non_resident_overnight_carer": True,
        "is_uc_single_or_joint_claimant": True,
    }
    for name, award in {
        "dla": {"dla": 3988.40},
        "dla_sc": {"dla_sc": 3988.40},
        "MIDDLE": {"dla_sc_category": "MIDDLE"},
        "HIGHER": {"dla_sc_category": "HIGHER"},
        "LOWER": {"dla_sc_category": "LOWER"},
        "aa amount": {"attendance_allowance": 3000},
        "aa category": {"aa_category": "LOWER"},
        "adp part year": {"adp_daily_living": 1994.20},
        "cdp half year": {
            "age": 15,
            "cdp_care": 1994.20,
            "cdp_care_category": "MIDDLE",
        },
        "adp enhanced half year": {
            "adp_daily_living": 2979.60,
            "adp_daily_living_category": "ENHANCED",
        },
    }.items():
        sim = run({"a": {**base, **award}}, 2026)
        out.append(
            f"BED {name}"
            f" overnight {vals(sim, 'meets_lha_overnight_care_condition', 2026)}"
            f" shared {vals(sim, 'is_lha_shared_accommodation_rate_specified_renter', 2026)}"
            f" enhanced {vals(sim, 'has_enhanced_adp_daily_living_award', 2026)}"
            f" uc non-dep {vals(sim, 'uc_non_dep_deduction_exempt', 2026)}"
            f" pc sda {vals(sim, 'receives_severe_disability_addition_qualifying_benefit', 2026)}"
        )
    show(out)
