import pytest

from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.is_uc_non_dependant_of_household_head import (
    is_uc_non_dependant_of_household_head,
)
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_individual_non_dep_deduction import (
    uc_individual_non_dep_deduction,
)
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dep_deduction_exempt import (
    uc_non_dep_deduction_exempt,
)
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dep_deductions_renter_exempt import (
    uc_non_dep_deductions_renter_exempt,
)
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dep_receives_pension_credit import (
    uc_non_dep_receives_pension_credit,
)


def test_contribution_metadata_describes_the_configured_rate():
    assert "configured monthly contribution" in (
        uc_individual_non_dep_deduction.documentation
    )


def test_pension_credit_label_identifies_a_proxy():
    assert "receipt proxy" in uc_non_dep_receives_pension_credit.label


def test_pension_credit_references_cite_the_ni_carer_award_amendment():
    assert (
        "https://www.legislation.gov.uk/nisr/2016/236/regulation/31/made"
        in uc_non_dep_receives_pension_credit.reference
    )


@pytest.mark.parametrize(
    "variable",
    [uc_non_dep_deductions_renter_exempt, uc_non_dep_deduction_exempt],
)
def test_attendance_exemption_metadata_lists_missing_payment_inputs(variable):
    for payment in (
        "qualifying disablement pension increases",
        "civilian injury payments",
        "war pension attendance additions",
    ):
        assert payment in variable.documentation


def test_nil_carer_payment_wording_is_limited_to_the_receipt_condition():
    assert "A nil carer payment fails the carer-benefit receipt condition." in (
        uc_non_dep_deduction_exempt.documentation
    )


def test_uc_looked_after_flag_documents_the_callers_responsibility():
    assert (
        "For Universal Credit, callers supply the looked-after flag after applying "
        "the applicable respite, parental-responsibility and adoption exceptions. "
        "The model uses benefit-unit roles as a proxy for other responsibility facts."
        in is_uc_non_dependant_of_household_head.documentation
    )
