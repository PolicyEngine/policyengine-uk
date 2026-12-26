from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    periods_with_award,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_kingston_upon_thames_working_age,
    is_merton_working_age,
    is_newham_working_age,
    is_scotland_scheme,
    is_westminster_working_age,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
)


class council_tax_reduction_working_age_student_income(Variable):
    value_type = float
    entity = Person
    label = "Student income for working-age council tax reduction"
    documentation = (
        "The student loan and grant of a Council Tax Reduction applicant or "
        "partner that the working-age schemes count themselves, in Scotland, "
        "Wales, Kingston upon Thames, Merton, Newham and Westminster. "
        "\n\nFrom April 2022 Scotland divides the year's loan by the "
        "assessment periods with student income, and takes off £110 for each "
        "period in which the applicant has an award of Universal Credit and "
        "£27.50 for each week of a period in which they have none (SSI "
        "2021/249 reg 62). A student without a loan counts the grant "
        "instead. A student with one counts only the parts of a grant that "
        "cover rent or a person included in the award (reg 59(3)), so "
        "without an award they count none. The model treats a month as 52/12 "
        "weeks. Regs 59 and 60 do not name a doctoral loan, which the model "
        "counts if it is entered. "
        "\n\nWales, the four councils and Scotland before April 2022 take the "
        "Secretary of State's income figure, which includes student income, "
        "for an applicant with an award of Universal Credit. This variable is "
        "then nil, except in Scotland, where it holds that student income. "
        "For an applicant without an award they count the loan less £303 for "
        "travel, £390 for books and equipment and £10 a week, or the grant of "
        "a student with no loan less the £303 and £390 (WSI 2013/3029 Sch 11 "
        "paras 4 and 9; SI 2012/2886 Sch paras 76 and 81; SSI 2012/303 regs "
        "54 and 59). They disregard no more than £20 a week of a family's "
        "loans and Widowed Parent's Allowance together. The schemes spread "
        "the loan over weeks that depend on the dates of the course, from "
        "September to June for most. The model takes 52/12 weeks for each of "
        "the assessment periods in uc_student_income_assessment_periods, 39 "
        "for the default of 9. "
        "\n\nThe loan and grant are "
        "student_loan_counted_for_benefits and "
        "student_grant_counted_for_benefits. This is the year's figure, in "
        "which an applicant who has an award in only some periods counts as "
        "having one all year in Wales and the four councils. The reduction "
        "(simulated_council_tax_reduction_benunit) is worked out for each "
        "period instead. Oxford's rules are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/57",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/59",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/60",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/61",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/62",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/54/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/59/2022-03-31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/11",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/40",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/76",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/81",
    )

    def formula(person, period, parameters):
        def pounds(name):
            return np.round(max_(0, person(name, period).astype(np.float64)), 2)

        loan = pounds("student_loan_counted_for_benefits")
        grant = pounds("student_grant_counted_for_benefits")
        periods = np.clip(
            person("uc_student_income_assessment_periods", period), 0, MONTHS_IN_YEAR
        )
        members = working_age_applicant_or_partner(person, period)
        student = members & (periods > 0) & ((loan > 0) | (grant > 0))
        if not student.any():
            return person.empty_array()

        benunit = person.simulation.populations["benunit"]
        country = person.household("country", period)
        area = person.household("local_authority", period)
        pensioner = person.benunit("council_tax_reduction_pensioner", period)
        council = (
            is_merton_working_age(area, country, pensioner)
            | is_kingston_upon_thames_working_age(area, country, pensioner)
            | is_newham_working_age(area, country, pensioner)
            | is_westminster_working_age(area, country, pensioner)
        )
        devolved = person.benunit("council_tax_reduction_devolved_working_age", period)
        scotland = is_scotland_scheme(country) & devolved
        has_award = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        p = parameters(period).gov.local_authorities
        weeks = periods * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        universal_credit = person("uc_student_income", period)

        # Without an award: Wales, the four councils and Scotland before 2022.
        disregards = p.council_tax_reduction.income_disregards
        costs = (
            disregards.student_income.travel_costs
            + disregards.student_income.books_and_equipment
        )
        widowed_parents = benunit.sum(
            members
            * min_(
                disregards.widowed_parents_allowance,
                max_(0, person("widowed_parents_allowance", period)) / WEEKS_IN_YEAR,
            )
        )
        loan_disregard = min_(
            disregards.student_income.loan,
            max_(0, disregards.student_income.combined_limit - widowed_parents),
        )
        own_rules = where(
            loan > 0,
            max_(0, loan - costs - benunit.project(loan_disregard) * weeks) + grant,
            max_(0, grant - costs),
        )
        with_award = benunit.project(has_award)
        counted = where(with_award, where(scotland, universal_credit, 0), own_rules)

        scottish = p.scotland.council_tax_reduction
        if scottish.working_age.in_effect:
            # Reg 62 steps 1 to 4, in each period with student income.
            awards = periods_with_award(benunit, period, parameters, has_award)
            awarded = sum(
                benunit.project(award) * (periods > number)
                for number, award in enumerate(awards)
            )
            divisor = max_(periods, 1)
            disregard = (
                scottish.means_test.student_income_disregard_without_universal_credit
                * WEEKS_IN_YEAR
                / MONTHS_IN_YEAR
            )
            without = max_(0, where(loan > 0, loan, grant) / divisor - disregard)
            counted = where(
                scotland,
                awarded * universal_credit / divisor + (periods - awarded) * without,
                counted,
            )
        return student * (devolved | council) * counted
