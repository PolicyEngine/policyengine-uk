from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    ctr_applicant_is_uc_claimant,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    counts_floor_in_universal_credit_income,
    uses_pre_2022_scottish_ctr,
    uses_pre_appendix_3_oxford_ctr,
)


class council_tax_reduction_universal_credit_award(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Reduction applicant has an award of Universal Credit"
    documentation = (
        "Whether the Council Tax Reduction applicant or partner has an award "
        "of Universal Credit. The applicant or partner must be a single or "
        "joint Universal Credit claimant. Universal Credit is paid, including "
        "a supplied payment, or the family claims it and is entitled before "
        "the benefit cap. An award that student income alone ends still "
        "counts (student_income_ends_uc_award). "
        "The benefit cap reduces the award. Debt recovery reduces the amount paid. "
        "Oxford's scheme, Appendix 3, covers applicants who would be awarded "
        "Universal Credit but for deductions or adjustments. Scottish model "
        "years before 2022 and Oxford working-age claims before the modelled "
        "Appendix 3 rules use the benefit unit's award if its family applies. "
        "From 1 April 2025 the Scottish scheme also counts an award "
        "reduced to zero by a sanction and one whose entitlement ended after "
        "a nil award due to earnings but is treated as reclaimed (SSI "
        "2021/249 reg 10A); both cases require information beyond the award "
        "amount. In Wales, Merton, Newham, Westminster and Kingston upon "
        "Thames, a family with an award only while the minimum income floor "
        "is suspended for part of the year has none for the rest of it. The "
        "model assesses that family without an award here and counts the "
        "suspended months apart (_suspended_floor). "
        "Working-age award readers apply their scheme's own income "
        "and capital rules."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/81",
        "https://www.legislation.gov.uk/uksi/2013/380/schedule/6",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/37",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/42",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/10A",
    )

    def formula(benunit, period, parameters):
        paid = benunit("universal_credit", period) > 0
        entitled_claimant = benunit("claims_universal_credit", period) & benunit(
            "is_uc_entitled", period
        )
        applicant_owns_award = where(
            uses_pre_2022_scottish_ctr(benunit, period, parameters)
            | uses_pre_appendix_3_oxford_ctr(benunit, period, parameters),
            ~benunit("council_tax_reduction_head_applies_alone", period),
            ctr_applicant_is_uc_claimant(benunit, period),
        )
        ended = benunit("student_income_ends_uc_award", period)
        award_ends = counts_floor_in_universal_credit_income(benunit, period) & benunit(
            "council_tax_reduction_uc_award_only_in_suspended_months", period
        )
        return (paid | entitled_claimant | ended) & applicant_owns_award & ~award_ends
