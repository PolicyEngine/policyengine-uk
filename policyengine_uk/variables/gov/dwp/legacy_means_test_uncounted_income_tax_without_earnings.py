from functools import partial

from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import supplied_tax_input
from policyengine_uk.utils.legacy_means_test_tax import TAXED_BUT_NOT_COUNTED_BENEFITS
from policyengine_uk.variables.gov.dwp.legacy_means_test_income_tax import (
    tax_without_capital_and_charges,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    DECISION,
    NO_EARNINGS,
    PRE_CHARGE_TAX,
    earnings_sources,
    limit_uncounted_benefit_tax,
    person_variable_with_inputs,
    reads_variables_only,
    replace_selected,
    supplement_households,
    without_supplements,
)


def _excluded_tax(person, period):
    excluded = person(PRE_CHARGE_TAX, period) - person(
        "legacy_means_test_income_tax", period
    )
    # An uncounted benefit can end a couple's Marriage Allowance election,
    # which raises one partner's tax and lowers the other's. Keep both signs.
    has_uncounted_benefit = add(person, period, list(TAXED_BUT_NOT_COUNTED_BENEFITS))
    # A supplied deduction can exceed the tax due. Never let that excess
    # increase the household's deduction beyond its entire liability.
    return where(
        person.household.any(has_uncounted_benefit != 0),
        where(person.household.sum(excluded) < 0, 0, excluded),
        max_(0, excluded),
    )


@reads_variables_only
def _tax_and_part_without_capital(person, period):
    return person(PRE_CHARGE_TAX, period), tax_without_capital_and_charges(
        person, period
    )


class legacy_means_test_uncounted_income_tax_without_earnings(Variable):
    value_type = float
    entity = Person
    label = "Income tax on income the legacy means tests do not count, without earnings"
    documentation = (
        "The part of the person's income tax before the winter fuel payment "
        "charge, if nobody in the simulation had employed earnings (employment "
        "income and statutory sick, maternity and paternity pay) or "
        "self-employment income, that is not tax on income the legacy means "
        "tests take into account: the tax on rent from property, interest and "
        "dividends, the tax that Carer's Allowance Supplement and the "
        "Scottish Carer Supplement add (no more than they add to the "
        "person's actual tax), and the other Step 7 charges. "
        "Rent from boarders, lodgers "
        "and sub-tenants in the home falls outside that list: the tests count "
        "it, so legacy_means_test_income_tax holds its tax "
        "(rent_a_room_income_tax). Where nobody in the household has wages "
        "or trade, subtract any supplied legacy_means_test_income_tax from "
        "actual pre-charge tax, even if that tax is also supplied. Otherwise "
        "calculate both taxes without wages or trade. Only their difference, "
        "floored at nil for the household when a supplement is paid and "
        "otherwise for each person, "
        "is excluded from actual tax. A supplied "
        "earnings assessment does not change that difference. "
        "Income Support, Housing Benefit, Pension "
        "Credit and council tax reduction treat income derived from capital "
        "as capital and disregard tax only on income they take into account "
        "(IS Regs 1987 Sch 9 paras 1 and 22; HB Regs 2006 Sch 5 paras 1 and "
        "17; HB (SPC) Regs 2006 reg 33(12) and Sch 5 para 22; SPC Regs 2002 "
        "reg 17(10)(a) and Sch IV para 18), so none of them deducts this tax "
        "(legacy_means_test_deducted_income_tax). It is measured without "
        "earnings because the tax on earnings is the extra tax the earnings "
        "cause, including on savings, dividends and rent, and the tests do "
        "deduct that. " + DECISION
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/33",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/IV",
    )

    def formula(person, period, parameters):
        sources = earnings_sources(parameters, period, NO_EARNINGS)
        earns = np.logical_or.reduce(
            [person(source, period) != 0 for source in sources]
        )
        counted = supplied_tax_input(person, "legacy_means_test_income_tax", period)
        if not earns.any() and (
            counted is not None
            or supplied_tax_input(person, PRE_CHARGE_TAX, period) is None
        ):
            return _excluded_tax(person, period)
        without_earnings = partial(
            person_variable_with_inputs,
            person.simulation,
            period,
            output=_tax_and_part_without_capital,
            recalculate=(PRE_CHARGE_TAX,),
        )
        inputs = dict.fromkeys(sources, np.zeros(person.count))
        tax, rest = without_earnings(inputs)
        calculated = max_(0, tax - rest)
        # The tax the uncounted benefits add. Its branch is beside the first
        # one: inside it, a large simulation would pass Python's limit on
        # nested calls.
        selected = supplement_households(person, period, inputs)
        if selected is not None:
            with selected as homes:
                reduced, counted_part = without_supplements(
                    homes, period, inputs, _tax_and_part_without_capital
                )
                other_tax = replace_selected(homes, tax, reduced)
                other_rest = replace_selected(homes, rest, counted_part)
            calculated = max_(0, other_tax - other_rest) + limit_uncounted_benefit_tax(
                person, period, tax - other_tax
            )
        if counted is None:
            return calculated
        return where(
            person.household.any(earns), calculated, _excluded_tax(person, period)
        )
