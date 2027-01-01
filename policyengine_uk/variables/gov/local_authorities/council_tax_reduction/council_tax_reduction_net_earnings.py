from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    person_net_earnings,
    without_excluded_basic_income,
)


class council_tax_reduction_net_earnings(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Reduction net earnings"
    documentation = (
        "Net earnings of the Council Tax Reduction applicant and partner "
        "(is_council_tax_reduction_applicant_or_partner), from which the "
        "pensioner Council Tax Reduction earnings disregards are taken. The "
        "earnings and tax estimate use the same annual attribution as "
        "housing_benefit_net_earnings when no payroll report applies. The "
        "share of pension contributions is the scheme's own "
        "(council_tax_reduction_pension_contribution_deduction_rate): "
        "SI 2012/2885 Sch 1 para 19(2)(b)-(c), WSI 2013/3029 Sch 1 para "
        "13(2)(b)-(c) and SSI 2012/319 reg 33(2)(b)-(c) each deduct one-half "
        "and do not refer to Housing Benefit's share. Where the applicant is "
        "the benefit unit's claimant, the two agree when both use the annual "
        "estimate and the pension shares are equal. Where the household head applies "
        "alone, it is the head's own net earnings."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/19",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/29",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/13",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/23",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/33",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/36",
    )

    @without_excluded_basic_income(ctr=True)
    def formula(benunit, period, parameters):
        without = assessed_without_carried_interest(
            benunit, period, "council_tax_reduction_net_earnings"
        )
        if without is not None:
            return without
        person = benunit.members
        rate = benunit(
            "council_tax_reduction_pension_contribution_deduction_rate", period
        )
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        net_earnings = person_net_earnings(
            person,
            period,
            benunit.project(rate),
            # The separate devolved working-age routes retain excluded
            # payments in their inputs. Leave this estimate alone for them.
            include_taxable_basic_income=(
                bi.interactions.include_in_means_tests
                and bi.interactions.include_in_taxable_income
            ),
        )
        # The applicant and partner (SI 2012/2885 Sch 1 para 11 and the
        # Welsh and Scottish equivalents).
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        return benunit.sum(net_earnings * applicant_or_partner)
