from pathlib import Path

import pytest
import yaml

from policyengine_uk import Simulation


HB_CASES = (
    Path(__file__).parent / "policy/baseline/finance/benefit/family/housing_benefit"
)


def situation(people, *, year=2025, benunit=None, household=None):
    def dated(inputs):
        return {name: {year: value} for name, value in inputs.items()}

    return Simulation(
        situation={
            "people": {name: dated(inputs) for name, inputs in people.items()},
            "benunits": {"claim": {"members": list(people), **dated(benunit or {})}},
            "households": {"home": {"members": list(people), **dated(household or {})}},
        }
    )


def amount(sim, name, year):
    return float(sim.calculate(name, year)[0])


@pytest.mark.parametrize("pension_age, weekly", [(False, 84.45), (True, 84.85)])
def test_ni_band_at_2022_snapshot(pension_age, weekly):
    sim = situation(
        {
            "tenant": {
                "age": 75 if pension_age else 55,
                "is_claimant_or_partner": True,
            },
            "son": {
                "age": 25,
                "is_claimant_or_partner": False,
                "weekly_hours": 30,
                "housing_benefit_non_dep_gross_income": 300 * 52,
                "housing_benefit_individual_non_dep_deduction_eligible": True,
            },
        },
        year=2022,
        benunit={
            "housing_benefit_eligible": True,
            "housing_benefit_pension_age_regulations_apply": pension_age,
            "housing_benefit_applicable_income": 0,
            "housing_benefit_applicable_amount": 0,
            "housing_benefit_non_dep_deductions_claimant_exempt": False,
            "benunit_rent": 6000,
            "LHA_eligible": False,
            "universal_credit": 0,
        },
        household={"region": "NORTHERN_IRELAND", "rent": 6000},
    )
    assert amount(sim, "housing_benefit_non_dep_deductions", 2022) == pytest.approx(
        weekly * 52, abs=0.01
    )
    assert amount(sim, "housing_benefit_entitlement", 2022) == pytest.approx(
        6000 - weekly * 52, abs=0.01
    )


def test_supplied_zero_premiums():
    sim = situation(
        {"claimant": {"age": 40, "housing_benefit_esa_support_qualifies": True}},
        year=2023,
        benunit={
            "housing_benefit_pension_age_regulations_apply": False,
            "working_age_benefits_premiums": 0,
            "disability_premium": 2072.20,
            "enhanced_disability_premium": 0,
        },
    )
    assert amount(sim, "benefits_premiums", 2023) == 0


def test_assessment_phase_lcw_excludes_ordinary_premium():
    sim = situation(
        {"claimant": {"age": 40, "esa_has_limited_capability_for_work": True}},
        year=2024,
        benunit={"disability_premium": 42.50 * 52},
    )
    assert amount(sim, "housing_benefit_disability_premium", 2024) == 0


@pytest.mark.parametrize("weeks, weekly", [(52, 20.85), (53, 0)])
def test_lcwra_decision_and_inpatient_boundary(weeks, weekly):
    sim = situation(
        {
            "claimant": {
                "age": 40,
                "esa_has_limited_capability_for_work_related_activity": True,
                "housing_benefit_qualifying_inpatient_weeks": weeks,
            }
        },
        year=2024,
        benunit={"enhanced_disability_premium": 0},
    )
    assert amount(sim, "housing_benefit_enhanced_disability_premium", 2024) == (
        pytest.approx(weekly * 52, abs=0.01)
    )
    assert amount(sim, "housing_benefit_esa_component", 2024) == 0


def mixed_age_worker(**worker_facts):
    return {
        "older": {"age": 75, "is_claimant_or_partner": True},
        "worker": {
            "age": 60,
            "is_claimant_or_partner": True,
            "weekly_hours": 16,
            **worker_facts,
        },
    }


def test_pension_age_hb_lcw_before_assessment_phase_ends():
    sim = situation(
        mixed_age_worker(
            housing_benefit_esa_work_related_activity_group=True,
            esa_has_limited_capability_for_work=True,
        ),
        benunit={
            "housing_benefit_eligible": True,
            "has_mixed_age_couple_pension_credit_saving": True,
            "housing_benefit_on_passporting_benefit": False,
            "housing_benefit_net_earnings": 100 * 52,
            "universal_credit": 0,
        },
    )
    assert amount(sim, "housing_benefit_pension_age_regulations_apply", 2025) == 1
    assert amount(sim, "housing_benefit_special_earnings_disregard", 2025) == 520
    assert amount(sim, "housing_benefit_applicable_income_disregard", 2025) == 520


@pytest.mark.parametrize("region", ["LONDON", "WALES", "SCOTLAND"])
def test_pensioner_ctr_main_phase_esa_standard_and_additional_disregards(region):
    sim = situation(
        mixed_age_worker(
            esa_in_receipt_of_main_phase=True,
        ),
        benunit={
            "council_tax_reduction_pensioner": True,
            "council_tax_reduction_head_applies_alone": False,
            "council_tax_reduction_net_earnings": 100 * 52,
        },
        household={"region": region},
    )
    assert amount(
        sim, "council_tax_reduction_pensioner_earnings_disregard", 2025
    ) == pytest.approx(1929.20, abs=0.01)


def test_working_age_wma_and_statutory_war_pension_cap():
    sim = situation(
        {
            "claimant": {
                "age": 45,
                "housing_benefit_widowed_mothers_allowance": 1040,
                "afcs": 1040,
            }
        },
        year=2021,
        household={"region": "LONDON"},
        benunit={
            "housing_benefit_pension_age_regulations_apply": False,
            "housing_benefit_on_passporting_benefit": False,
            "housing_benefit_statutory_war_pension_disregard_applies": True,
        },
    )
    assert amount(sim, "housing_benefit_applicable_income", 2021) == 1040


def test_single_carer_supplied_net_earnings():
    sim = situation(
        {"carer": {"age": 40, "carers_allowance": 1000}},
        benunit={"housing_benefit_net_earnings": 2080},
    )
    assert amount(sim, "housing_benefit_special_earnings_disregard", 2025) == 1040


def test_recent_carer_with_continuing_premium():
    sim = situation(
        {
            "carer": {
                "age": 40,
                "employment_income": 2080,
                "housing_benefit_carer_benefit_received_in_preceding_eight_weeks": True,
            }
        },
        benunit={"carer_premium": 1000},
    )
    assert amount(sim, "housing_benefit_special_earnings_disregard", 2025) == 1040


@pytest.mark.parametrize("qualifying, expected", [(False, 832), (True, 1040)])
def test_carer_partner_qualifying_job_limit(qualifying, expected):
    sim = situation(
        {
            "carer": {"age": 40, "carers_allowance": 1000, "employment_income": 6 * 52},
            "partner": {
                "age": 40,
                "employment_income": 40 * 52,
                "housing_benefit_net_earnings_from_qualifying_occupation": 40 * 52
                if qualifying
                else 0,
            },
        },
    )
    assert amount(sim, "housing_benefit_special_earnings_disregard", 2025) == expected


def test_unshown_non_dependant_example_delta():
    case = yaml.safe_load(
        (
            HB_CASES / "non_dep_deduction/housing_benefit_non_dep_income_evidence.yaml"
        ).read_text()
    )[0]
    person = {
        k: (100 * 52 if k == "housing_benefit_non_dep_gross_income" else v)
        for k, v in case["input"].items()
        if k != "universal_credit"
    }
    benunit = (
        {"universal_credit": case["input"]["universal_credit"]}
        if ("universal_credit" in case["input"])
        else {}
    )
    sim = situation({"worker": person}, benunit=benunit)
    unshown = amount(sim, "household_benefits_individual_non_dep_deduction", 2025)
    person["housing_benefit_non_dep_income_is_shown"] = True
    sim = situation({"worker": person}, benunit=benunit)
    shown = amount(sim, "household_benefits_individual_non_dep_deduction", 2025)
    assert unshown - shown == pytest.approx(5564, abs=0.01)


@pytest.mark.parametrize("weekly, allowance", [(True, 59.20), (False, 61.05)])
def test_2022_rent_date_selects_personal_allowance(weekly, allowance):
    sim = situation(
        {"tenant": {"age": 22}},
        year=2022,
        benunit={
            "housing_benefit_eligible": True,
            "housing_benefit_pension_age_regulations_apply": False,
            "housing_benefit_rate_date": 20220402,
            "housing_benefit_rent_payable_weekly_or_multiple": weekly,
            "benefits_premiums": 0,
        },
    )
    assert amount(sim, "housing_benefit_applicable_amount", 2022) == pytest.approx(
        allowance * 52, abs=0.01
    )


@pytest.mark.parametrize("weekly, deduction", [(True, 44.40), (False, 45.15)])
def test_2025_rent_date_selects_deduction(weekly, deduction):
    sim = situation(
        {
            "tenant": {"age": 55, "is_claimant_or_partner": True},
            "worker": {
                "age": 25,
                "is_claimant_or_partner": False,
                "weekly_hours": 16,
                "housing_benefit_non_dep_gross_income": 183 * 52,
                "housing_benefit_individual_non_dep_deduction_eligible": True,
            },
        },
        benunit={
            "housing_benefit_rate_date": 20250406,
            "housing_benefit_rent_payable_weekly_or_multiple": weekly,
            "housing_benefit_non_dep_deductions_claimant_exempt": False,
            "universal_credit": 0,
        },
        household={"rent": 6000},
    )
    assert amount(sim, "housing_benefit_non_dep_deductions", 2025) == (
        pytest.approx(deduction * 52, abs=0.01)
    )


@pytest.mark.parametrize(
    "fixture",
    ["housing_benefit_esa_component", "housing_benefit_esa_main_phase_from_component"],
)
def test_esa_headline_examples_distinguish_premium_override(fixture):
    cases = yaml.safe_load((HB_CASES / f"{fixture}.yaml").read_text())
    assert "premiums held fixed" in cases[0]["name"]
    assert any(
        "benefits_premiums" not in case["input"]
        and case["input"].get("age") == cases[0]["input"]["age"]
        and case["period"] == cases[0]["period"]
        and "housing_benefit_applicable_amount" in case["output"]
        for case in cases[1:]
    )


def test_explicit_claimant_can_differ_from_reported_recipient():
    sim = situation(
        {
            "reporter": {
                "age": 45,
                "housing_benefit_reported": 500,
                "is_claimant_or_partner": True,
                "housing_benefit_esa_support_qualifies": True,
            },
            "claimant": {
                "age": 40,
                "is_housing_benefit_claimant": True,
                "is_claimant_or_partner": True,
                "housing_benefit_esa_saved_activity_qualifies": True,
            },
        },
        benunit={"housing_benefit_pension_age_regulations_apply": False},
    )
    assert amount(sim, "housing_benefit_esa_component", 2025) == pytest.approx(
        1900.60, abs=0.01
    )


@pytest.mark.parametrize("day, weekly", [(20230326, 84.45), (20230327, 84.85)])
def test_ni_working_age_march_correction(day, weekly):
    sim = situation(
        {
            "tenant": {"age": 55, "is_claimant_or_partner": True},
            "son": {
                "age": 25,
                "is_claimant_or_partner": False,
                "weekly_hours": 30,
                "housing_benefit_non_dep_gross_income": 300 * 52,
                "housing_benefit_individual_non_dep_deduction_eligible": True,
            },
        },
        year=2023,
        benunit={
            "housing_benefit_pension_age_regulations_apply": False,
            "housing_benefit_rate_date": day,
            "housing_benefit_rent_payable_weekly_or_multiple": True,
            "housing_benefit_non_dep_deductions_claimant_exempt": False,
            "universal_credit": 0,
        },
        household={"region": "NORTHERN_IRELAND", "rent": 6000},
    )
    assert amount(sim, "housing_benefit_non_dep_deductions", 2023) == pytest.approx(
        weekly * 52, abs=0.01
    )


def test_ni_joint_occupiers_select_their_own_scheme_before_apportionment():
    year = 2022
    sim = Simulation(
        situation={
            "people": {
                "working_age": {"age": {year: 55}, "is_household_head": {year: True}},
                "pension_age": {"age": {year: 75}},
                "son": {
                    "age": {year: 25},
                    "weekly_hours": {year: 30},
                    "housing_benefit_non_dep_gross_income": {year: 300 * 52},
                    "housing_benefit_individual_non_dep_deduction_eligible": {
                        year: True
                    },
                },
            },
            "benunits": {
                person: {
                    "members": [person],
                    "share_of_household_rent": {year: share},
                    "housing_benefit_pension_age_regulations_apply": {
                        year: pension_age
                    },
                    "housing_benefit_non_dep_deductions_claimant_exempt": {year: False},
                    "universal_credit": {year: 0},
                }
                for person, share, pension_age in [
                    ("working_age", 0.5, False),
                    ("pension_age", 0.5, True),
                    ("son", 0, False),
                ]
            },
            "households": {
                "home": {
                    "members": ["working_age", "pension_age", "son"],
                    "region": {year: "NORTHERN_IRELAND"},
                    "rent": {year: 6000},
                }
            },
        }
    )
    assert sim.calculate("housing_benefit_non_dep_deductions", year).tolist() == (
        pytest.approx([84.45 * 26, 84.85 * 26, 0], abs=0.01)
    )


@pytest.mark.parametrize("partner_weeks, weekly", [(52, 29.75), (53, 0)])
def test_enhanced_premium_ends_when_both_partners_exceed_52_weeks(
    partner_weeks, weekly
):
    sim = situation(
        {
            "claimant": {
                "age": 40,
                "housing_benefit_reported": 500,
                "housing_benefit_esa_support_qualifies": True,
                "housing_benefit_qualifying_inpatient_weeks": 53,
            },
            "partner": {
                "age": 41,
                "housing_benefit_qualifying_inpatient_weeks": partner_weeks,
            },
        },
        year=2024,
        benunit={"enhanced_disability_premium": 0},
    )
    assert amount(sim, "housing_benefit_enhanced_disability_premium", 2024) == (
        pytest.approx(weekly * 52, abs=0.01)
    )


@pytest.mark.parametrize(
    "region, pension_age", [("LONDON", True), ("NORTHERN_IRELAND", False)]
)
def test_other_schemes_keep_separate_wma_and_war_pension_treatment(region, pension_age):
    sim = situation(
        {
            "claimant": {
                "age": 70 if pension_age else 45,
                "housing_benefit_widowed_mothers_allowance": 1040,
                "afcs": 1040,
                "state_pension": 0,
            }
        },
        year=2021,
        household={"region": region},
        benunit={
            "housing_benefit_pension_age_regulations_apply": pension_age,
            "housing_benefit_on_passporting_benefit": False,
            "in_receipt_of_guarantee_credit": False,
            "in_receipt_of_savings_credit_only": False,
            "housing_benefit_statutory_war_pension_disregard_applies": True,
        },
    )
    assert amount(sim, "housing_benefit_applicable_income", 2021) == 260


@pytest.mark.parametrize("day, weekly", [(20210401, 177.10), (20210405, 177.10)])
def test_lower_pension_cohort_starts_on_april_first_for_weekly_rent(day, weekly):
    sim = situation(
        {"claimant": {"age": 66}},
        year=2021,
        benunit={
            "housing_benefit_eligible": True,
            "housing_benefit_pension_age_regulations_apply": True,
            "housing_benefit_attained_pension_age_before_cutoff": False,
            "housing_benefit_rate_date": day,
            "housing_benefit_rent_payable_weekly_or_multiple": True,
            "benefits_premiums": 0,
        },
    )
    assert amount(sim, "housing_benefit_applicable_amount", 2021) == pytest.approx(
        weekly * 52, abs=0.01
    )


@pytest.mark.parametrize(
    "region, disregard",
    [("LONDON", 1929.20), ("WALES", 1929.20), ("SCOTLAND", 520)],
)
def test_pensioner_ctr_new_style_regulation_7_exception(region, disregard):
    sim = situation(
        mixed_age_worker(
            esa_has_limited_capability_for_work_related_activity=True,
            esa_new_style_assessment_phase_exception_applies=True,
        ),
        benunit={
            "council_tax_reduction_pensioner": True,
            "council_tax_reduction_head_applies_alone": False,
            "council_tax_reduction_net_earnings": 5200,
        },
        household={"region": region},
    )
    assert amount(
        sim, "council_tax_reduction_pensioner_earnings_disregard", 2025
    ) == pytest.approx(disregard, abs=0.01)
