from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import (
    benefit_cap_couple,
    counted_carers_allowance,
    counted_guardians_allowance,
)
from policyengine_uk.utils.benefit_unit import award_of_couple
from policyengine_uk.variables.gov.dwp.esa_income import (
    income_related_esa_award_on_reports,
)
from policyengine_uk.variables.gov.dwp.jsa_income import (
    income_related_jsa_award_on_reports,
)

# Welfare benefits (Welfare Reform Act 2012 s. 96(10)) the benefit cap counts.
# The cap counts those "to which the single person or couple is entitled" (UC
# Regs 2013 regs 79(1), 80(1); HB Regs 2006 reg 75A): the claimant's and
# partner's own awards, and the awards made to the family. Another member of
# the benefit unit, such as a non-dependent adult, is entitled to their own
# contributory or income-related benefit; it still counts in household income.
# Housing Benefit counts its own amount before the cap (HB Regs 2006
# reg. 75C(2)(b)), so this total includes it. Universal Credit counts Housing
# Benefit as nil (UC Regs 2013 reg. 80(2A)), so its cap reads
# uc_benefit_cap_welfare_benefits, these benefits without Housing Benefit.
# On the Housing Benefit-only route, reg. 75C(4) counts Widowed Parent's
# Allowance after its income disregard (Sch. 5 para. 16(b)). The shared list
# keeps the gross award for Universal Credit; the formula replaces it only
# where the family has no Universal Credit award before the cap.
# Universal Credit before the cap is in the total too; HB reg. 75F(1)(g) puts a
# family receiving it outside the Housing Benefit cap. A family in specified
# or temporary accommodation can receive both awards (housing_benefit_eligible),
# and DWP then counts its Housing Benefit as nil in the Universal Credit cap.
# On the Housing Benefit-only route, specified accommodation counts as
# nil (GB reg. 75C(2)(a), NI reg. 73C(2)(a)). Temporary accommodation
# alone still counts at the pre-cap amount.
CLAIMANT_OR_PARTNER_BENEFITS = [
    "jsa_contrib",
    "esa_contrib",
    "incapacity_benefit",
    "sda",
    # s. 96(10)(i).
    "maternity_allowance",
    # s. 96(10)(n).
    "widowed_parents_allowance",
]
FAMILY_BENEFITS = [
    "benefit_cap_child_benefit",
    "child_tax_credit",
    "income_support",
    "universal_credit_pre_benefit_cap",
    "housing_benefit_pre_benefit_cap",
]


class benefit_cap_welfare_benefits(Variable):
    value_type = float
    entity = BenUnit
    label = "Welfare benefits counted by the benefit cap"
    documentation = (
        "The total of the welfare benefits the benefit cap compares with the "
        "Universal Credit or Housing Benefit cap (UC Regs 2013 regs. 79(1) "
        "and 80; HB Regs 2006 regs. 75A and 75C): those the claimant or "
        "couple is entitled to. For a family on Universal Credit the couple "
        "is its claimants (is_uc_assessed_claimant), including the other "
        "member of a couple where one member claims as a single person; "
        "otherwise it is the claimant and partner (is_claimant_or_partner). "
        "The two couples match unless the inputs set is_uc_claimant. Benefits "
        "another member of the benefit unit claims in their own right do not "
        "count. The total includes Universal Credit and Housing Benefit "
        "before the cap (universal_credit_pre_benefit_cap, "
        "housing_benefit_pre_benefit_cap). Without Universal Credit, the "
        "calculated total excludes Housing Benefit for specified accommodation "
        "when both in_specified_accommodation and "
        "in_specified_or_temporary_accommodation are true and the cap is "
        "in operation. Universal Credit's cap reads "
        "uc_benefit_cap_welfare_benefits, which takes Housing Benefit as nil "
        "(UC Regs 2013 reg. 80(2A)) and counts Widowed Parent's Allowance in "
        "full. Without an award of Universal Credit before the cap, this "
        "computed total counts Widowed Parent's Allowance after the Housing "
        "Benefit income disregard (HB Regs 2006 reg. 75C(4), Sch. 5 para. "
        "16(b)); with such a Universal Credit award it keeps the gross "
        "allowance. A supplied total for a family without a Universal Credit "
        "award before the cap already counts Widowed Parent's Allowance after "
        "the Housing Benefit income disregard; the model uses the supplied "
        "total as given. For Universal Credit, inputs that supply this total "
        "include its counted benefits, with the gross allowance, and Housing "
        "Benefit in it. They also supply "
        "housing_benefit_pre_benefit_cap, which "
        "uc_benefit_cap_welfare_benefits subtracts, or supply "
        "uc_benefit_cap_welfare_benefits itself, with a value for every "
        "benefit unit; otherwise the model raises ValueError when it "
        "calculates Universal Credit's cap. A reform of this variable changes "
        "the Housing Benefit cap. To change the Universal Credit cap's basket, "
        "replace uc_benefit_cap_welfare_benefits. The total includes Maternity "
        "Allowance and widowed parent's allowance, up to 2015-16 Guardian's "
        "Allowance, and in Great Britain up to 2016-17 Carer's Allowance. The model has no variable "
        "for three other welfare benefits Parliament lists in Welfare Reform "
        "Act 2012 s. 96(10): bereavement allowance, widow's pension and "
        "widowed mother's allowance."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2012/5/section/96",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/78",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/80",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75A",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75C",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73C",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/16",
    )

    def formula(benunit, period, parameters):
        # The couple of the scheme whose award the family has
        # (benefit_cap_couple).
        couple = benefit_cap_couple(benunit, period)
        # Income-based JSA and income-related ESA are awarded to the benefit
        # unit; the couple's part is claimant_or_partner_jsa_income and
        # claimant_or_partner_esa_income where the couple is the claimant and
        # partner, and is read from their reports otherwise (award_of_couple).
        income_based = award_of_couple(
            benunit,
            period,
            "jsa_income",
            "jsa_income_reported",
            income_related_jsa_award_on_reports,
            couple,
        ) + award_of_couple(
            benunit,
            period,
            "esa_income",
            "esa_income_reported",
            income_related_esa_award_on_reports,
            couple,
        )
        total = income_based + add_for_members(
            benunit,
            period,
            CLAIMANT_OR_PARTNER_BENEFITS + FAMILY_BENEFITS,
            couple,
        )
        gross_wpa = add_for_members(
            benunit, period, ["widowed_parents_allowance"], couple
        )
        counted_wpa = benunit(
            "housing_benefit_widowed_parents_allowance_income", period
        )
        on_universal_credit = benunit("universal_credit_pre_benefit_cap", period) > 0
        exclude_hb = (
            ~on_universal_credit
            & benunit("in_specified_or_temporary_accommodation", period)
            & benunit("in_specified_accommodation", period)
            & (benunit("benefit_cap_share_of_year_in_operation", period) > 0)
        )
        return (
            total
            - where(exclude_hb, benunit("housing_benefit_pre_benefit_cap", period), 0)
            - where(on_universal_credit, 0, gross_wpa - counted_wpa)
            + counted_carers_allowance(benunit, period, parameters, couple)
            + counted_guardians_allowance(benunit, period, parameters, couple)
        )
