from policyengine_uk.model_api import *
from policyengine_uk.utils.employee_ni import has_primary_payment
from policyengine_uk.utils.employer_ni import (
    by_secondary_rate,
    secondary_class_1,
    secondary_class_1_bands,
)


class ni_class_1_employer(Variable):
    value_type = float
    entity = Person
    label = "NI Class 1 employer-side contributions"
    documentation = (
        "Secondary Class 1 contributions at the secondary percentage on "
        "earnings above the secondary threshold (SSCBA 1992 s.9). For an "
        "earner under 21 (s.9A) or a relevant apprentice under 25 (s.9B), "
        "earnings up to the upper secondary threshold, or the apprentice upper "
        "secondary threshold, are zero-rated. The model spreads pay evenly "
        "over month ends from April to March and applies the earner's age on "
        "each, so a 16th, 21st or 25th birthday changes the charge from then on. "
        "Employers can also elect a zero rate for qualifying veterans or "
        "Freeport and Investment Zone employees, instead of the zero rate by age. "
        "A claim covers the year's pay: the model then applies one limit to all of "
        "it, the highest open to the employer at the year's age."
        " For a full-year category A director in 2022–23 the model applies "
        "14.53% without payday rate weights, reflecting the annual earnings "
        "period in regulation 8 of the Social Security (Contributions) "
        "Regulations 2001. If that director turns 21 in the year, or 25 as an "
        "apprentice, the pay before the birthday uses the annual bands first. "
        "In 2015–16 the net "
        "amount includes any refundable contracted-out credit and can be negative."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security (Contributions) Regulations 2001 reg. 8",
            href="https://www.legislation.gov.uk/uksi/2001/1004/regulation/8",
        ),
        dict(
            title="HMRC CA44, November 2022, paragraphs 57 to 59",
            href="https://assets.publishing.service.gov.uk/media/635117b4d3bf7f6183b857dc/CA44_Nov_2022.pdf",
        ),
        dict(
            title="Pension Schemes Act 1993 s.41(1B)–(1D)",
            href="https://www.legislation.gov.uk/ukpga/1993/48/section/41/2015-04-06",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9A",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9A",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9B",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9B",
        ),
        dict(
            title="Health and Social Care Levy (Repeal) Act 2022 Schedule paragraph 5",
            href="https://www.legislation.gov.uk/ukpga/2022/43/schedule/paragraph/5",
        ),
    ]

    def formula(person, period, parameters):
        class_1 = parameters(period).gov.hmrc.national_insurance.class_1
        earnings = person("ni_class_1_income", period)
        if not parameters(
            period
        ).gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions:
            added_pension_contributions = person(
                "employer_pension_contributions", period
            )
            taxed_earnings = earnings + added_pension_contributions
        else:
            taxed_earnings = earnings
        # Earnings above the secondary threshold, or the UST/AUST on paydays
        # when the earner is under 21 or a relevant apprentice, bear the
        # secondary percentage (s.9A, s.9B).
        bands = secondary_class_1_bands(person, period, class_1)
        ordinary = by_secondary_rate(
            person,
            period,
            lambda rate: secondary_class_1(taxed_earnings, bands, rate),
            class_1,
        )
        rebate = class_1.contracted_out
        if not rebate.upper_accrual_point:
            return ordinary

        # Section 41(1C)–(1D): the employer can set off or reclaim both
        # its own rebate and any part of R1 the employee could not use.
        credit = 0
        entered = has_primary_payment(person, period)
        for month in period.get_subperiods(MONTH):
            band = person("ni_class_1_contracted_out_earnings", month)
            primary = person("ni_class_1_employee_primary", month)
            if not entered:
                primary = max_(primary, 0)
            unused = max_(band * rebate.employee_rate - primary, 0)
            credit += band * rebate.employer_rate + unused
        return ordinary - credit
