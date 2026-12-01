from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age.council_tax_reduction_working_age_earnings_disregard import (
    working_age_earnings_disregard_and_wtc_limit,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
    applicant_family,
)


class council_tax_reduction_working_age_unearned_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction unearned income"
    documentation = (
        "Annual unearned income of the applicant and partner counted in a "
        "working-age council tax reduction claim in Scotland or Wales, other "
        "than Universal Credit and tariff income from capital. Retirement "
        "pensions, contributory Jobseeker's Allowance and Employment and "
        "Support Allowance, carer's allowance, carer support payment (the "
        "Carer Support Payment component after any overlapping-benefit "
        "reduction; the Scottish Carer Supplement is a separate variable "
        "that does not count), "
        "maternity allowance, industrial injuries benefit, incapacity benefit, "
        "severe disablement allowance, Part 5 miscellaneous income and "
        "Working Tax Credit and Child Tax Credit count. In Scotland, applicants "
        "without Universal Credit who meet a work condition can disregard up to "
        "the additional weekly amount from Working Tax Credit when their "
        "earnings fall short of the threshold for the additional earnings "
        "disregard. Child Benefit, the "
        "income-related benefits, disability benefits, Housing Benefit and "
        "child maintenance do not. Actual savings interest, dividends and rent "
        "are treated as capital, which yields tariff income instead. Scotland "
        "counts a closed list (SSI 2021/249 reg 57(1)); Wales counts gross "
        "income other than earnings less the Sch 9 disregards (WSI 2013/3029 "
        "Sch 6 para 17), of which the model counts the sources above."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/56",
        "https://www.legislation.gov.uk/ssi/2020/108/regulation/2/made",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/57",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/63",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/asp/2018/9/section/24",
        "https://www.socialsecurity.gov.scot/publications/2017/07/carer-support-payment-decision-making-guide/pages/payment-of-carer-support-payment/effect-on-other-benefits-for-carer-support-payment-clients",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/17",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        members = working_age_applicant_or_partner(person, period)
        income = add_for_members(
            benunit,
            period,
            [
                "state_pension",
                "private_pension_income",
                "jsa_contrib",
                "esa_contrib",
                "carers_allowance",
                # Carer Support Payment after the CSP Regs (SSI 2023/302) reg
                # 16(2) overlapping-benefit reduction. Reg 57(1)(b) counts
                # benefits "to which the applicant is entitled". We read that
                # as the CSP the carer "is entitled to be given under a
                # determination" (Social Security (Scotland) Act 2018 s. 24),
                # the amount reg 16(2) reduces. Social Security Scotland's
                # guidance also takes the CSP a carer receives into account.
                "carer_support_payment",
                "maternity_allowance",
                "iidb",
                "incapacity_benefit",
                "sda",
                # Part 5 miscellaneous income (SSI 2021/249 reg 57(1)(o); in
                # Wales, gross income other than earnings, Sch 6 para 17).
                "taxable_miscellaneous_income",
            ],
            members,
        )
        # Tax credits are the benefit unit's claimant's and partner's.
        working_tax_credit = benunit("working_tax_credit", period)
        _, wtc_limit = working_age_earnings_disregard_and_wtc_limit(
            benunit, period, parameters
        )
        wtc_disregard = min_(max_(0, working_tax_credit), wtc_limit)
        tax_credits = applicant_family(benunit, period) * (
            working_tax_credit - wtc_disregard + benunit("child_tax_credit", period)
        )
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        basic_income = (
            add_for_members(benunit, period, ["basic_income"], members)
            if bi.interactions.include_in_means_tests
            else 0
        )
        return income + tax_credits + basic_income
