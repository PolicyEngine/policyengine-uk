from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import PART_2_OTHER_SOURCES, ctr_part_2_income
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
    person_variable_with_inputs,
)

# Taxed income that council_tax_reduction_applicable_income leaves out on the
# pensioner schemes' general route: the Scottish Carer Supplement (SSI
# 2012/319 reg 27(1)(j)(xxib)), miscellaneous income, benefits in kind (no
# scheme counts a payment in kind as earnings), and income from capital:
# savings interest, other investment income, dividends and the profits of a
# property business (property_income), such as rent from a property the
# applicant doesn't live in.
#
# The pensioner means test counts reported Part 2 capital income when the
# capital totals more than £10,000 (SSI 2012/319 Sch 3 paras 21 and 22;
# SI 2012/2885 Sch 5 paras 22 and 23; WSI 2013/3029 Sch 4 paras 22 and 23).
# SI 2012/2885 Sch 1 para 17(13), WSI 2013/3029 Sch 1 para 11(13) and
# SSI 2012/319 reg 31(12) disregard tax payable on income taken into
# account. Keep only the counted Part 2 amounts in their original sources
# so that the tax calculation applies the appropriate rates and allowances.
# All English pensioner claims use the prescribed scheme in this model.
#
# The model taxes property profits through property_income alone. Without
# them, the finance-cost reduction comes to nil on the branch, because
# property_finance_costs_relieved caps the costs it relieves at the property
# profits, so the reduction goes with the rent. property_rental_income only
# measures receipts for the property allowance, which can't take taxable
# property income below the nil the branch leaves, so the formula keeps it.
# Rent for letting part of the home (sublet_income) counts on the pensioner
# route (council_tax_reduction_home_letting_income), so the formula keeps it
# too, with the income tax the model charges on it above the rent-a-room limit.
PENSIONER_UNCOUNTED_INCOME = [
    "scottish_carer_supplement",
    "benefits_in_kind",
    *PART_2_OTHER_SOURCES,
]

# The Step 7 charges of ITA 2007 s. 23 that income_tax_charges holds,
# other than the winter fuel payment charge
# (gov.hmrc.income_tax.step_7_additional_tax: the High Income Child
# Benefit Charge and the pension annual allowance charge). Neither falls
# on income the pensioner schemes count: through the first, HMRC
# recovers Child Benefit, which council_tax_reduction_applicable_income
# leaves out on the pensioner route, and the second falls on pension
# contributions.
STEP_7_CHARGES = ["income_tax_charges"]


def pensioner_income_tax_zeroed_inputs(parameters, period):
    return (
        employed_earnings_sources(parameters, period)
        + ["self_employment_income"]
        + PENSIONER_UNCOUNTED_INCOME
        + STEP_7_CHARGES
    )


class council_tax_reduction_income_tax_on_other_counted_income(Variable):
    value_type = float
    entity = Person
    label = "Income tax on the other income a pensioner Council Tax Reduction counts"
    documentation = (
        "The person's income tax before the winter fuel payment charge if "
        "nobody in the simulation had employed earnings (employment income "
        "and statutory sick, maternity and paternity pay), self-employment "
        "income, or the income sources this tax calculation excludes: the "
        "Scottish Carer Supplement, miscellaneous income, benefits in kind, "
        "savings interest, other investment income, dividends and the profits "
        "of a property business (property_income), with the finance-cost "
        "reduction that goes with them. On the pensioner general route, the "
        "formula retains the counted share of each Part 2 receipt in its "
        "original source above £10,000 of combined Part 2 capital. It excludes "
        "any separate disregard from those shares in matching order, then "
        "from the tagged pension. The benefit unit's tax deduction removes "
        "tax on a disregarded private-pension share separately. The formula "
        "leaves out the Step 7 charges of ITA 2007 s. 23 that "
        "income_tax_charges holds, the High Income Child Benefit Charge and "
        "the pension annual allowance charge: through the first, HMRC "
        "recovers Child Benefit, which the pensioner schemes do not count, "
        "and the second falls on pension contributions, so the formula "
        "treats neither as tax payable on income taken into account. This is "
        "the tax on the rest of the income the pensioner schemes count, with "
        "the uncounted income above it. The "
        "formula removes the excluded amounts and charges on a temporary "
        "branch only when someone has income in those sources or a charge."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/27",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/31",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/3/paragraph/21",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/3/paragraph/22",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/4/part/2",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/37",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/22",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/23",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/part/2",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/10",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/4/paragraph/22",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/4/paragraph/23",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/5/part/2",
    ]

    def formula(person, period, parameters):
        zeroed = PENSIONER_UNCOUNTED_INCOME + STEP_7_CHARGES
        if not any((person(variable, period) != 0).any() for variable in zeroed):
            return person("pension_credit_income_tax_without_earnings", period)
        counted, _ = ctr_part_2_income(person.simulation.populations["benunit"], period)
        inputs = dict.fromkeys(
            pensioner_income_tax_zeroed_inputs(parameters, period),
            np.zeros(person.count),
        )
        inputs.update(counted)
        return person_variable_with_inputs(
            person.simulation, period, inputs, PRE_CHARGE_TAX
        )
