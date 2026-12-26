from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.student_loan_counted_for_benefits_type import (
    StudentLoanType,
)
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    in_period,
    nearest_penny,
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


def scheme_student_income(person, period, parameters):
    """The student income that the working-age schemes count themselves, and
    whether they leave out some that the household has: where the entries don't
    say what a scheme counts, and in Scotland before April 2022 beside an award
    of Universal Credit."""

    def pounds(name):
        return np.round(max_(0, person(name, period).astype(np.float64)), 2)

    loan = pounds("student_loan_counted_for_benefits")
    grant = pounds("student_grant_counted_for_benefits")
    scheme_grant = pounds("council_tax_reduction_student_grant")
    universal_credit = pounds("uc_student_income")
    periods = np.clip(
        person("uc_student_income_assessment_periods", period), 0, MONTHS_IN_YEAR
    )
    members = working_age_applicant_or_partner(person, period)
    student = (
        members & (periods > 0) & (loan + grant + scheme_grant + universal_credit > 0)
    )
    if not student.any():
        return person.empty_array(), np.zeros(person.count, bool)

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
    with_award = benunit.project(has_award)
    kind = person("student_loan_counted_for_benefits_type", period)
    p = parameters(period).gov.local_authorities
    weeks_in_period = WEEKS_IN_YEAR / MONTHS_IN_YEAR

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
    # The limit is one for the family's loans.
    loan_disregard = min_(
        disregards.student_income.loan,
        max_(0, disregards.student_income.combined_limit - widowed_parents)
        / max_(1, benunit.sum(student & (loan > 0))),
    )
    entered_weeks = person("council_tax_reduction_student_income_weeks", period)
    weeks = where(entered_weeks > 0, entered_weeks, 1).astype(np.float64)
    weekly = where(
        loan > 0,
        max_(0, (loan - costs) / weeks - benunit.project(loan_disregard))
        + grant / weeks,
        max_(0, scheme_grant - costs) / weeks,
    )
    known = (entered_weeks > 0) & where(
        loan > 0, kind == StudentLoanType.MAINTENANCE, scheme_grant > 0
    )
    counted = where(~with_award & known, weekly * weeks_in_period * periods, 0)
    # Before April 2022 Scotland added the award to the Secretary of State's
    # figure (SSI 2012/303 reg 26(3)(a)). Student income raises one by what it
    # takes off the other. The model counts the scheme's own sources and part of
    # the award instead, so it leaves student income out of both.
    leaves_out = where(with_award, scotland, ~known)

    scottish = p.scotland.council_tax_reduction
    if scottish.working_age.in_effect:
        # Reg 62 steps 1 to 4, in each period with student income.
        awards = periods_with_award(benunit, period, parameters, has_award)
        awarded = sum(
            benunit.project(award) * in_period(person, period, periods, number)
            for number, award in enumerate(awards)
        )
        divisor = max_(periods, 1)
        # Regs 59 and 60 do not name a doctoral loan.
        doctoral = (loan > 0) & (kind == StudentLoanType.DOCTORAL)
        counts_loan = (loan > 0) & ~doctoral
        universal_credit_disregard = parameters(
            period
        ).gov.dwp.universal_credit.means_test.student_income_disregard
        beside_award = where(
            doctoral,
            max_(0, nearest_penny(grant / divisor) - universal_credit_disregard),
            universal_credit / divisor,
        )
        disregard = (
            scottish.means_test.student_income_disregard_without_universal_credit
            * weeks_in_period
        )
        without = max_(0, where(counts_loan, loan, scheme_grant) / divisor - disregard)
        known = counts_loan | (scheme_grant > 0) | (doctoral & (grant == 0))
        counted = where(
            scotland,
            awarded * beside_award + (periods - awarded) * without,
            counted,
        )
        leaves_out = where(scotland, (awarded < periods) & ~known, leaves_out)
    applies = student & (devolved | council)
    return applies * counted, applies & leaves_out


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
        "instead, and without an award the grant in "
        "council_tax_reduction_student_grant. A student with a loan counts "
        "only the parts of a grant that cover rent or a person included in "
        "the award (reg 59(3)), so without an award they count none. The "
        "model treats a month as 52/12 weeks. Regs 59 and 60 do not name a "
        "doctoral loan (student_loan_counted_for_benefits_type), so none "
        "counts. "
        "\n\nWales, the four councils and Scotland before April 2022 take the "
        "Secretary of State's income figure, which includes student income, "
        "for an applicant with an award of Universal Credit, and this "
        "variable is then nil. For an applicant without an award they count "
        "the loan less £303 for travel and £390 for books and equipment, "
        "spread over the weeks in council_tax_reduction_student_income_weeks, "
        "less £10 a week, or the grant in council_tax_reduction_student_grant "
        "of a student with no loan less the £303 and £390 (WSI 2013/3029 Sch "
        "11 paras 4 and 9; SI 2012/2886 Sch paras 76 and 81; SSI 2012/303 "
        "regs 54 and 59). They disregard no more than £20 a week of a "
        "family's loans and Widowed Parent's Allowance together. The weekly "
        "amount counts in each period in "
        "uc_student_income_assessment_periods. "
        "\n\nWhere the entries do not say what a scheme counts, this is nil "
        "and council_tax_reduction_leaves_out_student_income is true. The "
        "loan and the grant beside it are "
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
        counted, _ = scheme_student_income(person, period, parameters)
        return counted
