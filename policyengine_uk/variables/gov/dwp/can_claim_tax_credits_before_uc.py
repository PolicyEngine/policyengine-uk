from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.supplied_inputs import supplied_input


def new_claim_before_uc(benunit, period):
    """A hand-entered family claims all it can and Universal Credit isn't open."""
    if built_from_data(benunit.simulation):
        return benunit.filled_array(False)
    if benunit("is_universal_credit_in_operation", period).all():
        return benunit.filled_array(False)
    entered_award = supplied_input(benunit, "universal_credit", period)
    if entered_award is None:
        entered_award = 0
    return (
        ~benunit("is_universal_credit_in_operation", period)
        & benunit("claims_all_entitled_benefits", period)
        & ~benunit("claims_universal_credit", period)
        & np.logical_not(entered_award > 0)
    )


def new_working_age_claim_before_uc(benunit, period):
    """SR 2017/190 art 24 links new HB and IS claims to the same rollout."""
    new_claim = new_claim_before_uc(benunit, period)
    if not new_claim.any():
        return new_claim
    return new_claim & ~benunit("meets_pension_credit_age_conditions", period)


class can_claim_tax_credits_before_uc(Variable):
    value_type = bool
    entity = BenUnit
    label = "Can assume a new tax credit claim before Universal Credit rollout"
    definition_period = YEAR
    documentation = (
        "For hand-entered families claiming all entitlements in Northern "
        "Ireland before Universal Credit started there "
        "(is_universal_credit_in_operation). Great Britain's local rollout is "
        "unknown. A modelled Universal Credit claim blocks this assumption "
        "even if the award is nil, and so does an entered award above nil. A "
        "working-age family reporting one credit can claim the other if it "
        "would claim UC. An explicit claims_all_entitled_benefits takes "
        "precedence. Reported tax credits follow their own rules."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/3",
        "https://www.legislation.gov.uk/nisr/2017/190/article/4/made",
        "https://www.legislation.gov.uk/nisr/2017/190/article/24/made",
    )

    def formula_2015_01_01(benunit, period, parameters):
        reports = ["child_tax_credit_reported", "working_tax_credit_reported"]
        assumed = add(benunit, period, reports) < 1
        entered = supplied_input(benunit, "claims_all_entitled_benefits", period)
        if entered is not None:
            assumed = assumed | entered
        elif period.start.year <= 2017:
            assumed = assumed | (
                benunit("would_claim_uc", period)
                & ~benunit("meets_pension_credit_age_conditions", period)
            )
        return new_claim_before_uc(benunit, period) & assumed
