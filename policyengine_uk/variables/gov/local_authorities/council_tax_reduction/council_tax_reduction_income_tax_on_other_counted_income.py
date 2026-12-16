from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import PART_2_OTHER_SOURCES, ctr_part_2_income
from policyengine_uk.utils.part_2_tax import calculated_tax, retained_receipts
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.utils.supplied_inputs import reads_nonderived_value, redefines
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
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
# ITTOIA 2005 ss 783BD–783BF use gross property receipts. Where gross
# rent is known, retained_receipts allocates it and shared expenses in
# proportion to retained profit. Rent-a-room receipts remain separate.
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


def pc_no_earnings_tax_to_reuse(person, period):
    """Reuse the native raw tax only while both PC methods keep their contract."""
    from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
        pension_credit_income_tax_without_employment_income,
        pension_credit_income_tax_without_earnings,
    )

    for variable in (
        pension_credit_income_tax_without_employment_income,
        pension_credit_income_tax_without_earnings,
    ):
        if redefines(person, variable, period) or reads_nonderived_value(
            person.get_holder(variable.__name__), period, person.simulation.branch_name
        ):
            # A supplied/model-set or redefined intermediate is not raw tax.
            return None
    return person("pension_credit_income_tax_without_earnings", period).copy()


def _release_owned_tax_branch(simulation, name, branch):
    """Destroy all private child values through the recorded public operation."""
    try:
        # The child returns only copied numeric arrays and is never reused.
        # Delete its copied inputs too; the parent's holder storage is separate.
        for variable in tuple(branch.get_memory_usage()["by_variable"]):
            branch.delete_arrays(variable)
    finally:
        if simulation.branches.get(name) is branch:
            del simulation.branches[name]


def income_tax_on_other_counted_income(
    simulation, period, earnings, uncounted, *, no_earnings_tax=None
):
    """Price the residual income using immutable no-earnings relief facts."""
    facts_name = "council_tax_reduction_other_counted_income_facts"
    while facts_name in simulation.branches or facts_name == simulation.branch_name:
        facts_name += "_"
    facts = simulation.get_branch(facts_name)
    try:
        people = facts.populations["person"]
        zeros = np.zeros(people.count)
        for variable in earnings:
            facts.set_input(variable, period, zeros)
        # Inputs are complete before the first read; native set_input already
        # invalidates the calculations that depend on each replaced input.
        tax = (
            people(PRE_CHARGE_TAX, period)
            if no_earnings_tax is None
            else no_earnings_tax
        )
        available_tax = max_(0, tax - add(people, period, STEP_7_CHARGES))
        reliefs = {
            variable: people(variable, period).copy()
            for variable in ("personal_allowance", "total_income", "marriage_allowance")
        }
    finally:
        _release_owned_tax_branch(simulation, facts_name, facts)

    name = "council_tax_reduction_other_counted_income"
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        people = branch.populations["person"]
        zeros = np.zeros(people.count)
        for variable in earnings:
            branch.set_input(variable, period, zeros)
        for variable, values in reliefs.items():
            branch.set_input(variable, period, values)
        # The frozen transfer is constant across allocations, so the search
        # must not weigh a newly eligible, conditional Marriage Allowance.
        branch.set_input("marriage_allowance_reduction_at_stake", period, zeros)
        for variable in uncounted:
            branch.set_input(variable, period, zeros)
        # All residual inputs are prepared before any model result is read.
        # Removing a property-linked credit must not increase the deduction
        # beyond the tax payable on the complete no-earnings baseline.
        return min_(available_tax, people(PRE_CHARGE_TAX, period)).copy()
    finally:
        _release_owned_tax_branch(simulation, name, branch)


def pensioner_income_tax_inputs(person, period, parameters, counted):
    """Keep the same receipts when pricing the pension disregard separately."""
    excluded = (
        employed_earnings_sources(parameters, period)
        + ["self_employment_income"]
        + PENSIONER_UNCOUNTED_INCOME
        + STEP_7_CHARGES
    )
    inputs = dict.fromkeys(excluded, np.zeros(person.count))
    inputs.update(retained_receipts(person, period, counted))
    return inputs


class council_tax_reduction_income_tax_on_other_counted_income(Variable):
    value_type = float
    entity = Person
    label = "Income tax on the other income a pensioner Council Tax Reduction counts"
    documentation = (
        "The person's income tax before the winter fuel payment charge if nobody in "
        "the simulation had employed earnings (employment income and statutory sick, "
        "maternity and paternity pay), self-employment income, or the income sources "
        "this tax calculation excludes: the Scottish Carer Supplement, miscellaneous "
        "income, benefits in kind, savings interest, other investment income, "
        "dividends and the profits of a property business (property_income), with "
        "the finance-cost reduction that goes with them. On the pensioner general "
        "route, the formula retains the counted share of each Part 2 receipt in its "
        "original source above £10,000 of combined Part 2 capital. It excludes any "
        "separate disregard from those shares in matching order, then from the "
        "tagged pension. England Sch 1 para 17(13), Wales Sch 1 para 11(13) and "
        "Scotland reg 31(12) require tax on income taken into account to be "
        "disregarded. They leave the order open. By convention counted receipts use "
        "each source's allowances first. The model allocates known gross rent and "
        "shared expenses in proportion to retained property profit. The benefit "
        "unit's tax deduction removes tax on a disregarded private-pension share "
        "separately. The formula leaves out the Step 7 charges of ITA 2007 s. 23 "
        "that income_tax_charges holds, the High Income Child Benefit Charge and the "
        "pension annual allowance charge: through the first, HMRC recovers Child "
        "Benefit, which the pensioner schemes do not count, and the second falls on "
        "pension contributions, so the formula treats neither as tax payable on "
        "income taken into account. This is the tax on the rest of the income the "
        "pensioner schemes count, with the uncounted income above it. The formula "
        "subtracts the calculated tax on excluded receipts and charges from tax "
        "without earnings for units with Part 2 income. This keeps supplied tax in "
        "the actual assessment. For other units, the formula first removes earnings "
        "using Pension Credit's existing top-slice convention. Before it then "
        "removes uncounted income and charges, it retains the Personal Allowance, "
        "the total-income test for Pension Tax Allowance, and the Marriage Allowance "
        "entitlement of that no-earnings baseline. Removing disregarded income "
        "cannot create an extra income-tested relief. Tax bases, the allocation of "
        "allowances and the non-refundable limits still follow the remaining income; "
        "property-profit-linked relief disappears with that profit. The result "
        "cannot exceed the tax payable on the no-earnings baseline after excluding "
        "the Step 7 charges. This also prevents removal of a property credit from "
        "increasing the deduction beyond the tax actually payable. The branch "
        "preserves explicit stored inputs and is dropped afterwards. It is built "
        "only when someone has uncounted income or a charge; otherwise the formula "
        "reuses Pension Credit's tax without earnings. This does not change Pension "
        "Credit's earnings attribution."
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
        "https://www.legislation.gov.uk/ukpga/2007/3/section/35",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/55B",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/25",
        "https://www.gov.uk/government/publications/pension-tax-allowance-explainer/pension-tax-allowance-explainer",
    ]

    def formula(person, period, parameters):
        zeroed = PENSIONER_UNCOUNTED_INCOME + STEP_7_CHARGES
        if not any((person(variable, period) != 0).any() for variable in zeroed):
            return person("pension_credit_income_tax_without_earnings", period)
        benunit = person.simulation.populations["benunit"]
        counted, _ = ctr_part_2_income(benunit, period)
        if counted:
            # Include both partners for Marriage Allowance and fully excluded
            # tags at or below £10,000. Rebuild the bases on both calculated
            # branches, then apply just the difference to the original tax.
            tagged = benunit.project(
                benunit("council_tax_reduction_pensioner", period)
                & benunit.any(
                    person("is_council_tax_reduction_applicant_or_partner", period)
                    & (person("part_2_capital_income", period) > 0)
                )
            )
            earnings = employed_earnings_sources(parameters, period) + [
                "self_employment_income"
            ]
            full = calculated_tax(
                person, period, dict.fromkeys(earnings, np.zeros(person.count))
            )
            inputs = pensioner_income_tax_inputs(person, period, parameters, counted)
            retained = calculated_tax(person, period, inputs)
            actual = person("pension_credit_income_tax_without_earnings", period)
            adjusted = max_(0, actual - (full - retained))
            if tagged.all():
                return adjusted

        # Preserve supplied inputs for untagged units, including in mixed batches.
        ordinary = income_tax_on_other_counted_income(
            person.simulation,
            period,
            employed_earnings_sources(parameters, period) + ["self_employment_income"],
            zeroed,
            no_earnings_tax=pc_no_earnings_tax_to_reuse(person, period),
        )
        return where(tagged, adjusted, ordinary) if counted else ordinary
