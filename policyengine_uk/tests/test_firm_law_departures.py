"""Law checks where the model departs from the law.

The cases are in ``fixtures/firm_law_departures.yaml``. Every output listed in
a case's ``departs`` runs as a strict expected failure. The case's other
outputs run as an ordinary test. When a fix makes a departing output match the
law, its test passes unexpectedly and turns red: move the case to
``law_checks/`` then.
"""

from functools import lru_cache
from pathlib import Path

import pytest
import yaml

from policyengine_core.simulations import SimulationBuilder
from policyengine_core.tools.test_runner import assert_near
from policyengine_uk import CountryTaxBenefitSystem

FIXTURE = Path(__file__).parent / "fixtures" / "firm_law_departures.yaml"
CASES = yaml.safe_load(FIXTURE.read_text())
DEFAULT_MARGIN = 0.001

# Why the model differs, by finding. The text is the xfail reason, which
# .github/test_outcome_allowlist.toml matches.
FINDINGS = {
    "F1": (
        "F1: the Patent Box rate test reads profits before the deduction "
        "(HMRC CIRD201020), not after it (CTA 2010 s.357A(3))"
    ),
    "F2": (
        "F2: 2022-23 employer NI uses 15.05% for the whole year, as in "
        "household NI (issue #1807)"
    ),
    "F3": (
        "F3: the apprenticeship levy pay bill adds the minimum wage top-up "
        "(FA 2016 s.100(2) counts pay actually paid)"
    ),
    "F6": (
        "F6: the voluntary VAT registration flag is honoured with no taxable "
        "supplies (VATA 1994 Sch 1 para 9)"
    ),
    "F9": (
        "F9: cultural reliefs before 2025-26 and the expenditure credits "
        "before 2027-28 are not modelled"
    ),
    "CA-FYA": (
        "CA-FYA: a first-year allowance is always claimed, where CAA 2001 "
        "s.52(4) lets the firm forgo it"
    ),
    "CA-AIA": (
        "CA-AIA: the annual investment allowance follows a fixed order, not "
        "the year's best claim (CAA 2001 s.51A(7))"
    ),
    "NI-TERM": (
        "NI-TERM: the termination award threshold is netted across "
        "recipients, not applied per employee (ITEPA 2003 s.403)"
    ),
    "NI-OFFPAYROLL": (
        "NI-OFFPAYROLL: the off-payroll secondary threshold is netted across "
        "workers, not applied per worker"
    ),
    "NI-AE": (
        "NI-AE: with no pay split the auto-enrolment earnings trigger is not "
        "applied (Pensions Act 2008 s.3)"
    ),
    "FP-MIXED": (
        "FP-MIXED: special tax site relief is worked out on average pay, so "
        "mixed pay is over-relieved"
    ),
    "FP-MONTHLY": (
        "FP-MONTHLY: part-year site relief prorates the annual thresholds, where "
        "the law uses whole-pound monthly ones (NICA 2022 s.8(1))"
    ),
    "FP-ANNUAL": (
        "FP-ANNUAL: a mid-year starter gets the full annual secondary "
        "threshold, as employer NI is worked out on the year"
    ),
    "RATES-EMPTY": (
        "RATES-EMPTY: the empty property exemption is counted in months, not "
        "days (SI 2008/386 reg 4)"
    ),
    "RATES-WALES-RHL": (
        "RATES-WALES-RHL: Welsh retail, leisure and hospitality rates relief "
        "before 2025-26 is not modelled"
    ),
    "VAT-FRS": (
        "VAT-FRS: a flat rate member leaves the scheme in the year its income "
        "passes the limit, not at the end of that VAT period (SI 1995/2518 "
        "regs 55M, 55Q)"
    ),
}


@lru_cache(maxsize=None)
def system():
    return CountryTaxBenefitSystem()


def margin(case, variable, expected):
    """The law checks' margin rule (see test_firm_law_check_margins.py)."""
    definition = system().variables[variable]
    if definition.value_type is bool or definition.unit == "/1":
        return DEFAULT_MARGIN
    case_margin = case.get("absolute_error_margin", DEFAULT_MARGIN)
    values = expected if isinstance(expected, list) else [expected]
    if any(
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 < abs(value) <= case_margin
        for value in values
    ):
        return 0.01
    return case_margin


@lru_cache(maxsize=None)
def simulation(case_id):
    case = BY_ID[case_id]
    builder = SimulationBuilder()
    builder.set_default_period(case["period"])
    return builder.build_from_dict(
        system(), yaml.safe_load(yaml.safe_dump(case["input"]))
    )


@pytest.fixture(scope="module", autouse=True)
def release_caches():
    """Drop the cached system and simulations when the module's tests end."""
    yield
    simulation.cache_clear()
    system.cache_clear()


def check(case, variable):
    expected = case["output"][variable]
    assert_near(
        simulation(case["id"]).calculate(variable, case["period"]),
        expected,
        absolute_error_margin=margin(case, variable, expected),
        message=f"{case['id']} {variable}@{case['period']}: ",
    )


BY_ID = {case["id"]: case for case in CASES}

DEPARTING = [
    pytest.param(
        case["id"],
        variable,
        id=f"{case['id']}-{variable}",
        marks=pytest.mark.xfail(
            reason=FINDINGS[case["finding"]], raises=AssertionError, strict=True
        ),
    )
    for case in CASES
    for variable in case["departs"]
]

AGREEING = [
    pytest.param(case["id"], id=case["id"])
    for case in CASES
    if set(case["output"]) - set(case["departs"])
]


def test_cases_are_well_formed():
    ids = [case["id"] for case in CASES]
    assert len(ids) == len(set(ids))
    for case in CASES:
        assert case["finding"] in FINDINGS, case["id"]
        assert case["id"].startswith(case["finding"] + "-"), case["id"]
        assert case["departs"], case["id"]
        assert set(case["departs"]) <= set(case["output"]), case["id"]


@pytest.mark.parametrize("case_id, variable", DEPARTING)
def test_departing_output(case_id, variable):
    check(BY_ID[case_id], variable)


@pytest.mark.parametrize("case_id", AGREEING)
def test_other_outputs_follow_the_law(case_id):
    case = BY_ID[case_id]
    for variable in case["output"]:
        if variable not in case["departs"]:
            check(case, variable)
