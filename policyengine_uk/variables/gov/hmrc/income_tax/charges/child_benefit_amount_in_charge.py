from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import person_id_rank
from policyengine_uk.utils.child_benefit import weekly_child_benefit_in_charge


class child_benefit_amount_in_charge(Variable):
    value_type = float
    entity = Person
    label = "Child Benefit amount in the high income charge"
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681B",
        "https://www.legislation.gov.uk/ukpga/2003/1/section/681C",
    )
    documentation = (
        "Total paid Child Benefit attributed to a person under conditions A "
        "and B before applying the charge threshold or statutory rounding. "
        "With annual inputs, the model assumes a stable partnership within "
        "the benefit unit. When the claimant is unknown, it attributes the "
        "annual total to the modelled higher earner."
    )

    def formula(person, period, parameters):
        income = person("adjusted_net_income", period)
        claimant = person("is_child_benefit_claimant", period)
        couple = person("is_claimant_or_partner", period) | claimant
        highest_income = person.benunit.max(where(couple, income, -np.inf))
        claimant_income = person.benunit.max(where(claimant, income, -np.inf))
        condition_a = claimant & (income == highest_income)
        condition_b = couple & (income == highest_income) & (income > claimant_income)
        # One claimant supplies the whole benefit-unit total in annual mode.
        eligible = condition_a | condition_b
        selected = (
            person.get_rank(
                person.benunit, person_id_rank(person.ids), condition=eligible
            )
            == 0
        )
        annual_payer = where(
            person.benunit.any(claimant), selected, person("is_higher_earner", period)
        )
        annual_amount = where(annual_payer, person.benunit("child_benefit", period), 0)

        weekly_amount, covered = weekly_child_benefit_in_charge(person, period, income)
        return weekly_amount + where(covered, 0, annual_amount)
