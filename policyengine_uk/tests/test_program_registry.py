"""Keep the public program registry linked to real model objects."""

import pytest
import yaml
from hypothesis import given, settings, strategies as st
from policyengine_core.parameters import ParameterNode

from policyengine_uk import CountryTaxBenefitSystem

PROGRAMS = yaml.safe_load(CountryTaxBenefitSystem.modelled_policies.read_text())[
    "programs"
]


@pytest.fixture(scope="module")
def tax_benefit_system():
    return CountryTaxBenefitSystem()


@pytest.mark.parametrize(
    "program", [p for p in PROGRAMS if "variable" in p], ids=lambda p: p["id"]
)
def test_program_variables_exist(program, tax_benefit_system):
    assert program["variable"] in tax_benefit_system.variables, (
        f"{program['id']} references unknown variable {program['variable']!r}"
    )


@pytest.mark.parametrize(
    "program", [p for p in PROGRAMS if "parameter_prefix" in p], ids=lambda p: p["id"]
)
def test_program_parameter_prefixes_exist(program, tax_benefit_system):
    prefix = program["parameter_prefix"]
    assert isinstance(tax_benefit_system.parameters.get_child(prefix), ParameterNode), (
        f"{program['id']} parameter prefix {prefix!r} does not name a parameter node"
    )


def test_maternity_allowance_does_not_advertise_unrelated_parameters():
    """Reported Maternity Allowance has no policy parameter subtree (#2116)."""
    program = next(p for p in PROGRAMS if p["id"] == "maternity_allowance")
    assert "parameter_prefix" not in program


def test_benefit_cap_does_not_advertise_unrelated_parameters(tax_benefit_system):
    """The advertised Benefit Cap subtree excludes other DWP programs (#2116)."""
    program = next(p for p in PROGRAMS if p["id"] == "benefit_cap")
    advertised = tax_benefit_system.parameters.get_child(program["parameter_prefix"])
    benefit_cap = tax_benefit_system.parameters.gov.dwp.benefit_cap

    assert "universal_credit" not in advertised.children
    assert "JSA" not in advertised.children
    assert advertised.get_child("single.in_london") is benefit_cap.single.in_london
    assert (
        advertised.get_child("non_single.outside_london")
        is benefit_cap.non_single.outside_london
    )


@pytest.mark.parametrize(
    "program_id, field, expected",
    [
        ("scottish_income_tax", "agency", "HMRC"),
        ("tax_credits", "agency", "HMRC"),
        ("energy_price_guarantee", "agency", "DESNZ"),
        ("council_tax", "coverage", "Great Britain"),
        ("council_tax_reduction", "coverage", "Great Britain"),
        (
            "winter_fuel_payment",
            "coverage",
            "England, Wales and Northern Ireland",
        ),
    ],
    ids=lambda value: value,
)
def test_program_agency_and_coverage(program_id, field, expected):
    """The registry identifies the administering body and nations (#2696)."""
    programs = [p for p in PROGRAMS if p["id"] == program_id]
    assert len(programs) == 1
    assert programs[0][field] == expected


@pytest.mark.parametrize(
    "program_id, date",
    [
        ("tax_credits", "5 April 2025"),
        ("winter_fuel_payment", "from winter 2024-25"),
    ],
    ids=lambda value: value,
)
def test_program_notes_state_when_the_scheme_changed(program_id, date):
    """The notes keep each programme's sourced end or replacement date (#2696)."""
    programs = [p for p in PROGRAMS if p["id"] == program_id]
    assert len(programs) == 1
    assert date in programs[0]["notes"]


def test_revoked_isa_cash_interest_charge_has_no_verified_start_year():
    program = next(p for p in PROGRAMS if p["id"] == "isa_cash_interest_charge")
    assert program["verified_start_year"] is None


def test_universal_childcare_advertises_partial_valuation_coverage():
    program = next(p for p in PROGRAMS if p["id"] == "universal_childcare_entitlement")
    assert program["status"] == "partial"
    assert "snapshot-age eligibility" in program["notes"]


def test_targeted_childcare_advertises_partial_coverage_and_2024_funding_start():
    from policyengine_uk.programs import load_registry

    programs = {row["id"]: row for row in load_registry()["programs"]}
    row = programs["targeted_childcare_entitlement"]
    assert row["status"] == "partial"
    assert (row["verified_start_year"], row["verified_end_year"]) == (2024, 2025)


@pytest.mark.parametrize(
    "program_id, qualifications",
    [
        (
            "household_energy_payment",
            (
                "sole or main residence",
                "eligible exemption",
                "band E homes assessed at D",
            ),
        ),
        ("childcare_grant", ("coverage rate", "SLC splits the award")),
        ("income_support", ("reported continuing award", "two-week run-on saving")),
        ("jsa", ("annual switch", "two-week run-on saving")),
    ],
    ids=[
        "household-energy-payment",
        "childcare-grant",
        "income-support",
        "jsa",
    ],
)
def test_program_notes_describe_model_approximations(program_id, qualifications):
    program = next(p for p in PROGRAMS if p["id"] == program_id)
    for qualification in qualifications:
        assert qualification in program["notes"]


@settings(max_examples=len(PROGRAMS), database=None, derandomize=True)
@given(program_id=st.sampled_from(tuple(p["id"] for p in PROGRAMS)))
def test_program_metadata_survives_loading(tax_benefit_system, program_id):
    """Core exposes every program's agency and coverage strings unchanged."""
    registry_program = next(p for p in PROGRAMS if p["id"] == program_id)
    loaded_programs = [
        p
        for p in tax_benefit_system.modelled_policies["programs"]
        if p["id"] == program_id
    ]
    assert len(loaded_programs) == 1
    for field in ("agency", "coverage"):
        value = loaded_programs[0][field]
        assert isinstance(value, str)
        assert value
        assert value == registry_program[field]
