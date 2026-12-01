from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
    is_wales_scheme,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
    applicant_family,
    working_age_child,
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
        "working and child tax credits count. Qualifying maintenance counts, less "
        "a single £15 weekly disregard where the applicant's family includes "
        "a child or young person. Wales and Scotland before April 2022 count "
        "Widowed Parent's Allowance less up to £15 weekly for each recipient, "
        "within a £20 weekly family cap shared with specified student and Welsh "
        "prescribed payment disregards. From April 2022 "
        "Scotland counts "
        "the allowance in full here and takes the £15 from total unearned "
        "income (council_tax_reduction_working_age_applicable_income). Child "
        "Benefit, the "
        "income-related benefits, disability benefits, Housing Benefit and "
        "child maintenance do not. Actual savings interest, dividends and rent "
        "are treated as capital, which yields tariff income instead. Scotland "
        "counts a closed list (SSI 2021/249 reg 57(1)). Before April 2022 its "
        "scheme (SSI 2012/303), and the Welsh one, count gross income other "
        "than earnings less their disregards for applicants without Universal "
        "Credit (SSI 2012/303 reg 39 and Sch 4; WSI 2013/3029 Sch 6 paras 9 "
        "and 17 and Sch 9), of which the model counts the sources above. "
        "This is the own-rules calculation. Wales and historical Scotland "
        "use a separate assessed income for families with Universal Credit."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/57",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/63",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/asp/2018/9/section/24",
        "https://www.socialsecurity.gov.scot/publications/2017/07/carer-support-payment-decision-making-guide/pages/payment-of-carer-support-payment/effect-on-other-benefits-for-carer-support-payment-clients",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/7",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/36",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26/made",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/39/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/3/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/20/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/40/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/48/2022-03-31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/17",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/21",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/40",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/49",
        "https://www.legislation.gov.uk/wsi/2012/3144/schedule/9/made",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/39A",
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
        tax_credits = applicant_family(benunit, period) * add(
            benunit, period, ["working_tax_credit", "child_tax_credit"]
        )
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        basic_income = (
            add_for_members(benunit, period, ["basic_income"], members)
            if bi.interactions.include_in_means_tests
            else 0
        )
        # Annual periods name the scheme year beginning in April.
        p = parameters(period.start.offset(3, "month")).gov.local_authorities
        disregards = p.council_tax_reduction.income_disregards
        p_scotland = p.scotland.council_tax_reduction.means_test
        country = benunit.household("country", period)
        wales = is_wales_scheme(country)
        scotland = is_scotland_scheme(country)
        current_scotland = scotland & (period.start.year >= 2022)
        wpa_disregard_from_unearned = (
            scotland
            & p_scotland.working_age_widowed_parents_allowance_disregard_from_unearned_income
        )
        maintenance = benunit.sum(
            max_(
                0,
                where(
                    benunit.project(current_scotland),
                    person(
                        "council_tax_reduction_working_age_ordered_or_agreed_maintenance",
                        period,
                    ),
                    person(
                        "council_tax_reduction_working_age_former_partner_maintenance",
                        period,
                    ),
                ),
            )
            * members
        )
        has_child = benunit.any(working_age_child(person, period))
        maintenance_disregard = where(
            has_child, min_(maintenance, disregards.maintenance * WEEKS_IN_YEAR), 0
        )
        other_maintenance = where(
            wales | (scotland & ~current_scotland),
            benunit.sum(
                max_(
                    0,
                    person(
                        "council_tax_reduction_working_age_other_assessable_maintenance",
                        period,
                    ),
                )
                * members
            ),
            0,
        )
        # Widowed Parent's Allowance counts: SSI 2021/249 reg 57(1)(b)(vi);
        # before April 2022, SSI 2012/303 reg 39(1); WSI 2013/3029 Sch 6 para
        # 17. Wales and Scotland before April 2022 disregard £15 weekly "of"
        # the allowance (WSI 2013/3029 Sch 9 para 21; WSI 2012/3144 Sch 9 para
        # 21; SSI 2012/303 Sch 4 para 20), so it counts less £15 weekly, never
        # below nil, for each recipient. From April 2022 Scotland disregards
        # £15 weekly "from the applicant's weekly unearned income" where the
        # applicant receives the allowance (reg 57(4)), so it counts in full
        # here and council_tax_reduction_working_age_applicable_income takes
        # the £15 from total unearned income. Reg 36(1) reads "any reference
        # to the 'applicant' in this Part" as including the partner and,
        # unlike reg 57(6), reg 57(4) does not aggregate payments, so the
        # model gives each recipient a disregard.
        allowance = max_(0, person("widowed_parents_allowance", period))
        allowance_disregard = benunit.sum(
            min_(allowance, disregards.widowed_parents_allowance * WEEKS_IN_YEAR)
            * members
        )

        # Apply the cap after finding each source's disregard (WSI 2013/3029
        # Sch 9 para 40 and SSI 2012/303 Sch 4 para 40).
        student_income = max_(
            0,
            person(
                "council_tax_reduction_working_age_student_income_subject_to_cap",
                period,
            ),
        )
        student_disregard = min_(
            student_income,
            max_(
                0,
                person(
                    "council_tax_reduction_working_age_student_disregard_subject_to_cap",
                    period,
                ),
            ),
        )
        prescribed_income = max_(
            0,
            person(
                "council_tax_reduction_working_age_welsh_prescribed_payments", period
            ),
        )
        prescribed_disregard = min_(
            prescribed_income,
            max_(
                0,
                person(
                    "council_tax_reduction_working_age_welsh_prescribed_payments_disregard",
                    period,
                ),
            ),
        )
        historical_scotland = scotland & ~current_scotland
        student_gross = where(
            wales | historical_scotland, benunit.sum(student_income * members), 0
        )
        prescribed_gross = where(wales, benunit.sum(prescribed_income * members), 0)
        shared_disregard = min_(
            disregards.working_age_widowed_parents_allowance_cap * WEEKS_IN_YEAR,
            where(wpa_disregard_from_unearned, 0, allowance_disregard)
            + where(
                wales | historical_scotland, benunit.sum(student_disregard * members), 0
            )
            + where(wales, benunit.sum(prescribed_disregard * members), 0),
        )
        return (
            income
            + tax_credits
            + basic_income
            + maintenance
            - maintenance_disregard
            + other_maintenance
            + benunit.sum(allowance * members)
            + student_gross
            + prescribed_gross
            - shared_disregard
        )
