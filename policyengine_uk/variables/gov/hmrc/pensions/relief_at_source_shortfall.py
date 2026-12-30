from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.income_tax import employee_pension_relief
from policyengine_uk.utils.income_tax_allocation import tax_without_personal_pension
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)
from policyengine_uk.variables.gov.hmrc.pensions.low_earners_pension_payment import (
    TAX_RESULTS,
    relief_at_source_rules,
    tax_reductions,
)


class relief_at_source_shortfall(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Basic rate pension relief missing from the income tax deduction"
    documentation = (
        "The part of HMRC's payment to the pension scheme that the model's "
        "deduction for personal contributions does not already give the saver. "
        "Counted in household income and government spending in the year paid."
    )
    reference = [
        dict(
            title="Finance Act 2004 s. 192",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/192",
        )
    ]

    def formula(person, period, parameters):
        gross = person("personal_pension_contributions", period)
        result = np.zeros(person.count)
        if not (gross > 0).any():
            return result
        # Sections 188-191 apply one limit across both methods. Leave the
        # employee share in place when removing the personal contribution.
        eligible = min_(
            gross,
            person("pension_contributions_relief", period)
            - employee_pension_relief(person, period, parameters),
        )
        contributors = eligible > 0
        if not contributors.any():
            return result
        rate, starter, _ = relief_at_source_rules(person, period, parameters)
        floor = eligible * rate
        # As for the net pay payment, a deduction wholly against earnings
        # above the starter band already saves at least the basic rate,
        # unless a reduction or an election can be lost.
        election = person("is_marriage_allowance_spouse", period)
        reductions = tax_reductions(person, period)
        income_tax = parameters(period).gov.hmrc.income_tax
        income = person("net_income", period)
        contributors &= (
            (person("earned_taxable_income", period) <= starter)
            | election
            | (reductions > 0)
            | (income > income_tax.allowances.personal_allowance.maximum_ANI)
            | (person("gift_aid_grossed_up", period) > 0)
        )
        if not contributors.any():
            return result
        # Below both the allowance taper and the UK basic rate limit the
        # savings allowance cannot change. Without other tax adjustments
        # we can compare Step 5 directly, without cloning the simulation.
        simple = (
            contributors
            & (period.start.year >= 2016)
            & ~election
            & (reductions == 0)
            & (income < income_tax.allowances.personal_allowance.maximum_ANI)
            & (
                income - person("allowances", period) + eligible
                <= income_tax.rates.uk.thresholds[1]
            )
            & (person("income_tax_charges", period) == 0)
            & (person("gift_aid_grossed_up", period) == 0)
            & (person("taxable_property_income", period) == 0)
            & (person("trade_loss_relief_against_general_income", period) == 0)
        )
        if simple.any():
            before = tax_without_personal_pension(
                person, period, income_tax, simple, eligible
            )
            after = exact_amount(person("income_tax_pre_charges", period)[simple])
            result[simple] = max_(0, floor[simple] - (before - after))
            contributors &= ~simple
        if not contributors.any():
            return result
        tax = person("income_tax", period)
        # A partner's contribution can change a Marriage Allowance election.
        # Remove only one person's payment per household in each comparison.
        rank = person.get_rank(
            person.household, np.zeros(person.count), condition=contributors
        )
        for i in range(int(rank[contributors].max()) + 1):
            selected = contributors & (rank == i)
            with household_subset(
                person.simulation, "relief_at_source_shortfall", selected
            ) as homes:
                without = person_variable_with_inputs(
                    homes.simulation,
                    period,
                    {
                        "personal_pension_contributions": homes.take(
                            where(selected, 0, gross)
                        )
                    },
                    "income_tax",
                    recalculate=(
                        *TAX_RESULTS,
                        "pension_contributions_relief",
                        "adjusted_net_income",
                    ),
                )
                saved = exact_amount(homes.expand(without)) - exact_amount(tax)
                result += where(selected, max_(0, floor - saved), 0)
        return result
